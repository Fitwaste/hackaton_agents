"""
Scheduler Service - API wrapper para Bedrock Agent
Recibe requests del Orchestrator y llama al Bedrock Agent
"""
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field
from typing import List, Dict, Any, Optional
import os
import json
import time
import logging
import boto3
from botocore.exceptions import ClientError

# ===== LOGGING =====
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger("scheduler-api")

# ===== CONFIG =====
AWS_REGION = os.getenv("AWS_REGION", "eu-west-1")
# En la sección de CONFIG
BEDROCK_AGENT_ID = os.getenv("BEDROCK_AGENT_ID", "8MHPYRHRG9")  # ⬅️ Tu Agent ID
BEDROCK_AGENT_ALIAS_ID = os.getenv("BEDROCK_AGENT_ALIAS_ID", "14IZGLLUV2")  # ⬅️ Tu Alias ID
USE_BEDROCK_AGENT = os.getenv("USE_BEDROCK_AGENT", "true").lower() == "true"

# ===== BEDROCK CLIENT =====
bedrock_agent_runtime = None
if USE_BEDROCK_AGENT:
    try:
        bedrock_agent_runtime = boto3.client(
            'bedrock-agent-runtime',
            region_name=AWS_REGION
        )
        logger.info(f"✅ Bedrock Agent Runtime client initialized (region: {AWS_REGION})")
    except Exception as e:
        logger.error(f"❌ Failed to initialize Bedrock Agent Runtime: {e}")
        bedrock_agent_runtime = None

# ===== MODELS =====
DAY_ORDER = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]

class Diet(BaseModel):
    preferences: List[str] = []
    exclusions: List[str] = []
    budget_eur_per_week: int = 45

class Profile(BaseModel):
    user_id: str = "demo"
    age: int
    sex: str
    height_cm: float
    weight_kg: float
    goal: str
    days_available: List[str]
    injuries: List[str] = []
    diet: Diet
    location: Optional[str] = "Barcelona"

class Prefs(BaseModel):
    free_text: Optional[str] = ""
    morning_or_evening: Optional[str] = "none"
    likes: List[str] = []
    strength_sessions: Optional[int] = 2
    cardio_sessions: Optional[int] = 2
    other_sessions: Optional[int] = 1

class ComposeReq(BaseModel):
    profile: Profile
    preferences: Prefs
    macros_base: Dict[str, int]
    sessions: List[Dict[str, Any]] = []
    food: Dict[str, Any] = {}

class TrainBlock(BaseModel):
    time: str
    name: str
    modality: str
    duration_min: int

class Meal(BaseModel):
    time: str
    name: str
    kcal: Optional[int] = None
    items: Optional[List[Dict[str, Any]]] = None

class MacrosDay(BaseModel):
    kcal: int
    protein_g: int
    carbs_g: int
    fat_g: int

class CalendarDay(BaseModel):
    day: str
    train: Optional[TrainBlock] = None
    meals: List[Meal] = []
    macros_day: MacrosDay
    score: float = Field(ge=0.0, le=1.0)
    notes: List[str] = []

class ComposeResp(BaseModel):
    calendar: List[CalendarDay]
    warnings: List[str] = []
    agent_reasoning: Optional[List[str]] = []
    summary: Optional[Dict[str, Any]] = {}

# ===== FASTAPI APP =====
app = FastAPI(
    title="Scheduler Agent API",
    description="Wrapper API for AWS Bedrock Agent that composes weekly fitness & nutrition calendars",
    version="1.0.0",
    root_path="/scheduler"  # ⬅️ Path prefix para ALB
)

# ===== ENDPOINTS =====

@app.get("/healthz")
def healthz():
    """Health check endpoint"""
    agent_status = "ready" if (USE_BEDROCK_AGENT and bedrock_agent_runtime and BEDROCK_AGENT_ID) else "fallback"
    
    return {
        "status": "ok",
        "service": "scheduler-agent",
        "agent_status": agent_status,
        "agent_id": BEDROCK_AGENT_ID[:8] + "..." if BEDROCK_AGENT_ID else "not_configured",
        "region": AWS_REGION
    }


@app.post("/compose/week", response_model=ComposeResp)
async def compose_week(req: ComposeReq):
    """
    Compone el calendario semanal usando Bedrock Agent
    
    Input:
    - profile: datos del usuario
    - preferences: preferencias de horario y estilo
    - macros_base: target de macros diarios
    - sessions: sesiones recomendadas (del Exercises Planner)
    - food: cesta y plan de comidas (del Food Agent)
    
    Output:
    - calendar: 7 días con train blocks + meals
    - warnings: avisos importantes
    - summary: resumen del plan
    """
    logger.info(f"📅 /compose/week called for user {req.profile.user_id}")
    
    # ===== INTENTAR BEDROCK AGENT =====
    if USE_BEDROCK_AGENT and bedrock_agent_runtime and BEDROCK_AGENT_ID:
        try:
            result = await invoke_bedrock_agent(req)
            logger.info(f"✅ Bedrock Agent completed successfully")
            return result
        except Exception as e:
            logger.warning(f"⚠️ Bedrock Agent failed: {e}, falling back to deterministic")
            # Fall through a fallback determinista
    
    # ===== FALLBACK DETERMINISTA =====
    logger.info(f"🔄 Using deterministic fallback")
    return deterministic_compose(req)


