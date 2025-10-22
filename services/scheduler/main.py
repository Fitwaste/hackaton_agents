import os
import json
import time
import logging
import boto3
from botocore.exceptions import ClientError
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field
from typing import List, Dict, Any, Optional

# ===== LOGGING =====
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger("scheduler-api")

# ===== CONFIG =====
AWS_REGION = os.getenv("AWS_REGION", "eu-west-1")
BEDROCK_AGENT_ID = os.getenv("BEDROCK_AGENT_ID", "8MHPYRHRG9")  # ⬅️ Tu Agent ID
BEDROCK_AGENT_ALIAS_ID = os.getenv("BEDROCK_AGENT_ALIAS_ID", "14IZGLLUV2")  # ⬅️ Tu Alias ID
USE_BEDROCK_AGENT = os.getenv("USE_BEDROCK_AGENT", "true").lower() == "true"

SENTINEL = "<<<END_JSON>>>"

CONTRACT = """\
DEV NOTE (OUTPUT CONTRACT) — READ CAREFULLY:
- Return ONLY one JSON object with EXACTLY these top-level keys: calendar, warnings.
- 'reasoning' and 'summary' are OPTIONAL. If you include 'reasoning', keep it short (≤150 chars total).
- No prose, no markdown, no XML, no code fences, no explanations around it.
- The JSON MUST be syntactically valid and fully closed.
- After the closing brace, print this sentinel on its own line: <<<END_JSON>>>"""

# ===== BEDROCK CLIENT =====
bedrock_agent_runtime = None
if USE_BEDROCK_AGENT and BEDROCK_AGENT_ID:
    try:
        bedrock_agent_runtime = boto3.client(
            'bedrock-agent-runtime',
            region_name=AWS_REGION
        )
        logger.info(f"✅ Bedrock Agent Runtime initialized (Agent: {BEDROCK_AGENT_ID[:8]}...)")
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

class ComposeReq(BaseModel):
    profile: Profile
    preferences: Prefs
    macros_base: Dict[str, int]
    sessions: List[Dict[str, Any]] = []  # exercise pool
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
    reasoning: Optional[List[str]] = []
    summary: Optional[Dict[str, Any]] = {}

# ===== FASTAPI APP =====
app = FastAPI(
    title="Scheduler Agent API",
    description="Hybrid: Bedrock Agent (smart) + Deterministic Fallback",
    version="2.0.0",
    root_path="/scheduler"
)

# ===== HEALTH CHECK =====
@app.get("/healthz")
def healthz():
    agent_status = "ready" if (USE_BEDROCK_AGENT and bedrock_agent_runtime and BEDROCK_AGENT_ID) else "fallback_only"
    
    return {
        "status": "ok",
        "service": "scheduler-agent-hybrid",
        "agent_status": agent_status,
        "agent_id": BEDROCK_AGENT_ID[:8] + "..." if BEDROCK_AGENT_ID else "not_configured",
        "region": AWS_REGION,
        "mode": "hybrid"
    }

def validate_agent_response(data: Dict) -> Dict[str, Any]:
    """
    ✅ NUEVO: Valida estructura de respuesta del agente
    
    Returns:
        {
            'valid': bool,
            'errors': List[str],
            'warnings': List[str]
        }
    """
    errors = []
    warnings = []
    
    # 1. Validar campo 'calendar'
    if 'calendar' not in data:
        errors.append("Missing required field: 'calendar'")
        return {'valid': False, 'errors': errors, 'warnings': warnings}
    
    calendar = data['calendar']
    
    # 2. Validar que calendar es lista
    if not isinstance(calendar, list):
        errors.append(f"'calendar' must be a list, got {type(calendar)}")
        return {'valid': False, 'errors': errors, 'warnings': warnings}
    
    # 3. Validar que tiene días
    if len(calendar) == 0:
        errors.append("'calendar' is empty")
        return {'valid': False, 'errors': errors, 'warnings': warnings}
    
    # 4. Validar cada día
    required_day_fields = ['day', 'macros_day']
    for i, day_data in enumerate(calendar):
        if not isinstance(day_data, dict):
            errors.append(f"Day {i} is not a dict")
            continue
        
        # Campos obligatorios
        for field in required_day_fields:
            if field not in day_data:
                errors.append(f"Day {i} missing required field: '{field}'")
        
        # Validar día válido
        if 'day' in day_data:
            if day_data['day'] not in DAY_ORDER:
                warnings.append(f"Day {i} has invalid day name: {day_data['day']}")
        
        # Validar macros_day
        if 'macros_day' in day_data:
            macros = day_data['macros_day']
            required_macros = ['kcal', 'protein_g', 'carbs_g', 'fat_g']
            for macro in required_macros:
                if macro not in macros:
                    errors.append(f"Day {i} macros_day missing: '{macro}'")
        
        # Validar meals (opcional pero si existe debe ser lista)
        if 'meals' in day_data:
            if not isinstance(day_data['meals'], list):
                errors.append(f"Day {i} 'meals' must be a list")
    
    # 5. Warnings si faltan días
    days_present = {d.get('day') for d in calendar if 'day' in d}
    missing_days = set(DAY_ORDER) - days_present
    if missing_days:
        warnings.append(f"Missing days in calendar: {', '.join(missing_days)}")
    
    is_valid = len(errors) == 0
    
    return {
        'valid': is_valid,
        'errors': errors,
        'warnings': warnings
    }

