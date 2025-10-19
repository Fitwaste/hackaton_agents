from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import List, Dict, Any, Optional, Union
import os, time, uuid, logging, requests, re

# ---------- Settings ----------
try:
    from services.orchestrator.settings import (
        FOOD_AGENT_URL, FOOD_TIMEOUT_SEC, FOOD_RETRIES,
        EXER_PLANNER_URL, EXER_TIMEOUT_SEC, EXER_RETRIES,
        APP_VERSION, ENVIRONMENT,
        SCHEDULER_URL,   # 👈 añade esto en settings.py
    )
except Exception:
    from .settings import (
        FOOD_AGENT_URL, FOOD_TIMEOUT_SEC, FOOD_RETRIES,
        EXER_PLANNER_URL, EXER_TIMEOUT_SEC, EXER_RETRIES,
        APP_VERSION, ENVIRONMENT,
        SCHEDULER_URL,   # 👈 añade esto en settings.py
    )

app = FastAPI(title="Orchestrator")

# ---------- Helpers ----------
DAY_ORDER = ["Mon","Tue","Wed","Thu","Fri","Sat","Sun"]

def parse_time_pref(free_text: str) -> str:
    txt = (free_text or "").lower()
    if re.search(r"\b(morning|mañana)\b", txt): return "07:00"
    if re.search(r"\b(evening|tarde|noche)\b", txt): return "19:00"
    return "18:00"

def kcal_factors_from_sessions(sessions):
    f = {}
    for s in sessions or []:
        day = s.get("day")
        mod = (s.get("modality") or s.get("type") or "").lower()
        inten = (s.get("intensity") or "").lower()
        if not day: continue
        if "strength" in mod: f[day] = 1.10
        elif mod in ("run","bike","swim"):
            f[day] = 1.05 if inten in ("z1","z2","technique") else 1.08
        elif mod in ("padel","football"): f[day] = 1.08
        else: f[day] = 1.02
    for d in DAY_ORDER:
        if d not in f: f[d] = 0.95
    return f

def redistribute_day(macros_base, factor):
    protein_g = macros_base["protein_g"]; fat_g = macros_base["fat_g"]
    kcal_day = int(round(macros_base["kcal"] * factor))
    pf_kcal = protein_g*4 + fat_g*9
    carbs_kcal = max(kcal_day - pf_kcal, 100)
    carbs_g = int(round(carbs_kcal/4))
    return {"kcal": kcal_day, "protein_g": protein_g, "carbs_g": carbs_g, "fat_g": fat_g}

def meals_from_food_or_fallback(food, day, macros_day):
    plan = food.get("daily_meal_plan") or []
    by_day = {d.get("day"): d for d in plan}
    if day in by_day and by_day[day].get("meals"):
        meals = []
        slots = [("08:30","breakfast"), ("13:30","lunch"), ("20:30","dinner")]
        k_by_name = {"breakfast":0.30, "lunch":0.40, "dinner":0.30}
        for m in by_day[day].get("meals", []):
            name = (m.get("name") or "Meal").lower()
            t = "18:00"
            for hh, key in slots:
                if key in name: t = hh; break
            kcal = int(round(macros_day["kcal"] * k_by_name.get(name, 0.33)))
            meals.append({"time": t, "name": m.get("name","Meal"), "kcal": kcal})
        meals.sort(key=lambda x: x["time"])
        return meals
    kcal = macros_day["kcal"]
    return [
        {"time":"08:30","name":"Breakfast","kcal": int(round(kcal*0.30))},
        {"time":"13:30","name":"Lunch","kcal":     int(round(kcal*0.40))},
        {"time":"20:30","name":"Dinner","kcal":    int(round(kcal*0.30))},
    ]

# ---------- CORS ----------
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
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

# ---------- Local fallback ----------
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