async def invoke_bedrock_agent(req: ComposeReq) -> ComposeResp:
    """Llama al Bedrock Agent y procesa la respuesta"""
    
    # Preparar el prompt para el agent
    user_prompt = f"""
Create a complete 7-day fitness and nutrition calendar for this user.

USER PROFILE:
- Age: {req.profile.age}, Sex: {req.profile.sex}
- Weight: {req.profile.weight_kg}kg, Height: {req.profile.height_cm}cm
- Goal: {req.profile.goal}
- Available days: {', '.join(req.profile.days_available)}
- Injuries: {', '.join(req.profile.injuries) if req.profile.injuries else 'None'}
- Location: {req.profile.location}

PREFERENCES:
- Time preference: {req.preferences.morning_or_evening}
- Free text: {req.preferences.free_text or 'None'}

MACRO TARGETS (daily base):
- Kcal: {req.macros_base['kcal']}
- Protein: {req.macros_base['protein_g']}g
- Carbs: {req.macros_base['carbs_g']}g
- Fat: {req.macros_base['fat_g']}g

RECOMMENDED SESSIONS (from Exercises Planner):
{json.dumps(req.sessions, indent=2)}

FOOD BASKET (from Food Agent):
{json.dumps(req.food, indent=2)}

Use the compose_weekly_calendar tool to generate the complete calendar.
"""
    
    logger.info(f"Invoking Bedrock Agent {BEDROCK_AGENT_ID[:8]}...")
    
    try:
        # Invocar el agent
        response = bedrock_agent_runtime.invoke_agent(
            agentId=BEDROCK_AGENT_ID,
            agentAliasId=BEDROCK_AGENT_ALIAS_ID,
            sessionId=f"session-{req.profile.user_id}-{int(time.time())}",
            inputText=user_prompt
        )
        
        # Procesar streaming response
        event_stream = response['completion']
        full_response = ""
        
        for event in event_stream:
            if 'chunk' in event:
                chunk = event['chunk']
                if 'bytes' in chunk:
                    full_response += chunk['bytes'].decode('utf-8')
        
        logger.info(f"Agent response length: {len(full_response)} chars")
        logger.info(f"Agent raw response: {full_response}")  # <-- Ver qué devolvió

        # Parsear respuesta JSON
        # El agent puede devolver el JSON directamente o envuelto en texto
        calendar_data = extract_json_from_response(full_response)
        
        if not calendar_data:
            raise ValueError("No valid JSON found in agent response")
        
        # Validar y construir respuesta
        return build_compose_response(calendar_data)
        
    except ClientError as e:
        logger.error(f"Bedrock Agent error: {e}")
        raise HTTPException(status_code=500, detail=f"Bedrock Agent error: {str(e)}")
    except Exception as e:
        logger.error(f"Error invoking Bedrock Agent: {e}")
        raise


def extract_json_from_response(text: str) -> Optional[Dict]:
    """Extrae JSON de la respuesta del agent (puede venir con markdown)"""
    import re
    
    # Intentar parsear directo
    try:
        return json.loads(text)
    except:
        pass
    
    # Buscar JSON entre code fences
    json_match = re.search(r'```(?:json)?\s*(\{.*?\})\s*```', text, re.DOTALL)
    if json_match:
        try:
            return json.loads(json_match.group(1))
        except:
            pass
    
    # Buscar cualquier objeto JSON válido
    json_match = re.search(r'\{.*"calendar".*\}', text, re.DOTALL)
    if json_match:
        try:
            return json.loads(json_match.group(0))
        except:
            pass
    
    return None


def build_compose_response(data: Dict) -> ComposeResp:
    """Construye ComposeResp desde los datos del agent"""
    
    calendar_raw = data.get('calendar', [])
    calendar = []
    
    for day_data in calendar_raw:
        # Train block
        train = None
        if day_data.get('train'):
            train = TrainBlock(**day_data['train'])
        
        # Meals
        meals = [Meal(**m) for m in day_data.get('meals', [])]
        
        # Macros
        macros_day = MacrosDay(**day_data['macros_day'])
        
        calendar.append(CalendarDay(
            day=day_data['day'],
            train=train,
            meals=meals,
            macros_day=macros_day,
            score=day_data.get('score', 0.5),
            notes=day_data.get('notes', [])
        ))
    
    return ComposeResp(
        calendar=calendar,
        warnings=data.get('warnings', []),
        agent_reasoning=["Bedrock Agent (AWS native)"],
        summary=data.get('summary', {})
    )