def log_agent_response_summary(data: Dict):
    """
    ✅ NUEVO: Registra un resumen legible de lo que devolvió el agente
    """
    logger.info("=" * 80)
    logger.info("📋 AGENT RESPONSE SUMMARY")
    logger.info("=" * 80)
    
    calendar = data.get('calendar', [])
    
    # Resumen general
    logger.info(f"📅 Total days: {len(calendar)}")
    
    training_days = sum(1 for d in calendar if d.get('train'))
    logger.info(f"🏋️ Training days: {training_days}")
    
    rest_days = len(calendar) - training_days
    logger.info(f"😴 Rest days: {rest_days}")
    
    # Desglose por día
    logger.info("\n📊 Day-by-day breakdown:")
    for day_data in calendar:
        day = day_data.get('day', '???')
        train = day_data.get('train')
        meals = day_data.get('meals', [])
        macros = day_data.get('macros_day', {})
        
        train_info = f"✅ {train['modality']} ({train['duration_min']}min)" if train else "❌ Rest"
        meals_count = len(meals)
        kcal = macros.get('kcal', 0)
        
        logger.info(f"  {day}: {train_info} | {meals_count} meals | {kcal} kcal")
    
    # Warnings y reasoning
    warnings = data.get('warnings', [])
    if warnings:
        logger.info(f"\n⚠️ Warnings ({len(warnings)}):")
        for w in warnings:
            logger.info(f"  - {w}")
    
    reasoning = data.get('reasoning', [])
    if reasoning:
        logger.info(f"\n💭 Reasoning steps ({len(reasoning)}):")
        for i, r in enumerate(reasoning[:3], 1):  # Solo primeros 3
            logger.info(f"  {i}. {r[:100]}...")
    
    # Summary
    summary = data.get('summary', {})
    if summary:
        logger.info(f"\n📈 Summary:")
        for key, value in summary.items():
            logger.info(f"  - {key}: {value}")
    
    logger.info("=" * 80)

