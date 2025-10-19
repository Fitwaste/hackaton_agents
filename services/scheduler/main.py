from fastapi import FastAPI
from pydantic import BaseModel
from typing import List, Dict, Any, Optional
import requests, re

# ✅ pon esto
try:
    import settings
except Exception:
    # por si alguna vez lo ejecutas como paquete
    from services.scheduler import settings
DAY_ORDER = ["Mon","Tue","Wed","Thu","Fri","Sat","Sun"]

# ---------- Models ----------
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
    morning_or_evening: Optional[str] = "morning"
    likes: List[str] = []
    strength_sessions: Optional[int] = 2
    cardio_sessions: Optional[int] = 2
    other_sessions: Optional[int] = 1

class Priorities(BaseModel):
    time_alignment: float = 0.35
    injury_safety: float = 0.30
    outdoor_bias: float = 0.10
    macro_coverage: float = 0.15
    weekly_cost: float = 0.10

class Req(BaseModel):
    profile: Profile
    preferences: Prefs
    priorities: Optional[Priorities] = None

# ---------- Helpers ----------
def parse_time_pref(free_text: str, fall: str = "18:00") -> str:
    txt = (free_text or "").lower()
    if re.search(r"\b(morning|mañana)\b", txt): return "07:00"
    if re.search(r"\b(evening|tarde|noche)\b", txt): return "19:00"
    return fall

def mifflin_kcal(sex, age, h, w, goal, days):
    s = 5 if sex.lower()=="male" else -161
    bmr = 10*w + 6.25*h - 5*age + s
    pal = 1.4 if len(days)<=3 else 1.55
    tdee = bmr*pal
    if goal=="fat_loss": return round(tdee*0.87)
    if goal=="gain":     return round(tdee*1.10)
    if goal=="recomp":   return round(tdee*0.97)
    return round(tdee)

def base_macros(kcal, weight):
    p = max(1.8*weight, 130); f = max(0.8*weight, 50)
    c = max((kcal - (p*4 + f*9))/4, 100)
    return {"kcal": int(kcal), "protein_g": int(round(p)), "carbs_g": int(round(c)), "fat_g": int(round(f))}

def call_agents_as_agent(days, prefs: Dict[str,Any], injuries, city) -> Dict[str,Any]:
    """Exercises/Agents-as-Agent"""
    body = {"days_available": days, "preferences": prefs, "injuries": injuries, "city": city}
    url = f"{settings.AGENTS_URL}/exercises/plan"   # <- tu endpoint del planner
    r = requests.post(url, json=body, timeout=settings.TIMEOUT_SEC)
    r.raise_for_status()
    return r.json()

def call_food_agent(macros, diet: Dict[str,Any], city) -> Dict[str,Any]:
    body = {
        "macro_targets": macros,
        "preferences": diet.get("preferences", []),
        "exclusions": diet.get("exclusions", []),
        "budget_eur_per_week": diet.get("budget_eur_per_week", 45),
        "city": city
    }
    url = f"{settings.FOOD_URL}/optimize_and_plan"
    try:
        r = requests.post(url, json=body, timeout=settings.TIMEOUT_SEC)
        r.raise_for_status()
        return r.json()
    except Exception:
        return {"basket": [], "daily_meal_plan": [], "coverage": {"protein_pct":0,"carb_pct":0,"fat_pct":0},
                "weekly_cost_eur": 0.0, "sustainability_score": 0.0, "fallback": True}

def kcal_factors(sessions: List[Dict[str,Any]]) -> Dict[str,float]:
    f = {}
    for s in sessions or []:
        day = s.get("day")
        mod = (s.get("modality") or s.get("type") or "").lower()
        inten = (s.get("intensity") or "").lower()
        if not day: continue
        if "strength" in mod:
            f[day] = 1.10
        elif mod in ("run","bike","swim"):
            f[day] = 1.05 if inten in ("z1","z2","technique") else 1.08
        elif mod in ("padel","football"):
            f[day] = 1.08
        else:
            f[day] = 1.02
    for d in DAY_ORDER:
        if d not in f: f[d] = 0.95
    return f

def redistribute(base, factor):
    protein_g = base["protein_g"]; fat_g = base["fat_g"]
    kcal_day = int(round(base["kcal"]*factor))
    pf_kcal = protein_g*4 + fat_g*9
    carbs_kcal = max(kcal_day - pf_kcal, 100)
    carbs_g = int(round(carbs_kcal/4))
    return {"kcal": kcal_day, "protein_g": protein_g, "carbs_g": carbs_g, "fat_g": fat_g}

