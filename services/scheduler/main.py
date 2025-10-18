from fastapi import FastAPI
from pydantic import BaseModel
from typing import List, Dict, Any, Optional
import requests

from . import settings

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

class Req(BaseModel):
    profile: Profile
    preferences: Prefs

# ---------- Helpers ----------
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

def call_rag(days, prefs: Dict[str,Any], injuries, city):
    body = {"days_available": days, "preferences": prefs, "injuries": injuries, "city": city}
    url = f"{settings.RAG_URL}/rag/plan_workouts"
    return requests.post(url, json=body, timeout=settings.TIMEOUT_SEC).json()

def call_grocery(macros, diet: Dict[str,Any], city):
    body = {
        "macro_targets": macros,
        "preferences": diet.get("preferences", []),
        "exclusions": diet.get("exclusions", []),
        "budget_eur_per_week": diet.get("budget_eur_per_week", 45),
        "city": city
    }
    url = f"{settings.GROCERY_URL}/optimize_and_plan"
    try:
        return requests.post(url, json=body, timeout=settings.TIMEOUT_SEC).json()
    except Exception:
        # Fallback vacío para no romper la UI
        return {"basket": [], "daily_meal_plan": [], "coverage": {"protein_pct":0,"carb_pct":0,"fat_pct":0},
                "weekly_cost_eur": 0.0, "sustainability_score": 0.0, "fallback": True}

def kcal_factors(sessions: List[Dict[str,Any]]) -> Dict[str,float]:
    f = {}
    for s in sessions:
        day = s["day"]; mod = s["modality"]; inten = s.get("intensity","")
        if mod=="strength": f[day] = 1.10
        elif mod in ("run","bike","swim"):
            f[day] = 1.05 if inten in ("z1","z2","technique") else 1.08
        elif mod in ("padel","football"): f[day] = 1.08
        else: f[day] = 1.02
    # días no asignados → ligero -5%
    for d in ["Mon","Tue","Wed","Thu","Fri","Sat","Sun"]:
        if d not in f: f[d] = 0.95
    return f

def redistribute(base, factor):
    protein_g = base["protein_g"]; fat_g = base["fat_g"]
    kcal_day = int(round(base["kcal"]*factor))
    pf_kcal = protein_g*4 + fat_g*9
    carbs_kcal = max(kcal_day - pf_kcal, 100)
    carbs_g = int(round(carbs_kcal/4))
    return {"kcal": kcal_day, "protein_g": protein_g, "carbs_g": carbs_g, "fat_g": fat_g}

# ---------- API ----------
app = FastAPI(title="Global Scheduler")

@app.get("/healthz")
def healthz(): return {"status":"ok","service":"scheduler"}

@app.post("/schedule/week")
def schedule_week(req: Req):
    p = req.profile
    prefs = req.preferences.model_dump()

    # 1) Macros base
    kcal = mifflin_kcal(p.sex, p.age, p.height_cm, p.weight_kg, p.goal, p.days_available)
    macros = base_macros(kcal, p.weight_kg)

    # 2) Entrenos por RAG
    rag = call_rag(p.days_available, prefs, p.injuries, p.location)
    sessions = rag.get("sessions", [])

    # 3) Cesta/plan comidas
    food = call_grocery(macros, p.diet.model_dump(), p.location)

    # 4) Ajustes kcal por día
    factors = kcal_factors(sessions)
    per_day = {d: redistribute(macros, factors.get(d,0.95)) for d in ["Mon","Tue","Wed","Thu","Fri","Sat","Sun"]}

    hour = "07:00" if prefs.get("morning_or_evening")=="morning" else ("19:00" if prefs.get("morning_or_evening")=="evening" else "18:00")
    by_day = {s["day"]: s for s in sessions}

    calendar = []
    for d in ["Mon","Tue","Wed","Thu","Fri","Sat","Sun"]:
        train = None
        if d in by_day:
            s = by_day[d]
            train = {"time": hour, "name": s["name"], "modality": s["modality"], "duration_min": s["duration_min"]}
        # si el grocery trae daily_meal_plan, podríamos elegir comidas para ese día (si existe)
        calendar.append({
            "day": d,
            "train": train,
            "macros_day": per_day[d],
            "notes": [f"factor_kcal={factors.get(d,0.95):.2f}"]
        })

    warnings = []
    if food.get("fallback"):
        warnings.append("Grocery Agent aún no disponible (fallback).")

    return {
        "macros_base": macros,
        "workouts": rag,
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