async def invoke_bedrock_agent_smart(req: ComposeReq) -> ComposeResp:
    """
    Invoca Bedrock Agent con LLM real que razona sobre distribución
    """
    
    # Preparar prompt rico para el LLM
    user_prompt = f"""{CONTRACT}
Create a complete 7-day fitness and nutrition calendar for this user.

USER PROFILE:
- Age: {req.profile.age}, Sex: {req.profile.sex}
- Weight: {req.profile.weight_kg}kg, Height: {req.profile.height_cm}cm
- Goal: {req.profile.goal}
- Available days: {', '.join(req.profile.days_available)}
- Injuries: {', '.join(req.profile.injuries) if req.profile.injuries else 'None'}
- Location: {req.profile.location}

EXERCISE POOL TO DISTRIBUTE ({len(req.sessions)} exercises):
{json.dumps(req.sessions, indent=2)}

MACRO TARGETS (daily base):
- Kcal: {req.macros_base['kcal']}
- Protein: {req.macros_base['protein_g']}g
- Carbs: {req.macros_base['carbs_g']}g
- Fat: {req.macros_base['fat_g']}g

USER PREFERENCES:
- Time: {req.preferences.morning_or_evening}
- Notes: {req.preferences.free_text or 'None'}

FOOD BASKET:
{json.dumps(req.food.get('daily_meal_plan', []), indent=2) if req.food.get('daily_meal_plan') else 'No food basket provided'}

TASK:
1. Analyze injuries and filter unsafe exercises
2. Distribute remaining exercises intelligently across available days
3. Assign training times based on preferences
4. Adjust macros per day based on training type
5. Create meal plan for each day
6. Return complete JSON calendar

IMPORTANT: Return ONLY a valid JSON object with this exact structure:
{{
  "calendar": [
    {{
      "day": "Mon",
      "train": {{"time": "18:00", "name": "Session", "modality": "strength", "duration_min": 60}},
      "meals": [{{"time": "08:00", "name": "Breakfast", "kcal": 500, "items": []}}],
      "macros_day": {{"kcal": 2200, "protein_g": 150, "carbs_g": 220, "fat_g": 70}},
      "score": 0.8,
      "notes": ["training_day"]
    }}
  ],
  "warnings": [],
  "summary": {{"total_sessions": 3}}
}}

IMPORTANT:
- Do NOT include anything before or after the JSON.
- After the closing brace of the JSON, print this sentinel on its own line:
{SENTINEL}"""
    
    logger.info(f"🤖 Invoking Bedrock Agent {BEDROCK_AGENT_ID[:8]}...")
    logger.info(f"📝 Prompt length: {len(user_prompt)} chars")
    
    try:
        # Invocar el agent
        response = bedrock_agent_runtime.invoke_agent(
            agentId=BEDROCK_AGENT_ID,
            agentAliasId=BEDROCK_AGENT_ALIAS_ID,
            sessionId=f"session-{req.profile.user_id}-{int(time.time())}",
            inputText=user_prompt
        )
        
        # ✅ MEJORADO: Procesar streaming response con mejor logging
        event_stream = response['completion']
        full_response = ""
        chunk_count = 0
        
        for event in event_stream:
            if 'chunk' in event:
                chunk = event['chunk']
                if 'bytes' in chunk:
                    chunk_text = chunk['bytes'].decode('utf-8')
                    full_response += chunk_text
                    chunk_count += 1
                    
                    # Log cada chunk para debug
                    if chunk_count <= 3:  # Solo primeros 3 chunks
                        logger.debug(f"📦 Chunk {chunk_count}: {chunk_text[:100]}...")
        
        logger.info(f"✅ Agent response received")
        logger.info(f"📊 Total chunks: {chunk_count}")
        logger.info(f"📊 Total length: {len(full_response)} chars")
        
        # ✅ NUEVO: Guardar respuesta completa para debug
        logger.info("=" * 80)
        logger.info("🔍 FULL AGENT RESPONSE:")
        logger.info("=" * 80)
        logger.info(full_response)
        logger.info("=" * 80)
        
        # ✅ MEJORADO: Parsear respuesta JSON con mejor error handling
        calendar_data = extract_json_from_response(full_response)
        
        if not calendar_data:
            logger.error(f"❌ No valid JSON found in agent response")
            logger.error(f"Response preview (first 500 chars):\n{full_response[:500]}")
            logger.error(f"Response preview (last 500 chars):\n{full_response[-500:]}")
            raise ValueError("Agent returned invalid JSON structure")
        
        # ✅ NUEVO: Validar estructura ANTES de construir
        validation_result = validate_agent_response(calendar_data)
        if not validation_result['valid']:
            logger.error(f"❌ Agent response validation failed:")
            for error in validation_result['errors']:
                logger.error(f"  - {error}")
            raise ValueError(f"Invalid agent response structure: {validation_result['errors']}")
        
        logger.info(f"✅ Agent response validated successfully")
        logger.info(f"📊 Calendar days: {len(calendar_data.get('calendar', []))}")
        
        # ✅ NUEVO: Log resumen de lo que devolvió el agente
        log_agent_response_summary(calendar_data)
        
        # Construir respuesta validada
        result = build_compose_response(calendar_data)
        
        logger.info(f"✅ Response built successfully")
        return result
        
    except ClientError as e:
        error_code = e.response['Error']['Code']
        error_msg = e.response['Error']['Message']
        
        logger.error(f"❌ AWS ClientError: {error_code}")
        logger.error(f"   Message: {error_msg}")
        
        if error_code == 'ThrottlingException':
            logger.warning(f"⚠️ Throttling from Bedrock Agent → Using fallback")
        elif error_code == 'ResourceNotFoundException':
            logger.error(f"⚠️ Agent not found (ID: {BEDROCK_AGENT_ID}) → Using fallback")
        else:
            logger.error(f"⚠️ Bedrock error ({error_code}) → Using fallback")
        
        raise  # Re-raise para activar fallback
        
    except json.JSONDecodeError as e:
        logger.error(f"❌ JSON parsing error: {e}")
        logger.error(f"   Position: line {e.lineno}, col {e.colno}")
        logger.error(f"   Context: {e.doc[max(0, e.pos-50):e.pos+50]}")
        raise
        
    except ValueError as e:
        logger.error(f"❌ Validation error: {e}")
        raise
        
    except Exception as e:
        logger.error(f"❌ Unexpected error invoking Bedrock Agent: {type(e).__name__}")
        logger.error(f"   Details: {str(e)}")
        import traceback
        logger.error(f"   Traceback:\n{traceback.format_exc()}")
        raise


