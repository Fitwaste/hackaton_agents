from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import List, Dict, Any, Optional, Union
import time, uuid, logging, requests, re

# ---------- Settings ----------
try:
    from services.orchestrator.settings import (
        FOOD_AGENT_URL, FOOD_TIMEOUT_SEC, FOOD_RETRIES,
        EXER_PLANNER_URL, EXER_TIMEOUT_SEC, EXER_RETRIES,
        APP_VERSION, ENVIRONMENT, SCHEDULER_URL,
    )
except Exception:
    from .settings import (
        FOOD_AGENT_URL, FOOD_TIMEOUT_SEC, FOOD_RETRIES,
        EXER_PLANNER_URL, EXER_TIMEOUT_SEC, EXER_RETRIES,
        APP_VERSION, ENVIRONMENT, SCHEDULER_URL,
    )

app = FastAPI(
    title="Orchestrator",
    root_path="/api"  # ⬅️ AÑADIR ESTA LÍNEA
)

# ---------- Helpers ----------
DAY_ORDER = ["Mon","Tue","Wed","Thu","Fri","Sat","Sun"]

def parse_time_pref(free_text: str) -> str:
    txt = (free_text or "").lower()
    if re.search(r"\b(morning|mañana)\b", txt): return "07:00"
    if re.search(r"\b(evening|tarde|noche)\b", txt): return "19:00"
    return "18:00"

# ---------- CORS ----------
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # en prod restringe a tu dominio del frontend
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ---------- Logging ----------
logger = logging.getLogger("orchestrator")
if not logger.handlers:
    h = logging.StreamHandler()
    h.setFormatter(logging.Formatter('%(message)s'))
    logger.addHandler(h)
logger.setLevel(logging.INFO)

# ---------- Models ----------
class Wearable(BaseModel):
    max_hr: Optional[int] = None
    zones: Optional[Dict[str, List[int]]] = None

class Diet(BaseModel):
    preferences: List[str] = []
    exclusions: List[str] = []
    budget_eur_per_week: int = 45

class Profile(BaseModel):
    user_id: str = "demo-user"
    age: int
    sex: str
    height_cm: float
    weight_kg: float
    goal: str
    experience: str
    days_available: List[str]
    equipment: List[str] = []
    injuries: List[str] = []
    diet: Diet
    wearable_data: Optional[Wearable] = None
    location: Optional[str] = "Barcelona"
    exercise_prefs: Optional[Union[str, Dict[str, Any]]] = None

# ---------- Determinista (fallback local) ----------
def mifflin_kcal(p: Profile) -> int:
    s = 5 if p.sex.lower() == "male" else -161
    bmr = 10*p.weight_kg + 6.25*p.height_cm - 5*p.age + s
    pal = 1.4 if len(p.days_available) <= 3 else 1.55
    tdee = bmr * pal
    if p.goal == "fat_loss": return round(tdee * 0.87)
    if p.goal == "gain":     return round(tdee * 1.10)
    if p.goal == "recomp":   return round(tdee * 0.97)
    return round(tdee)

def macro_targets(kcal: int, weight: float) -> Dict[str, int]:
    prot = max(1.8 * weight, 130)
    fat  = max(0.8 * weight, 50)
    carbs = max((kcal - (prot*4 + fat*9)) / 4, 100)
    return {
        "kcal": int(kcal),
        "protein_g": int(round(prot)),
        "carbs_g": int(round(carbs)),
        "fat_g": int(round(fat))
    }

def fitness_tool_backup(profile: Profile) -> Dict[str, Any]:
    kcal = mifflin_kcal(profile)
    macros = macro_targets(kcal, profile.weight_kg)
    return {
        "nutrition": {
            "target_kcal": macros["kcal"],
            "macro_split": {
                "protein_g": macros["protein_g"],
                "carbs_g": macros["carbs_g"],
                "fat_g": macros["fat_g"]
            },
            "notes": ["hidratar 35ml/kg", "30g proteína post-entreno"]
        }
    }

