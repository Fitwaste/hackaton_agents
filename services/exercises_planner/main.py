from fastapi import FastAPI
from pydantic import BaseModel
from typing import List, Dict, Any, Optional
import os, json, re, random, statistics
from services.exercises_planner import settings  # ✅ ahora sí existe


# ----------------- data loader (local o S3) -----------------
def load_exercises() -> List[Dict[str,Any]]:
    if settings.EXERCISES_BUCKET:
        import boto3
        s3 = boto3.client("s3", region_name=settings.AWS_REGION)
        obj = s3.get_object(Bucket=settings.EXERCISES_BUCKET, Key=settings.EXERCISES_KEY)
        return json.loads(obj["Body"].read())
    here = os.path.dirname(__file__)
    with open(os.path.join(here, "data", "exercises.json"), "r", encoding="utf-8") as f:
        return json.load(f)

# ----------------- RAG simple (token overlap + likes + tiempo) -----------------
TOKEN_RE = re.compile(r"[a-záéíóúüñ0-9']+")

def tokenize(txt: str) -> List[str]:
    return [t for t in TOKEN_RE.findall((txt or "").lower()) if len(t) > 2]

def score_item(item: Dict[str,Any], q_tokens: List[str], likes: List[str], time_pref: str, injuries: List[str]) -> float:
    # filtro duro por contraindicaciones
    inj_text = " ".join([i.lower() for i in injuries or []])
    for c in item.get("contraindications", []):
        if c and c.lower() in inj_text:
            return -1e9

    searchable = " ".join([
        item.get("name",""), " ".join(item.get("tags",[])),
        item.get("modality",""), item.get("intensity","")
    ]).lower()
    tokens_item = set(tokenize(searchable))

    overlap    = len(tokens_item & set(q_tokens))
    like_bonus = 3 if item.get("modality","") in set(likes or []) else 0
    time_bonus = 1 if time_pref and time_pref in tokens_item else 0

    outdoor_bias = 0
    if any(w in q_tokens for w in ["montaña","trail","exterior","parque"]):
        outdoor_bias = 1 if not item.get("indoor", False) else -1

    return overlap + like_bonus + time_bonus + outdoor_bias

def pick_for_days(days: List[str], items: List[Dict[str,Any]], query: str, likes: List[str], time_pref: str, injuries: List[str]) -> List[Dict[str,Any]]:
    random.seed(settings.EX_RANDOM_SEED)
    q_tokens = tokenize(query or "")
    scored = [(score_item(it, q_tokens, likes, time_pref, injuries), it) for it in items]
    scored = [x for x in scored if x[0] > -1e5]
    scored.sort(key=lambda x: (x[0] + random.random()*0.05), reverse=True)

    plan = []
    i = 0
    for d in days:
        pick = None
        for j in range(i, len(scored)):
            candidate = scored[j][1]
            # evitar "legs" dos días seguidos
            if plan and ("legs" in plan[-1].get("muscle_groups",[])) and ("legs" in candidate.get("muscle_groups",[])):
                continue
            pick = candidate
            i = j + 1
            break
        if not pick and scored:
            pick = scored[min(len(scored)-1, i)][1]; i += 1
        if not pick:
            break
        dur_range = pick.get("duration_min",[40,50])
        dur = round(statistics.mean(dur_range))
        plan.append({
            "day": d,
            "modality": pick.get("modality","session"),
            "name": pick.get("name","Session"),
            "duration_min": int(dur),
            "muscle_groups": pick.get("muscle_groups",[]),
            "intensity": pick.get("intensity","moderate")
        })
    # quick fix doble-legs
    for k in range(1,len(plan)):
        if "legs" in plan[k-1]["muscle_groups"] and "legs" in plan[k]["muscle_groups"]:
            if k+1 < len(plan):
                plan[k], plan[k+1] = plan[k+1], plan[k]
    return plan

# ----------------- API -----------------
class ExercisePrefs(BaseModel):
    free_text: Optional[str] = ""
    morning_or_evening: Optional[str] = "morning"    # morning|evening|any
    likes: List[str] = []                             # run|bike|swim|strength|padel|football...

class PlanRequest(BaseModel):
    days_available: List[str]
    preferences: ExercisePrefs
    injuries: List[str] = []
    city: Optional[str] = "Barcelona"

app = FastAPI(title="Exercises Planner (RAG)")

@app.get("/healthz")
def healthz(): return {"status":"ok","service":"exercises_planner"}

@app.post("/exercises/plan")
def plan(req: PlanRequest):
    data = load_exercises()
    prefs = req.preferences
    sessions = pick_for_days(req.days_available, data, prefs.free_text or "", prefs.likes, prefs.morning_or_evening, req.injuries)

    notes = []
    if prefs.morning_or_evening=="morning":
        notes.append("Sesiones colocadas con sesgo de mañana (si aplica).")
    if any("ankle" in i.lower() for i in req.injuries):
        notes.append("Se evitó encadenar deportes con cambios bruscos (pádel/fútbol).")
    if not sessions:
        notes.append("Añade más ejercicios al corpus para este prompt.")

    return {"sessions": sessions, "notes": notes}