def extract_json_from_response(text: str) -> Optional[Dict]:
    import json, re

    logger.info("🔍 Attempting to extract JSON from agent response...")

    # 0) Clean BOM/whitespace
    if text is None:
        return None
    s = text.strip()

    # 1) Markers
    m = re.search(r"__JSON_START__(.*)__JSON_END__", s, re.DOTALL)
    if m:
        candidate = m.group(1).strip()
        try:
            return json.loads(candidate)
        except json.JSONDecodeError as e:
            logger.warning(f"  ⚠️ Marker JSON failed parse: {e}")

    # 2) Code fences
    m = re.search(r'```(?:json)?\s*(\{[\s\S]*?\})\s*```', s, re.DOTALL)
    if m:
        candidate = m.group(1)
        try:
            return json.loads(candidate)
        except json.JSONDecodeError as e:
            logger.warning(f"  ⚠️ Fenced JSON failed parse: {e}")

    # 3) Brace-scan (robusto): toma desde primer '{' y recorre
    start = s.find('{')
    if start == -1:
        logger.error("❌ No opening '{' found.")
        return None

    in_str = False
    escape = False
    depth_curly = 0
    depth_square = 0
    last_balanced_idx = -1

    for i, ch in enumerate(s[start:], start=start):
        if in_str:
            if escape:
                escape = False
            elif ch == '\\':
                escape = True
            elif ch == '"':
                in_str = False
            continue
        else:
            if ch == '"':
                in_str = True
                continue
            if ch == '{':
                depth_curly += 1
            elif ch == '}':
                depth_curly -= 1
                if depth_curly < 0:
                    break
            elif ch == '[':
                depth_square += 1
            elif ch == ']':
                depth_square -= 1
                if depth_square < 0:
                    break

            if depth_curly == 0 and not in_str:
                # posición candidata de JSON completo
                last_balanced_idx = i

    if last_balanced_idx != -1:
        candidate = s[start:last_balanced_idx+1]
        try:
            return json.loads(candidate)
        except json.JSONDecodeError as e:
            logger.warning(f"  ⚠️ Balanced-slice failed: {e}")

    # 4) Fallback: recorta al cerrar el array 'calendar' si existe
    #    Esto evita “reasoning” truncado.
    cal_end = re.search(r'"calendar"\s*:\s*\[(?:.|\s)*?\]', s)
    if cal_end:
        end_idx = cal_end.end()
        # intenta construir un objeto mínimo con calendar + opcionales vacíos
        minimal = s[start:end_idx].strip()
        if minimal.startswith('{'):
            # si ya está dentro de objeto, intentamos cerrar nosotros:
            try:
                repaired = minimal
                if not repaired.endswith('}'):
                    # termina el objeto con campos mínimos
                    if '"warnings"' not in repaired:
                        repaired += ', "warnings":[]'
                    if '"summary"' not in repaired:
                        repaired += ', "summary":{}'
                    repaired += '}'
                return json.loads(repaired)
            except Exception as e:
                logger.warning(f"  ⚠️ Calendar-only repair failed: {e}")

    logger.error("❌ All extraction strategies failed.")
    logger.error(f"⚠️ Unbalanced braces in full text? opens={s.count('{')} closes={s.count('}')}")
    return None