# ---------- External calls ----------
def call_food_agent(body: Dict[str, Any]) -> Dict[str, Any]:
    rid = str(uuid.uuid4())
    
    # Try agent endpoint first, then fallback to optimize_and_plan
    agent_url = f"{FOOD_AGENT_URL}/agent/query"
    optimize_url = f"{FOOD_AGENT_URL}/optimize_and_plan"
    
    # Prepare agent query
    macro_targets = body.get("macro_targets", {})
    preferences = body.get("preferences", {})
    
    agent_query = f"""
    Create a meal plan and shopping list with these requirements:
    - Target calories: {macro_targets.get('kcal', 2000)} kcal
    - Protein: {macro_targets.get('protein_g', 150)}g
    - Carbs: {macro_targets.get('carbs_g', 200)}g  
    - Fat: {macro_targets.get('fat_g', 70)}g
    - Budget: {preferences.get('budget_eur_per_week', 50)}€ per week
    - Preferences: {', '.join(preferences.get('preferences', []))}
    - Exclusions: {', '.join(preferences.get('exclusions', []))}
    
    Please provide a detailed meal plan with specific products and shopping list.
    """
    
    last_err = None
    for attempt in range(FOOD_RETRIES + 1):
        t0 = time.time()
        try:
            # Try agent endpoint first
            agent_body = {
                "query": agent_query,
                "use_agent": True
            }
            
            resp = requests.post(agent_url, json=agent_body, timeout=FOOD_TIMEOUT_SEC,
                                 headers={"X-Request-Id": rid, "Accept":"application/json"})
            latency = int((time.time() - t0)*1000)
            
            if resp.status_code == 200:
                data = resp.json()
                logger.info({"event":"tool_call","tool":"food_agent_bedrock","request_id":rid,
                             "attempt":attempt,"latency_ms":latency,
                             "type":data.get("type", "unknown")})
                
                # Convert agent response to expected format
                return {
                    "basket": [],  # Agent doesn't return structured basket yet
                    "daily_meal_plan": [],  # Agent doesn't return structured plan yet
                    "coverage": {"protein_pct": 0.8, "carb_pct": 0.8, "fat_pct": 0.8},
                    "weekly_cost_eur": preferences.get('budget_eur_per_week', 50),
                    "sustainability_score": 0.8,
                    "substitutions": [],
                    "fallback": False,
                    "agent_response": data.get("response", ""),
                    "session_id": data.get("session_id", ""),
                    "type": "agent_powered"
                }
            
            # If agent fails, try original endpoint
            resp = requests.post(optimize_url, json=body, timeout=FOOD_TIMEOUT_SEC,
                                 headers={"X-Request-Id": rid, "Accept":"application/json"})
            latency = int((time.time() - t0)*1000)
            resp.raise_for_status()
            data = resp.json()
            logger.info({"event":"tool_call","tool":"food_agent_local","request_id":rid,
                         "attempt":attempt,"latency_ms":latency,
                         "weekly_cost":data.get("weekly_cost_eur"),
                         "coverage":data.get("coverage")})
            return data
            
        except Exception as e:
            latency = int((time.time() - t0)*1000)
            last_err = str(e)
            logger.warning({"event":"tool_error","tool":"food_agent","request_id":rid,
                            "attempt":attempt,"latency_ms":latency,"error":last_err})
            time.sleep(0.6*(attempt+1))
    logger.error({"event":"tool_fallback","tool":"food_agent","request_id":rid,"error":last_err})
    return {"basket": [], "daily_meal_plan": [],
            "coverage": {"protein_pct":0,"carb_pct":0,"fat_pct":0},
            "weekly_cost_eur": 0.0, "sustainability_score": 0.0,
            "substitutions": [], "fallback": True,
            "notes": ["Food Agent no conectado en esta demo"]}

# services/orchestrator/main.py

