# services/scheduler/main.py
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field, ValidationError
from typing import List, Dict, Any, Optional
import os, re, json, time

# ====== CONFIG ======
USE_LLM            = os.getenv("USE_LLM", "true").lower() == "true"
AWS_REGION         = os.getenv("AWS_REGION", "eu-west-1")
BEDROCK_MODEL      = os.getenv("BEDROCK_MODEL", "anthropic.claude-3-5-sonnet-20241022-v2:0")
LLM_MAX_TOKENS     = int(os.getenv("LLM_MAX_TOKENS", "2200"))
LLM_TEMPERATURE    = float(os.getenv("LLM_TEMPERATURE", "0.2"))
LLM_TIMEOUT_SEC    = int(os.getenv("LLM_TIMEOUT_SEC", "15"))

# Dependencias opcionales (solo si USE_LLM)
bedrock_client = None
if USE_LLM:
    try:
        import boto3
        bedrock_client = boto3.client("bedrock-runtime", region_name=AWS_REGION)
    except Exception:
        bedrock_client = None

# ====== MODELOS I/O ======
DAY_ORDER = ["Mon","Tue","Wed","Thu","Fri","Sat","Sun"]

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
    morning_or_evening: Optional[str] = "none"  # morning|evening|none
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

# ---- Salida validada ----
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

# ====== HEURÍSTICAS (fallback) ======
import requests

def parse_time_pref(free_text: str, fall: str = "18:00") -> str:
    txt = (free_text or "").lower()
    if re.search(r"\b(morning|mañana)\b", txt): return "07:00"
    if re.search(r"\b(evening|tarde|noche)\b", txt): return "19:00"
    return fall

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

def score_day(train, meals, prefs: Prefs) -> float:
    if not train: return 0.2
    want = "07:00" if prefs.morning_or_evening=="morning" else ("19:00" if prefs.morning_or_evening=="evening" else None)
    time_alignment = 1.0 if (want and train["time"]==want) else (0.6 if want else 0.8)
    injury_safety = 1.0
    mod = (train.get("modality") or "").lower()
    txt = (prefs.free_text or "").lower()
    if "ankle" in txt and mod in ("football","padel","plyometrics"): injury_safety = 0.3
    outdoor_bias = 1.0 if any(w in (prefs.free_text or "").lower() for w in ["trail","montaña","parque","exterior","outdoor"]) else 0.5
    macro_coverage = 1.0 if meals else 0.6
    weekly_cost = 0.8
    return 0.35*time_alignment + 0.30*injury_safety + 0.10*outdoor_bias + 0.15*macro_coverage + 0.10*weekly_cost

def deterministic_compose(req: ComposeReq) -> ComposeResp:
    prefs = req.preferences
    macros = req.macros_base
    sessions = req.sessions or []
    food = req.food or {}

    factors = kcal_factors(sessions)
    per_day = {d: redistribute(macros, factors.get(d,0.95)) for d in DAY_ORDER}

    base_time_guess = "07:00" if prefs.morning_or_evening=="morning" else ("19:00" if prefs.morning_or_evening=="evening" else "18:00")
    base_time = parse_time_pref(prefs.free_text or "", fall=base_time_guess)

    by_day = {s["day"]: s for s in sessions if s.get("day")}
    calendar: List[CalendarDay] = []
    for d in DAY_ORDER:
        train = None
        if d in by_day:
            s = by_day[d]
            train = TrainBlock(
                time=base_time,
                name=s.get("name","Session"),
                modality=(s.get("modality") or s.get("type") or "session"),
                duration_min=int(s.get("duration_min") or s.get("conditioning",{}).get("duration_min") or 45)
            )
        meals_dicts = meals_from_food_or_fallback(food, d, per_day[d])
        meals_objs = [Meal(**m) for m in meals_dicts]
        cd = CalendarDay(
            day=d,
            train=train,
            meals=meals_objs,
            macros_day=MacrosDay(**per_day[d]),
            score=round(score_day(train.model_dump() if train else None, meals_dicts, prefs), 2),
            notes=[f"factor_kcal={factors.get(d,0.95):.2f}"]
        )
        calendar.append(cd)
    warnings = []
    if food.get("fallback"): warnings.append("FoodAgent inyectado venía en fallback.")
    return ComposeResp(calendar=calendar, warnings=warnings)

# ====== LLM AGENT ======
LLM_SYS_PROMPT = """You are a scheduling agent for fitness and nutrition.
You receive:
- a user profile,
- preferences (including morning/evening),
- a base daily macro target (kcal, protein_g, carbs_g, fat_g),
- candidate training sessions for the week,
- a food plan (basket + daily_meal_plan + coverage + weekly_cost).

Your job: return a 7-day calendar with:
- train block (if there is a session that day): time (HH:MM), name, modality, duration_min
- 3–4 meals using provided daily_meal_plan if present; otherwise fallback 3 meals (08:30/13:30/20:30)
- per-day macros adjusted by training (strength ~ +10%; low cardio z1/z2 +5%; other cardio +8%; no training -5%)
- carbs should be the balancing macro (protein/fat fixed)
- include per-day "score" in [0,1] based on time-alignment, injury safety, outdoor preference, macro coverage, and weekly cost neutrality
- include "notes" (e.g., factor_kcal=1.10)

STRICT RULES:
- Output **ONLY** valid JSON that matches the provided JSON schema.
- Use day keys in order: ["Mon","Tue","Wed","Thu","Fri","Sat","Sun"].
- Times must be "07:00" for morning, "19:00" for evening, else infer from text or fallback 18:00.
"""