def build_compose_response(data: Dict) -> ComposeResp:
    """
    ✅ MEJORADO: Construye ComposeResp con mejor error handling
    """
    
    logger.info("🏗️ Building ComposeResp from agent data...")
    
    calendar_raw = data.get('calendar', [])
    calendar = []
    parsing_warnings = []
    
    for idx, day_data in enumerate(calendar_raw):
        try:
            # Train block
            train = None
            if day_data.get('train'):
                train_data = day_data['train']
                try:
                    train = TrainBlock(
                        time=train_data.get('time', '18:00'),
                        name=train_data.get('name', 'Session'),
                        modality=train_data.get('modality', 'training'),
                        duration_min=int(train_data.get('duration_min', 45))
                    )
                except Exception as e:
                    logger.warning(f"⚠️ Day {idx} train block parsing error: {e}")
                    parsing_warnings.append(f"Day {idx}: Invalid train data, using defaults")
                    train = TrainBlock(
                        time="18:00",
                        name="Session",
                        modality="training",
                        duration_min=45
                    )
            
            # Meals
            meals_raw = day_data.get('meals', [])
            meals = []
            for meal_idx, m in enumerate(meals_raw):
                try:
                    meals.append(Meal(
                        time=m.get('time', '12:00'),
                        name=m.get('name', f'Meal {meal_idx+1}'),
                        kcal=m.get('kcal'),
                        items=m.get('items', [])
                    ))
                except Exception as e:
                    logger.warning(f"⚠️ Day {idx} meal {meal_idx} parsing error: {e}")
                    parsing_warnings.append(f"Day {idx} meal {meal_idx}: Invalid data, skipped")
            
            # Macros (required)
            macros_raw = day_data.get('macros_day', {})
            try:
                macros_day = MacrosDay(
                    kcal=int(macros_raw.get('kcal', 2000)),
                    protein_g=int(macros_raw.get('protein_g', 150)),
                    carbs_g=int(macros_raw.get('carbs_g', 200)),
                    fat_g=int(macros_raw.get('fat_g', 70))
                )
            except Exception as e:
                logger.warning(f"⚠️ Day {idx} macros parsing error: {e}, using defaults")
                parsing_warnings.append(f"Day {idx}: Invalid macros, using defaults")
                macros_day = MacrosDay(kcal=2000, protein_g=150, carbs_g=200, fat_g=70)
            
            # Day name
            day_name = day_data.get('day', 'Mon')
            if day_name not in DAY_ORDER:
                logger.warning(f"⚠️ Invalid day name '{day_name}', using Mon")
                day_name = 'Mon'
                parsing_warnings.append(f"Day {idx}: Invalid day name '{day_data.get('day')}'")
            
            # Score
            try:
                score = float(day_data.get('score', 0.5))
                score = max(0.0, min(1.0, score))  # Clamp entre 0 y 1
            except:
                score = 0.5
                parsing_warnings.append(f"Day {idx}: Invalid score, using 0.5")
            
            # Notes
            notes = day_data.get('notes', [])
            if not isinstance(notes, list):
                notes = [str(notes)] if notes else []
            
            # Calendar day
            calendar.append(CalendarDay(
                day=day_name,
                train=train,
                meals=meals,
                macros_day=macros_day,
                score=score,
                notes=notes
            ))
            
        except Exception as e:
            logger.error(f"❌ Failed to parse day {idx}: {e}")
            parsing_warnings.append(f"Day {idx}: Critical parsing error, skipped")
            continue
    
    # Si no se pudo parsear ningún día, lanzar error
    if len(calendar) == 0:
        raise ValueError("Failed to parse any calendar days from agent response")
    
    # Construir respuesta
    warnings = data.get('warnings', []) + parsing_warnings
    
    logger.info(f"✅ Built {len(calendar)} calendar days")
    if parsing_warnings:
        logger.warning(f"⚠️ {len(parsing_warnings)} parsing warnings generated")
    
    return ComposeResp(
        calendar=calendar,
        warnings=warnings,
        reasoning=data.get('reasoning', ["Bedrock Agent (intelligent composition)"]),
        summary=data.get('summary', {
            "mode": "bedrock_agent",
            "days_generated": len(calendar),
            "parsing_warnings": len(parsing_warnings)
        })
    )