# ===== FALLBACK DETERMINISTA =====

def deterministic_compose(req: ComposeReq) -> ComposeResp:
    """Fallback determinista cuando Bedrock Agent no está disponible"""
    
    logger.info("Using deterministic fallback logic")
    
    calendar = []
    warnings = ["⚠️ Using fallback logic (Bedrock Agent not available)"]
    
    # Calcular factores de ajuste
    kcal_factors = calculate_kcal_factors(req.sessions)
    
    # Indexar sesiones y comidas por día
    sessions_by_day = {s.get('day'): s for s in req.sessions if s.get('day')}
    
    daily_meals = req.food.get('daily_meal_plan', [])
    meals_by_day = {m.get('day'): m.get('meals', []) for m in daily_meals}
    
    # Horario preferido
    pref_time = get_preferred_time(req.preferences)
    
    # Construir calendario
    for day in DAY_ORDER:
        factor = kcal_factors.get(day, 0.95)
        macros_day = redistribute_macros(req.macros_base, factor)
        
        # Train
        train = None
        if day in sessions_by_day:
            s = sessions_by_day[day]
            train = TrainBlock(
                time=pref_time,
                name=s.get('name', 'Session'),
                modality=s.get('modality', 'training'),
                duration_min=int(s.get('duration_min', 45))
            )
        
        # Meals
        if day in meals_by_day and meals_by_day[day]:
            meals_list = format_meals_fallback(meals_by_day[day])
        else:
            meals_list = fallback_meals(macros_day)
        
        meals = [Meal(**m) for m in meals_list]
        
        calendar.append(CalendarDay(
            day=day,
            train=train,
            meals=meals,
            macros_day=MacrosDay(**macros_day),
            score=0.7 if train else 0.3,
            notes=[f"factor={factor:.2f}", "fallback_logic"]
        ))
    
    return ComposeResp(
        calendar=calendar,
        warnings=warnings,
        agent_reasoning=["Deterministic fallback"],
        summary={
            "total_training_sessions": len([d for d in calendar if d.train]),
            "total_meals": sum(len(d.meals) for d in calendar)
        }
    )


def calculate_kcal_factors(sessions: List[Dict]) -> Dict[str, float]:
    """Calcula factores de ajuste de kcal por día"""
    factors = {}
    for s in sessions:
        day = s.get('day')
        if not day:
            continue
        mod = (s.get('modality') or '').lower()
        if 'strength' in mod:
            factors[day] = 1.10
        elif mod in ['running', 'cycling', 'swimming']:
            factors[day] = 1.07
        else:
            factors[day] = 1.02
    
    for d in DAY_ORDER:
        if d not in factors:
            factors[d] = 0.95
    return factors


def redistribute_macros(base: Dict, factor: float) -> Dict:
    """Redistribuye macros con factor"""
    protein_g = base['protein_g']
    fat_g = base['fat_g']
    kcal_day = int(base['kcal'] * factor)
    
    pf_kcal = protein_g * 4 + fat_g * 9
    carbs_kcal = max(kcal_day - pf_kcal, 100)
    carbs_g = int(carbs_kcal / 4)
    
    return {
        "kcal": kcal_day,
        "protein_g": protein_g,
        "carbs_g": carbs_g,
        "fat_g": fat_g
    }


def get_preferred_time(prefs: Prefs) -> str:
    """Obtiene horario preferido"""
    if prefs.morning_or_evening == 'morning':
        return "07:00"
    elif prefs.morning_or_evening == 'evening':
        return "19:00"
    return "18:00"


def format_meals_fallback(meals_data: List[Dict]) -> List[Dict]:
    """Formatea comidas"""
    formatted = []
    for m in meals_data:
        name = m.get('name', 'Meal')
        if 'breakfast' in name.lower():
            time = "08:30"
        elif 'lunch' in name.lower():
            time = "13:30"
        elif 'dinner' in name.lower():
            time = "20:30"
        else:
            time = "12:00"
        
        formatted.append({
            "time": time,
            "name": name,
            "kcal": m.get('kcal'),
            "items": m.get('items', [])
        })
    return formatted


def fallback_meals(macros: Dict) -> List[Dict]:
    """3 comidas genéricas"""
    kcal = macros['kcal']
    return [
        {"time": "08:30", "name": "Breakfast", "kcal": int(kcal * 0.30)},
        {"time": "13:30", "name": "Lunch", "kcal": int(kcal * 0.40)},
        {"time": "20:30", "name": "Dinner", "kcal": int(kcal * 0.30)}
    ]


# ===== RUN =====
if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8003)