def _json_schema() -> Dict[str, Any]:
    # Minimal JSON schema for validation on model side (the Python side uses Pydantic anyway)
    return {
        "type":"object",
        "properties":{
            "calendar":{"type":"array","minItems":7,"maxItems":7,"items":{
                "type":"object",
                "properties":{
                    "day":{"type":"string"},
                    "train":{"type":["object","null"],"properties":{
                        "time":{"type":"string"},
                        "name":{"type":"string"},
                        "modality":{"type":"string"},
                        "duration_min":{"type":"integer"}
                    }, "required":["time","name","modality","duration_min"]},
                    "meals":{"type":"array","items":{
                        "type":"object",
                        "properties":{
                            "time":{"type":"string"},
                            "name":{"type":"string"},
                            "kcal":{"type":["integer","null"]},
                            "items":{"type":["array","null"]}
                        },
                        "required":["time","name"]
                    }},
                    "macros_day":{"type":"object","properties":{
                        "kcal":{"type":"integer"},
                        "protein_g":{"type":"integer"},
                        "carbs_g":{"type":"integer"},
                        "fat_g":{"type":"integer"}
                    }, "required":["kcal","protein_g","carbs_g","fat_g"]},
                    "score":{"type":"number"},
                    "notes":{"type":"array","items":{"type":"string"}}
                },
                "required":["day","meals","macros_day","score","notes"]
            }},
            "warnings":{"type":"array","items":{"type":"string"}}
        },
        "required":["calendar","warnings"]
    }

def call_bedrock_claude(req: ComposeReq) -> ComposeResp:
    if bedrock_client is None:
        raise RuntimeError("Bedrock client not available")

    user_payload = {
        "profile": req.profile.model_dump(),
        "preferences": req.preferences.model_dump(),
        "macros_base": req.macros_base,
        "sessions": req.sessions,
        "food": req.food,
        "day_order": DAY_ORDER
    }

    schema = _json_schema()
    # Anthropic Claude messages format
    body = {
        "anthropic_version": "bedrock-2023-05-31",
        "max_tokens": LLM_MAX_TOKENS,
        "temperature": LLM_TEMPERATURE,
        "system": LLM_SYS_PROMPT + "\nReturn STRICT JSON; no markdown, no extra text.",
        "messages": [
            {"role": "user", "content": [
                {"type": "text", "text": "Here is the input JSON:"},
                {"type": "text", "text": json.dumps(user_payload, ensure_ascii=False)},
                {"type": "text", "text": "JSON schema (for structure and types):"},
                {"type": "text", "text": json.dumps(schema)}
            ]}
        ]
    }

    t0 = time.time()
    resp = bedrock_client.invoke_model(
        modelId=BEDROCK_MODEL,
        accept="application/json",
        contentType="application/json",
        body=json.dumps(body).encode("utf-8")
    )
    raw = resp["body"].read().decode("utf-8")
    parsed = json.loads(raw)

    # Claude-in-Bedrock: answer in parsed["content"][0]["text"]
    text = ""
    if isinstance(parsed, dict) and "content" in parsed and parsed["content"]:
        text = parsed["content"][0].get("text","")
    if not text:
        raise RuntimeError("Empty response from LLM")

    # ensure pure JSON (some models sneak code fences)
    text = text.strip()
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?", "", text).strip()
        text = re.sub(r"```$", "", text).strip()

    try:
        obj = json.loads(text)
    except Exception as e:
        raise RuntimeError(f"LLM returned non-JSON: {e}")

    try:
        return ComposeResp(**obj)
    except ValidationError as ve:
        raise RuntimeError(f"LLM JSON failed validation: {ve}")

# ====== API ======
app = FastAPI(title="Scheduler (Agent/LLM + fallback)")

@app.get("/healthz")
def healthz():
    return {"status":"ok","service":"scheduler","use_llm": USE_LLM}

@app.post("/compose/week", response_model=ComposeResp)
def compose_week(req: ComposeReq):
    # 1) Try LLM
    if USE_LLM:
        try:
            return call_bedrock_claude(req)
        except Exception as e:
            # fall through to deterministic
            return deterministic_compose(req).model_dump() | {
                "warnings": [f"LLM fallback: {str(e)}"]
            }
    # 2) Deterministic fallback (if USE_LLM disabled)
    return deterministic_compose(req)