def build_sessions_backup(p: Profile) -> Dict[str, Any]:
    days = p.days_available or ["Mon","Wed","Fri","Sun"]
    z2 = [120, 140]
    rpe = "7" if p.experience == "beginner" else "7-8"
    base = [
        {"name": "Goblet Squat", "sets": 3, "reps": "10-12", "RPE": rpe},
        {"name": "DB Bench",     "sets": 3, "reps": "8-10",  "RPE": rpe},
        {"name": "One-arm Row",  "sets": 3, "reps": "10-12", "RPE": rpe},
    ]
    if any("ankle" in x.lower() for x in p.injuries):
        base = [b for b in base if "Squat" not in b["name"]] + \
               [{"name":"Split Squat (asistido)","sets":3,"reps":"10","RPE":rpe}]

    if "dumbbells" not in [e.lower() for e in p.equipment]:
        base = [
            {"name":"Push-Up", "sets":3, "reps":"AMRAP", "RPE":"6-7"},
            {"name":"Incline Push-Up","sets":3,"reps":"AMRAP","RPE":"6-7"},
            {"name":"Backpack Row","sets":3,"reps":"12-15","RPE":"7"},
        ]

    sessions = []
    for d in days:
        if d in ["Mon","Fri"]:
            sessions.append({"day": d, "type": "Strength",
                             "blocks": base,
                             "conditioning": {"type":"Z2","duration_min":25,"target_hr":z2}})
        elif d in ["Wed","Sat"]:
            sessions.append({"day": d, "type": "Cardio Z2",
                             "blocks": [],
                             "conditioning": {"type":"Z2","duration_min":40,"target_hr":z2}})
        else:
            sessions.append({"day": d, "type": "Long Run Z2",
                             "blocks": [],
                             "conditioning": {"type":"Z2","duration_min":55,"target_hr":z2}})
    return {"duration_weeks": 1, "sessions": sessions}