# ===== FALLBACK DETERMINISTA (RÁPIDO Y CONFIABLE) =====
def deterministic_compose(req: ComposeReq) -> ComposeResp:
    """
    ✅ MEJORADO: Fallback determinista con mejor logging
    """
    
    logger.info("🔄 Deterministic fallback starting...")
    logger.info(f"📊 Input: {len(req.sessions)} exercises, {len(req.profile.days_available)} days available")
    
    calendar = []
    warnings = ["ℹ️ Using deterministic fallback (Bedrock Agent not available or failed)"]
    reasoning = []
    
    # ===== DISTRIBUIR EXERCISE POOL =====
    exercise_pool = req.sessions
    days_available = req.profile.days_available or DAY_ORDER[:3]
    
    logger.info(f"📅 Available days: {days_available}")
    
    sessions_by_day = {}
    
    if exercise_pool:
        logger.info(f"💪 Distributing {len(exercise_pool)} exercises...")
        
        # Distribuir ejercicios equitativamente
        exercises_per_day = max(1, len(exercise_pool) // len(days_available))
        
        for i, day in enumerate(days_available):
            start_idx = i * exercises_per_day
            end_idx = start_idx + exercises_per_day if i < len(days_available)-1 else len(exercise_pool)
            day_exercises = exercise_pool[start_idx:end_idx]
            
            if day_exercises:
                # Modalidad predominante
                modalities = [e.get('modality', 'strength') for e in day_exercises]
                main_modality = max(set(modalities), key=modalities.count)
                
                # Duración total
                total_duration = sum(e.get('duration_min', 15) for e in day_exercises)
                
                sessions_by_day[day] = {
                    'name': f'{main_modality.title()} Session',
                    'modality': main_modality,
                    'duration_min': total_duration,
                    'exercises': day_exercises
                }
                
                logger.info(f"  ✅ {day}: {len(day_exercises)} exercises, {main_modality}, {total_duration}min")
                
        reasoning.append(f"Distributed {len(exercise_pool)} exercises across {len(sessions_by_day)} days")
    
    else:
        logger.info("⚠️ No exercise pool provided, using defaults...")
        
        # EJERCICIOS POR DEFECTO
        default_sessions = [
            {
                'day': days_available[0] if len(days_available) > 0 else 'Mon',
                'name': 'Full Body Strength',
                'modality': 'strength',
                'duration_min': 60
            },
            {
                'day': days_available[1] if len(days_available) > 1 else 'Wed',
                'name': 'Cardio Session',
                'modality': 'running',
                'duration_min': 30
            },
            {
                'day': days_available[2] if len(days_available) > 2 else 'Fri',
                'name': 'Upper Body',
                'modality': 'strength',
                'duration_min': 45
            }
        ]
        
        for s in default_sessions:
            sessions_by_day[s['day']] = s
            logger.info(f"  📝 Default: {s['day']} - {s['name']}")
        
        warnings.append("ℹ️ Using default exercise pattern (no pool provided)")
        reasoning.append("Applied default 3-day training split")
    
    # ===== CALCULAR FACTORES DE KCAL =====
    logger.info("🔢 Calculating kcal adjustments...")
    kcal_factors = {}
    
    for day, session in sessions_by_day.items():
        mod = session.get('modality', '').lower()
        if 'strength' in mod:
            kcal_factors[day] = 1.10
        elif mod in ['running', 'cycling', 'swimming']:
            kcal_factors[day] = 1.07
        elif mod in ['yoga', 'pilates']:
            kcal_factors[day] = 1.00
        else:
            kcal_factors[day] = 1.02
        
        logger.info(f"  {day}: {mod} → factor {kcal_factors[day]}")
    
    # Días sin entreno: -5%
    for day in DAY_ORDER:
        if day not in kcal_factors:
            kcal_factors[day] = 0.95
            logger.info(f"  {day}: rest → factor 0.95")
    
    # ===== HORARIO PREFERIDO =====
    pref_time = get_preferred_time(req.preferences)
    reasoning.append(f"Training time set to {pref_time} based on preferences")
    logger.info(f"⏰ Training time: {pref_time}")
    
    # ===== CONSTRUIR CALENDARIO =====
    logger.info("📅 Building 7-day calendar...")
    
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
        meals_list = get_meals_for_day(
            day,
            macros_day,
            req.food.get('daily_meal_plan', []),
            req.profile.diet.preferences
        )
        meals = [Meal(**m) for m in meals_list]
        
        # Score
        score = 0.7 if train else 0.3
        
        # Notes
        notes = [f"factor={factor:.2f}", "deterministic"]
        if train:
            notes.append(f"training={train.modality}")
        
        calendar.append(CalendarDay(
            day=day,
            train=train,
            meals=meals,
            macros_day=MacrosDay(**macros_day),
            score=score,
            notes=notes
        ))
        
        train_info = f"✅ {train.modality}" if train else "❌ rest"
        logger.info(f"  {day}: {train_info}, {len(meals)} meals, {macros_day['kcal']} kcal")
    
    logger.info(f"✅ Calendar built: {len(calendar)} days")
    
    return ComposeResp(
        calendar=calendar,
        warnings=warnings,
        reasoning=reasoning + ["Deterministic fallback with smart distribution"],
        summary={
            "total_training_sessions": len(sessions_by_day),
            "total_meals": sum(len(d.meals) for d in calendar),
            "exercises_distributed": len(exercise_pool),
            "mode": "deterministic_fallback",
            "days_with_training": len(sessions_by_day),
            "days_rest": 7 - len(sessions_by_day)
        }
    )


# ===== HELPERS =====
def calculate_kcal_factors(sessions: List[Dict]) -> Dict[str, float]:
    """Calcula factores de ajuste por tipo de sesión"""
    factors = {}
    
    for s in sessions:
        day = s.get('day')
        if not day:
            continue
        
        modality = (s.get('modality') or '').lower()
        
        if 'strength' in modality:
            factors[day] = 1.10
        elif modality in ['running', 'cycling', 'swimming']:
            factors[day] = 1.07
        else:
            factors[day] = 1.02
    
    for day in DAY_ORDER:
        if day not in factors:
            factors[day] = 0.95
    
    return factors


def redistribute_macros(base: Dict, factor: float) -> Dict:
    """Redistribuye macros manteniendo P y F fijas, ajusta Carbs"""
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
    """Determina horario preferido de entrenamiento"""
    import re
    
    pref = prefs.morning_or_evening or "none"
    free_text = (prefs.free_text or "").lower()
    
    if pref == 'morning' or re.search(r'\b(morning|mañana)\b', free_text):
        return "07:00"
    elif pref == 'evening' or re.search(r'\b(evening|tarde|noche)\b', free_text):
        return "19:00"
    else:
        return "18:00"


def get_meals_for_day(day: str, macros: dict, daily_plan: list, diet_prefs: list) -> list:
    """
    Genera comidas para un día específico
    """
    # Buscar plan del Food Agent
    day_plan = next((d for d in daily_plan if d.get('day') == day), None)
    
    if day_plan and day_plan.get('meals'):
        # Usar comidas del Food Agent
        meals = []
        for m in day_plan['meals']:
            meals.append({
                "time": m.get('time', '12:00'),
                "name": m.get('name', 'Meal'),
                "kcal": m.get('kcal'),
                "items": m.get('items', [])
            })
        return meals
    
    # FALLBACK: Comidas por defecto según preferencias
    is_veggie = 'veggie' in diet_prefs or 'vegetarian' in diet_prefs
    is_high_protein = 'high_protein' in diet_prefs
    
    kcal_breakfast = int(macros['kcal'] * 0.30)
    kcal_lunch = int(macros['kcal'] * 0.40)
    kcal_dinner = int(macros['kcal'] * 0.30)
    
    if is_veggie:
        return [
            {
                "time": "08:30",
                "name": "Breakfast",
                "kcal": kcal_breakfast,
                "items": [
                    {"name": "Overnight oats", "qty": 80, "unit": "g"},
                    {"name": "Soy yogurt", "qty": 150, "unit": "g"},
                    {"name": "Berries", "qty": 100, "unit": "g"}
                ]
            },
            {
                "time": "13:30",
                "name": "Lunch",
                "kcal": kcal_lunch,
                "items": [
                    {"name": "Chickpea curry", "qty": 300, "unit": "g"},
                    {"name": "Brown rice", "qty": 100, "unit": "g"}
                ]
            },
            {
                "time": "20:30",
                "name": "Dinner",
                "kcal": kcal_dinner,
                "items": [
                    {"name": "Tofu stir-fry", "qty": 200, "unit": "g"},
                    {"name": "Quinoa", "qty": 80, "unit": "g"}
                ]
            }
        ]
    elif is_high_protein:
        return [
            {
                "time": "08:30",
                "name": "Breakfast",
                "kcal": kcal_breakfast,
                "items": [
                    {"name": "Eggs", "qty": 3, "unit": "units"},
                    {"name": "Greek yogurt", "qty": 200, "unit": "g"}
                ]
            },
            {
                "time": "13:30",
                "name": "Lunch",
                "kcal": kcal_lunch,
                "items": [
                    {"name": "Grilled chicken breast", "qty": 200, "unit": "g"},
                    {"name": "Sweet potato", "qty": 150, "unit": "g"}
                ]
            },
            {
                "time": "20:30",
                "name": "Dinner",
                "kcal": kcal_dinner,
                "items": [
                    {"name": "Salmon fillet", "qty": 180, "unit": "g"},
                    {"name": "Brown rice", "qty": 100, "unit": "g"}
                ]
            }
        ]
    else:
        return [
            {
                "time": "08:30",
                "name": "Breakfast",
                "kcal": kcal_breakfast,
                "items": [
                    {"name": "Oatmeal with banana", "qty": 80, "unit": "g"}
                ]
            },
            {
                "time": "13:30",
                "name": "Lunch",
                "kcal": kcal_lunch,
                "items": [
                    {"name": "Grilled fish", "qty": 150, "unit": "g"},
                    {"name": "Potatoes", "qty": 200, "unit": "g"}
                ]
            },
            {
                "time": "20:30",
                "name": "Dinner",
                "kcal": kcal_dinner,
                "items": [
                    {"name": "Turkey breast", "qty": 150, "unit": "g"},
                    {"name": "Pasta", "qty": 80, "unit": "g"}
                ]
            }
        ]


# ===== ENDPOINT PRINCIPAL (HÍBRIDO) =====
@app.post("/compose/week", response_model=ComposeResp)
async def compose_week(req: ComposeReq):
    """
    🎯 MODO HÍBRIDO:
    1. Intenta Bedrock Agent (inteligente, usa LLM)
    2. Si falla o no está disponible → Fallback determinista (rápido, confiable)
    """
    start_time = time.time()
    
    logger.info("=" * 80)
    logger.info("📅 NEW REQUEST: /compose/week")
    logger.info("=" * 80)
    logger.info(f"👤 User: {req.profile.user_id}")
    logger.info(f"🎯 Goal: {req.profile.goal}")
    logger.info(f"📊 Exercise pool size: {len(req.sessions)}")
    logger.info(f"📅 Available days: {req.profile.days_available}")
    logger.info(f"🍽️ Food basket provided: {bool(req.food.get('daily_meal_plan'))}")
    logger.info(f"💪 Injuries: {req.profile.injuries if req.profile.injuries else 'None'}")
    
    # ===== INTENTAR BEDROCK AGENT (SMART) =====
    agent_attempted = False
    agent_error = None
    
    if USE_BEDROCK_AGENT and bedrock_agent_runtime and BEDROCK_AGENT_ID:
        agent_attempted = True
        logger.info("=" * 80)
        logger.info("🤖 ATTEMPTING BEDROCK AGENT (Smart Mode)")
        logger.info("=" * 80)
        
        try:
            result = await invoke_bedrock_agent_smart(req)
            
            elapsed = time.time() - start_time
            logger.info("=" * 80)
            logger.info(f"✅ SUCCESS: Bedrock Agent completed")
            logger.info(f"⏱️ Time: {elapsed:.2f}s")
            logger.info("=" * 80)
            
            # Añadir metadata
            if result.summary:
                result.summary['processing_time_seconds'] = round(elapsed, 2)
                result.summary['mode'] = 'bedrock_agent'
            
            return result
            
        except Exception as e:
            agent_error = str(e)
            elapsed = time.time() - start_time
            
            logger.warning("=" * 80)
            logger.warning(f"⚠️ BEDROCK AGENT FAILED after {elapsed:.2f}s")
            logger.warning(f"Error type: {type(e).__name__}")
            logger.warning(f"Error message: {agent_error}")
            logger.warning("🔄 Falling back to deterministic mode...")
            logger.warning("=" * 80)
    
    else:
        reason = []
        if not USE_BEDROCK_AGENT:
            reason.append("USE_BEDROCK_AGENT=false")
        if not bedrock_agent_runtime:
            reason.append("bedrock_agent_runtime not initialized")
        if not BEDROCK_AGENT_ID:
            reason.append("BEDROCK_AGENT_ID not configured")
        
        logger.info("=" * 80)
        logger.info(f"ℹ️ Bedrock Agent skipped: {', '.join(reason)}")
        logger.info("=" * 80)
    
    # ===== FALLBACK DETERMINISTA =====
    logger.info("=" * 80)
    logger.info("🔄 USING DETERMINISTIC FALLBACK")
    logger.info("=" * 80)
    
    fallback_start = time.time()
    result = deterministic_compose(req)
    fallback_elapsed = time.time() - fallback_start
    total_elapsed = time.time() - start_time
    
    # Añadir información del fallback
    if agent_attempted and agent_error:
        result.warnings.insert(0, f"⚠️ Bedrock Agent failed: {agent_error[:100]}...")
    
    if result.summary is None:
        result.summary = {}
    
    result.summary.update({
        'processing_time_seconds': round(total_elapsed, 2),
        'fallback_time_seconds': round(fallback_elapsed, 2),
        'mode': 'deterministic_fallback',
        'agent_attempted': agent_attempted,
        'agent_available': bool(USE_BEDROCK_AGENT and bedrock_agent_runtime and BEDROCK_AGENT_ID)
    })
    
    logger.info("=" * 80)
    logger.info(f"✅ SUCCESS: Deterministic fallback completed")
    logger.info(f"⏱️ Fallback time: {fallback_elapsed:.2f}s")
    logger.info(f"⏱️ Total time: {total_elapsed:.2f}s")
    logger.info("=" * 80)
    
    return result


# ===== RUN =====
if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8003)