def call_exercises_recommend(profile: Profile) -> Optional[List[Dict[str, Any]]]:
    """
    Llama al endpoint /exercises/recommend para obtener POOL de ejercicios
    (sin distribuir en días - eso lo hace el Scheduler)
    """
    if not EXER_PLANNER_URL:
        return None
    
    rid = str(uuid.uuid4())
    
    # Preparar parámetros
    prefs = profile.exercise_prefs
    if isinstance(prefs, dict):
        free_text = prefs.get("free_text", "")
        likes = prefs.get("likes", [])
        moe = prefs.get("morning_or_evening", "none")
    elif isinstance(prefs, str):
        free_text = prefs
        likes = profile.diet.preferences  # usar preferencias de dieta
        moe = _moe_from_text(prefs)
    else:
        free_text = f"ejercicios para {profile.goal} nivel {profile.experience}"
        likes = []
        moe = "none"
    
    # ⬇️ CAMBIO: GET a /exercises/recommend con query params
    url = f"{EXER_PLANNER_URL}/exercises/recommend"
    params = {
        "free_text": free_text,
        "days_count": len(profile.days_available),
        "likes": ",".join(likes),
        "injuries": ",".join(profile.injuries),
        "morning_or_evening": moe
    }
    
    last_err = None
    for attempt in range(EXER_RETRIES + 1):
        t0 = time.time()
        try:
            resp = requests.get(  # ⬅️ GET en vez de POST
                url,
                params=params,
                timeout=EXER_TIMEOUT_SEC,
                headers={"X-Request-Id": rid, "Accept": "application/json"}
            )
            latency = int((time.time() - t0)*1000)
            resp.raise_for_status()
            data = resp.json()
            
            exercise_pool = data.get("exercise_pool", [])
            
            logger.info({
                "event": "rag_recommend",
                "tool": "exercises_planner",
                "request_id": rid,
                "query": free_text[:50],
                "exercises_found": len(exercise_pool),
                "latency_ms": latency,
                "source": data.get("source")
            })
            
            return exercise_pool  # ⬅️ Devuelve lista de ejercicios
            
        except Exception as e:
            last_err = str(e)
            logger.warning({
                "event": "rag_error",
                "request_id": rid,
                "attempt": attempt,
                "error": last_err
            })
            time.sleep(0.5*(attempt+1))
    
    logger.error({
        "event": "rag_fallback",
        "request_id": rid,
        "error": last_err
    })
    return None

# ---------- Scheduler compose call ----------
def _moe_from_text(txt: str) -> str:
    t = (txt or "").lower()
    if re.search(r"\b(morning|mañana)\b", t): return "morning"
    if re.search(r"\b(evening|tarde|noche)\b", t): return "evening"
    return "none"

def call_scheduler_compose(profile: Profile, preferences: dict, macros: dict,
                           exercise_pool: list, food: dict) -> dict:  # ⬅️ exercise_pool en vez de sessions
    """
    Llama al Scheduler pasándole el POOL de ejercicios para que los distribuya
    """
    url = f"{SCHEDULER_URL}/compose/week"
    body = {
        "profile": {
            "user_id": profile.user_id,
            "age": profile.age,
            "sex": profile.sex,
            "height_cm": profile.height_cm,
            "weight_kg": profile.weight_kg,
            "goal": profile.goal,
            "days_available": profile.days_available,
            "injuries": profile.injuries,
            "diet": {
                "preferences": profile.diet.preferences,
                "exclusions": profile.diet.exclusions,
                "budget_eur_per_week": profile.diet.budget_eur_per_week
            },
            "location": profile.location
        },
        "preferences": preferences,
        "macros_base": macros,
        "exercise_pool": exercise_pool,  # ⬅️ CAMBIO: pool en vez de sessions
        "food": {
            "basket": food.get("basket", []),
            "daily_meal_plan": food.get("daily_meal_plan", []),
            "coverage": food.get("coverage", {}),
            "weekly_cost_eur": food.get("weekly_cost_eur", 0.0),
            "sustainability_score": food.get("sustainability_score", 0.0),
            "fallback": food.get("fallback", False)
        }
    }
    r = requests.post(url, json=body, timeout=10)
    r.raise_for_status()
    return r.json()

# ---------- Endpoints ----------
@app.get("/healthz")
def healthz():
    return {"status": "ok", "service": "orchestrator", "env": ENVIRONMENT}

@app.get("/version")
def version():
    return {"version": APP_VERSION}