def meals_from_food_or_fallback(food: Dict[str,Any], day: str, macros_day: Dict[str,int]) -> List[Dict[str,Any]]:
    plan = food.get("daily_meal_plan") or []
    by_day = {d.get("day"): d for d in plan}
    if day in by_day and by_day[day].get("meals"):
        slots = [("08:30","breakfast"), ("13:30","lunch"), ("20:30","dinner")]
        meals = []
        for m in by_day[day]["meals"]:
            name = (m.get("name") or "Meal")
            name_l = name.lower()
            hh = "18:00"
            for t, key in slots:
                if key in name_l:
                    hh = t; break
            meals.append({"time": hh, "name": name, "kcal": None, "items": m.get("items",[])})
        return sorted(meals, key=lambda x: x["time"])
    # fallback 3 comidas
    kcal = macros_day["kcal"]
    return [
        {"time":"08:30","name":"Breakfast","kcal": int(round(kcal*0.30))},
        {"time":"13:30","name":"Lunch","kcal":     int(round(kcal*0.40))},
        {"time":"20:30","name":"Dinner","kcal":    int(round(kcal*0.30))},
    ]

def score_day(train, meals, prefs: Prefs, prio: Priorities) -> float:
    """Puntúa cómo de bien cuadra el día con las prioridades."""
    if not train:
        # sin entreno, poco valor pero sin penalizar fuerte
        return 0.2

    # 1) alineación de hora
    want = "07:00" if prefs.morning_or_evening=="morning" else ("19:00" if prefs.morning_or_evening=="evening" else None)
    time_alignment = 1.0 if (want and train["time"]==want) else (0.6 if want else 0.8)

    # 2) seguridad por lesión (penaliza si hiere)
    injury_safety = 1.0
    mod = (train.get("modality") or "").lower()
    txt = (prefs.free_text or "").lower()
    if "ankle" in txt and mod in ("football","padel","plyometrics"):
        injury_safety = 0.3

    # 3) outdoor bias (si usuario menciona trail/parque y el entreno es outdoor)
    outdoor_bias = 0.5
    if any(w in (prefs.free_text or "").lower() for w in ["trail","montaña","parque","exterior","outdoor"]):
        # asume outdoor si modalidad no marca indoor explícito
        outdoor_bias = 1.0

    # 4) macro coverage (si hay meals, mejor)
    macro_coverage = 1.0 if meals else 0.6

    # 5) weekly cost (no lo sabemos por día, usamos neutro 0.8; el coste es global)
    weekly_cost = 0.8

    return (
        prio.time_alignment * time_alignment +
        prio.injury_safety * injury_safety +
        prio.outdoor_bias * outdoor_bias +
        prio.macro_coverage * macro_coverage +
        prio.weekly_cost * weekly_cost
    )

# ---------- API ----------
app = FastAPI(title="Global Scheduler")

@app.get("/healthz")
def healthz(): return {"status":"ok","service":"scheduler"}

@app.post("/schedule/week")
def schedule_week(req: Req):
    p = req.profile
    prefs = req.preferences
    prio = req.priorities or Priorities()

    # 1) Macros base
    kcal = mifflin_kcal(p.sex, p.age, p.height_cm, p.weight_kg, p.goal, p.days_available)
    macros = base_macros(kcal, p.weight_kg)

    # 2) Llamadas a agentes
    agents = call_agents_as_agent(p.days_available, prefs.model_dump(), p.injuries, p.location)
    sessions = agents.get("sessions", []) or (agents.get("plan") or {}).get("sessions", [])
    food = call_food_agent(macros, p.diet.model_dump(), p.location)

    # 3) Ajuste de macros por día en función de entreno
    factors = kcal_factors(sessions)
    per_day = {d: redistribute(macros, factors.get(d,0.95)) for d in DAY_ORDER}

    # 4) Hora base
    base_time = "07:00" if prefs.morning_or_evening=="morning" else ("19:00" if prefs.morning_or_evening=="evening" else "18:00")
    base_time = parse_time_pref(prefs.free_text or "", fall=base_time)

    by_day = {s["day"]: s for s in sessions if s.get("day")}

    # 5) Construir calendario + aplicar scoring (prioridades)
    calendar = []
    for d in DAY_ORDER:
        train = None
        if d in by_day:
            s = by_day[d]
            train = {
                "time": base_time,
                "name": s.get("name","Session"),
                "modality": (s.get("modality") or s.get("type") or "session"),
                "duration_min": int(s.get("duration_min") or s.get("conditioning",{}).get("duration_min") or 45)
            }
        meals = meals_from_food_or_fallback(food, d, per_day[d])
        calendar.append({
            "day": d,
            "train": train,
            "meals": meals,
            "macros_day": per_day[d],
            "score": score_day(train, meals, prefs, prio),
            "notes": [f"factor_kcal={factors.get(d,0.95):.2f}"]
        })

    # 6) Warnings
    warnings = []
    if food.get("fallback"):
        warnings.append("FoodAgent aún no disponible (fallback).")

    return {
        "macros_base": macros,
        "workouts": agents,
        "food": {
            "basket": food.get("basket",[]),
            "daily_meal_plan": food.get("daily_meal_plan",[]),
            "coverage": food.get("coverage",{}),
            "weekly_cost_eur": food.get("weekly_cost_eur",0.0),
            "sustainability_score": food.get("sustainability_score",0.0),
            "fallback": food.get("fallback",True)
        },
        "calendar": calendar,
        "warnings": warnings
    }