def fitness_tool_backup(profile: Profile) -> Dict[str, Any]:
    kcal = mifflin_kcal(profile)
    macros = macro_targets(kcal, profile.weight_kg)
    plan = build_sessions_backup(profile)
    return {
        "plan": plan,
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

def call_exercises_planner(profile: Profile) -> Optional[Dict[str, Any]]:
    if not EXER_PLANNER_URL:
        return None
    rid = str(uuid.uuid4())
    url = f"{EXER_PLANNER_URL}/plan"
    last_err = None
    prefs = profile.exercise_prefs
    if isinstance(prefs, dict):
        preferences = prefs
    else:
        preferences = {"free_text": prefs or ""}

    body = {
        "profile": {
            "age": profile.age,
            "sex": profile.sex,
            "experience": profile.experience,
            "injuries": profile.injuries,
            "city": profile.location,
        },
        "days_available": profile.days_available,
        "preferences": preferences
    }

    for attempt in range(EXER_RETRIES + 1):
        t0 = time.time()
        try:
            resp = requests.post(url, json=body, timeout=EXER_TIMEOUT_SEC,
                                 headers={"X-Request-Id": rid, "Accept":"application/json"})
            latency = int((time.time() - t0)*1000)
            resp.raise_for_status()
            data = resp.json()
            sess = len((data.get("plan") or {}).get("sessions", [])) or len(data.get("sessions", []))
            logger.info({"event":"tool_call","tool":"exercises_planner","request_id":rid,
                         "attempt":attempt,"latency_ms":latency,"sessions": sess})
            return data
        except Exception as e:
            latency = int((time.time() - t0)*1000)
            last_err = str(e)
            logger.warning({"event":"tool_error","tool":"exercises_planner","request_id":rid,
                            "attempt":attempt,"latency_ms":latency,"error":last_err})
            time.sleep(0.5*(attempt+1))
    logger.error({"event":"tool_fallback","tool":"exercises_planner","request_id":rid,"error":last_err})
    return None

# ---------- Scheduler call ----------
def _moe_from_text(txt: str) -> str:
    t = (txt or "").lower()
    if re.search(r"\b(morning|mañana)\b", t): return "morning"
    if re.search(r"\b(evening|tarde|noche)\b", t): return "evening"
    return "morning"

def call_scheduler(profile: Profile) -> Dict[str, Any]:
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
    url = f"{SCHEDULER_URL}/schedule/week"
    r = requests.post(url, json=req, timeout=FOOD_TIMEOUT_SEC)
    r.raise_for_status()
    return r.json()

# ---------- Endpoints ----------
@app.get("/healthz")
def healthz():
    return {"status": "ok", "service": "orchestrator", "env": ENVIRONMENT}

@app.get("/version")
def version():
    return {"version": APP_VERSION}

# Mantienes tu endpoint original (fallback local + food)
@app.post("/orchestrator/plan")
def orchestrate(profile: Profile):
    fp = fitness_tool_backup(profile)
    macros = {
        "kcal": fp["nutrition"]["target_kcal"],
        "protein_g": fp["nutrition"]["macro_split"]["protein_g"],
        "carbs_g": fp["nutrition"]["macro_split"]["carbs_g"],
        "fat_g": fp["nutrition"]["macro_split"]["fat_g"],
    }
    plan_sessions = fp["plan"]["sessions"]

    rag_used = False
    if EXER_PLANNER_URL and profile.exercise_prefs is not None:
        xp = call_exercises_planner(profile)
        if xp:
            new_sessions = (xp.get("plan") or {}).get("sessions") or xp.get("sessions")
            if new_sessions:
                plan_sessions = new_sessions
                rag_used = True
                fp_notes = fp["nutrition"].get("notes", [])
                rag_notes = xp.get("notes", [])
                fp["nutrition"]["notes"] = list(dict.fromkeys(fp_notes + rag_notes))
            if "nutrition" in xp and "macro_split" in xp["nutrition"]:
                macros = {
                    "kcal": xp["nutrition"]["target_kcal"],
                    "protein_g": xp["nutrition"]["macro_split"]["protein_g"],
                    "carbs_g": xp["nutrition"]["macro_split"]["carbs_g"],
                    "fat_g": xp["nutrition"]["macro_split"]["fat_g"],
                }

    fa = call_food_agent({
        "macro_targets": macros,
        "exclusions": profile.diet.exclusions,
        "budget_eur_per_week": profile.diet.budget_eur_per_week,
        "city": profile.location or "Barcelona"
    })

    warnings = []
    if profile.diet.budget_eur_per_week < 20:
        warnings.append("Presupuesto muy bajo: la cobertura de macros puede ser insuficiente.")
    baseline = round(fa["weekly_cost_eur"] * 1.15, 2) if fa else 0.0
    savings  = round(baseline - fa["weekly_cost_eur"], 2) if fa else 0.0
    waste_kg = round(0.15 * sum(1 for it in fa.get("basket", []) if it.get("near_expiry_date")), 2) if fa else 0.0
    rationale = "Plan de respaldo (tool local)." if not rag_used else "Sesiones personalizadas (Exercises Planner RAG) + macros."

    free_text = ""
    if isinstance(profile.exercise_prefs, dict):
        free_text = profile.exercise_prefs.get("free_text", "") or ""
    elif isinstance(profile.exercise_prefs, str):
        free_text = profile.exercise_prefs
    train_time = parse_time_pref(free_text)

    factors = kcal_factors_from_sessions(plan_sessions)
    per_day = {d: redistribute_day(macros, factors.get(d, 0.95)) for d in DAY_ORDER}
    by_day_session = {s.get("day"): s for s in (plan_sessions or [])}

    calendar = []
    for d in DAY_ORDER:
        train = None
        if d in by_day_session:
            s = by_day_session[d]
            modality = (s.get("modality") or s.get("type") or "session").lower()
            train = {
                "time": train_time,
                "name": s.get("name") or s.get("type","Session"),
                "modality": modality,
                "duration_min": int(s.get("duration_min") or s.get("conditioning",{}).get("duration_min") or 45)
            }
        meals = meals_from_food_or_fallback(fa, d, per_day[d])
        calendar.append({
            "day": d,
            "train": train,
            "meals": meals,
            "macros_day": per_day[d],
            "notes": [f"factor_kcal={factors.get(d,0.95):.2f}"]
        })

    return {
        "plan": {"duration_weeks": 1, "sessions": plan_sessions},
        "macros": macros,
        "basket": fa,
        "impact": {"weekly_savings_eur": savings, "waste_avoided_kg": waste_kg},
        "warnings": warnings,
        "rationale": rationale,
        "calendar": calendar
    }

# Nuevo: orquestación vía Scheduler (fuente de verdad para el calendario)
@app.post("/orchestrator/schedule")
def orchestrator_schedule(profile: Profile):
    return call_scheduler(profile)