@app.post("/orchestrator/plan")
def orchestrate(profile: Profile):
    # (1) Macros deterministas (local)
    fp = fitness_tool_backup(profile)
    macros = {
        "kcal": fp["nutrition"]["target_kcal"],
        "protein_g": fp["nutrition"]["macro_split"]["protein_g"],
        "carbs_g": fp["nutrition"]["macro_split"]["carbs_g"],
        "fat_g": fp["nutrition"]["macro_split"]["fat_g"],
    }

    # (2) Exercises RAG → obtener POOL (sin distribuir)
    exercise_pool = []  # ⬅️ CAMBIO: pool en vez de sessions
    rag_used = False
    
    if EXER_PLANNER_URL and profile.exercise_prefs is not None:
        exercise_pool = call_exercises_recommend(profile) or []  # ⬅️ CAMBIO: nueva función
        rag_used = bool(exercise_pool)
        
        if rag_used:
            logger.info({
                "event": "rag_pool_ready",
                "exercises_in_pool": len(exercise_pool),
                "top_modalities": list({e["modality"] for e in exercise_pool[:5]})
            })

    # (3) Food Agent
    fa = call_food_agent({
        "macro_targets": macros,
        "exclusions": profile.diet.exclusions,
        "budget_eur_per_week": profile.diet.budget_eur_per_week,
        "city": profile.location or "Barcelona"
    })

    # (4) Scheduler → distribuye el pool en días/horarios
    free_text = ""
    if isinstance(profile.exercise_prefs, dict):
        free_text = profile.exercise_prefs.get("free_text", "") or ""
    elif isinstance(profile.exercise_prefs, str):
        free_text = profile.exercise_prefs

    prefs_dict = {
        "free_text": free_text,
        "morning_or_evening": _moe_from_text(free_text),
    }

    warnings = []
    calendar = []
    
    try:
        # ⬇️ CAMBIO: pasar exercise_pool en vez de plan_sessions
        composed = call_scheduler_compose(profile, prefs_dict, macros, exercise_pool, fa or {})
        calendar = composed.get("calendar", [])
        warnings = list(dict.fromkeys(warnings + composed.get("warnings", [])))
    except Exception as e:
        warnings.append(f"Scheduler compose fallback: {e}")

    # (5) Impacto & rationale
    baseline = round((fa or {}).get("weekly_cost_eur", 0.0) * 1.15, 2) if fa else 0.0
    savings  = round(baseline - (fa or {}).get("weekly_cost_eur", 0.0), 2) if fa else 0.0
    waste_kg = round(0.15 * sum(1 for it in (fa or {}).get("basket", []) if it.get("near_expiry_date")), 2) if fa else 0.0
    
    if profile.diet.budget_eur_per_week < 20:
        warnings.append("Presupuesto muy bajo: la cobertura de macros puede ser insuficiente.")
    
    # ⬇️ CAMBIO: rationale mejorado
    if rag_used:
        rationale = f"✨ {len(exercise_pool)} ejercicios seleccionados con IA semántica + distribución inteligente del Scheduler."
    else:
        rationale = "Plan básico. Añade 'exercise_prefs' para personalización con IA."

    return {
        "plan": {
            "duration_weeks": 1,
            "exercises_in_pool": len(exercise_pool),  # ⬅️ CAMBIO
            "rag_powered": rag_used
        },
        "macros": macros,
        "basket": fa,
        "calendar": calendar,  # ⬅️ Lo importante: calendario completo
        "impact": {
            "weekly_savings_eur": savings,
            "waste_avoided_kg": waste_kg
        },
        "warnings": warnings,
        "rationale": rationale
    }

# (opcional) modo autónomo del Scheduler
@app.post("/orchestrator/schedule")
def orchestrator_schedule(profile: Profile):
    url = f"{SCHEDULER_URL}/schedule/week"
    free_text = ""
    if isinstance(profile.exercise_prefs, dict):
        free_text = profile.exercise_prefs.get("free_text", "") or ""
    elif isinstance(profile.exercise_prefs, str):
        free_text = profile.exercise_prefs
    req = {
        "profile": {
            "user_id": profile.user_id,
            "age": profile.age,
            "sex": profile.sex,
            "height_cm": profile.height_cm,
            "weight_kg": profile.weight_kg,
            "goal": profile.goal,
            "days_available": profile.days_available,
            "injuries": profile.injuries,
            "diet": {
                "preferences": profile.diet.preferences,
                "exclusions": profile.diet.exclusions,
                "budget_eur_per_week": profile.diet.budget_eur_per_week
            },
            "location": profile.location
        },
        "preferences": {
            "free_text": free_text,
            "morning_or_evening": _moe_from_text(free_text),
            "likes": profile.diet.preferences,
            "strength_sessions": 2,
            "cardio_sessions": 2,
            "other_sessions": 1
        }
    }
    r = requests.post(url, json=req, timeout=10)
    r.raise_for_status()
    return r.json()
