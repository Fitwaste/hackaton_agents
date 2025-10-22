# services/exercises_planner/main.py
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from typing import List, Dict, Any, Optional
import statistics

from services.exercises_planner.bedrock_rag import get_rag
import os
import requests
from services.exercises_planner import settings

# ----------------- Pydantic Models -----------------
class ExercisePrefs(BaseModel):
    free_text: Optional[str] = ""
    morning_or_evening: Optional[str] = "none"  # morning|evening|none
    likes: List[str] = []  # run|bike|swim|strength|padel...

class PlanRequest(BaseModel):
    days_available: List[str]
    preferences: ExercisePrefs
    injuries: List[str] = []
    city: Optional[str] = "Barcelona"

# ----------------- Plan Builder -----------------
def build_smart_plan(
    days: List[str],
    query: str,
    likes: List[str],
    time_pref: str,
    injuries: List[str]
) -> List[Dict[str, Any]]:
    """
    Construye un plan de entrenamiento balanceado usando RAG semántico
    """
    
    rag = get_rag()
    
    # Buscar ejercicios relevantes (pedir más para tener variedad)
    results = rag.search(
        query=query or "ejercicios variados balanceados",
        top_k=len(days) * 3,
        likes=likes,
        injuries=injuries,
        time_pref=time_pref
    )
    
    if not results:
        return []
    
    # Construir plan día por día con reglas de balanceo
    plan = []
    used_ids = set()
    
    for day in days:
        best_exercise = None
        best_score = -999.0
        
        for result in results:
            ex = result["exercise"]
            ex_id = ex.get("id")
            
            # No repetir ejercicios
            if ex_id in used_ids:
                continue
            
            score = result["score"]
            
            # 🎯 REGLA 1: Evitar entrenar piernas consecutivas
            if plan:
                last_muscles = set(plan[-1].get("muscle_groups", []))
                curr_muscles = set(ex.get("muscle_groups", []))
                
                if "legs" in last_muscles and "legs" in curr_muscles:
                    score -= 0.5  # Penalización fuerte
            
            # 🎯 REGLA 2: Bonus por modalidades preferidas
            if ex.get("modality") in likes:
                score += 0.3
            
            # 🎯 REGLA 3: Match con horario preferido
            if time_pref != "none" and time_pref in ex.get("tags", []):
                score += 0.2
            
            # 🎯 REGLA 4: Evitar alta intensidad consecutiva
            if plan:
                last_intensity = plan[-1].get("intensity", "")
                curr_intensity = ex.get("intensity", "")
                
                if last_intensity == "high" and curr_intensity == "high":
                    score -= 0.3
            
            # 🎯 REGLA 5: Preferir variedad de modalidades
            if plan:
                last_modality = plan[-1].get("modality", "")
                if last_modality == ex.get("modality"):
                    score -= 0.1
            
            # Seleccionar el mejor
            if score > best_score:
                best_score = score
                best_exercise = result
        
        # Agregar al plan
        if best_exercise:
            ex = best_exercise["exercise"]
            used_ids.add(ex.get("id"))
            
            duration_range = ex.get("duration_min", [40, 50])
            avg_duration = int(statistics.mean(duration_range))
            
            plan.append({
                "day": day,
                "modality": ex.get("modality", "session"),
                "name": ex.get("name", "Session"),
                "duration_min": avg_duration,
                "muscle_groups": ex.get("muscle_groups", []),
                "intensity": ex.get("intensity", "moderate"),
                "tags": ex.get("tags", []),
                "id": ex.get("id"),
                "semantic_score": round(best_exercise["score"], 3)
            })
    
    return plan

# ----------------- FastAPI App -----------------
app = FastAPI(
    title="Exercises Planner (Bedrock RAG)",
    description="Servicio de planificación de ejercicios con búsqueda semántica",
    version="2.0.0"
)

@app.on_event("startup")
async def startup_event():
    """Inicializar RAG al arrancar la app"""
    print("🚀 Starting Exercises Planner with Bedrock RAG...")
    get_rag()  # Inicializar el singleton
    print("✅ Ready to serve requests")

@app.get("/healthz")
def healthz():
    """Health check endpoint"""
    rag = get_rag()
    return {
        "status": "ok",
        "service": "exercises_planner_bedrock",
        "exercises_count": len(rag.exercises),
        "embeddings_count": len(rag.embeddings),
        "version": "2.0.0"
    }

@app.post("/exercises/plan")
def plan_v2(req: PlanRequest):
    """
    🎯 Genera un plan de entrenamiento personalizado
    
    Usa búsqueda semántica con Bedrock embeddings para encontrar
    los ejercicios más relevantes según las preferencias del usuario.
    """
    
    prefs = req.preferences
    
    # Construir plan
    sessions = build_smart_plan(
        days=req.days_available,
        query=prefs.free_text,
        likes=prefs.likes,
        time_pref=prefs.morning_or_evening,
        injuries=req.injuries
    )
    
    # Generar notas
    notes = []
    if not sessions:
        notes.append("⚠️ No se encontraron ejercicios apropiados. Intenta con otros criterios.")
    elif len(sessions) < len(req.days_available):
        notes.append(f"⚠️ Solo se pudieron planificar {len(sessions)}/{len(req.days_available)} días.")
        
    if req.injuries:
        notes.append(f"✅ Plan ajustado evitando: {', '.join(req.injuries)}")
    
    if prefs.likes:
        notes.append(f"✅ Priorizando: {', '.join(prefs.likes)}")
    
    # Verificar balance
    leg_days = sum(1 for s in sessions if "legs" in s.get("muscle_groups", []))
    if leg_days > len(sessions) * 0.7:
        notes.append("⚠️ Muchos días de piernas. Considera agregar más variedad.")
    
    return {
        "sessions": sessions,
        "notes": notes,
        "source": "bedrock-semantic-rag",
        "metadata": {
            "total_days": len(req.days_available),
            "planned_days": len(sessions),
            "city": req.city
        }
    }

@app.post("/plan")
def plan_alias(req: Dict[str, Any]):
    """
    🔄 Endpoint de compatibilidad con versión anterior
    """
    days = req.get("days_available", [])
    preferences = req.get("preferences", {}) or {}
    injuries = (req.get("profile", {}) or {}).get("injuries") or req.get("injuries", [])
    city = (req.get("profile", {}) or {}).get("city") or req.get("city", "Barcelona")
    
    return plan_v2(PlanRequest(
        days_available=days,
        preferences=ExercisePrefs(**preferences),
        injuries=injuries,
        city=city
    ))

@app.get("/exercises/search")
def search_exercises(
    q: str,
    limit: int = 5,
    likes: Optional[str] = None,
    injuries: Optional[str] = None
):
    """
    🔍 Búsqueda semántica de ejercicios (para testing/debug)
    
    Ejemplo: /exercises/search?q=cardio intenso&limit=3&likes=run,bike
    """
    rag = get_rag()
    
    likes_list = likes.split(",") if likes else []
    injuries_list = injuries.split(",") if injuries else []
    
    results = rag.search(
        query=q,
        top_k=limit,
        likes=likes_list,
        injuries=injuries_list
    )
    
    return {
        "query": q,
        "total_results": len(results),
        "results": [
            {
                "id": r["exercise"].get("id"),
                "name": r["exercise"].get("name"),
                "modality": r["exercise"].get("modality"),
                "intensity": r["exercise"].get("intensity"),
                "score": round(r["score"], 3),
                "muscle_groups": r["exercise"].get("muscle_groups", [])
            }
            for r in results
        ]
    }

@app.get("/exercises/recommend")
def recommend_exercises(
    free_text: str = "",
    days_count: int = 4,
    likes: str = "",
    injuries: str = "",
    morning_or_evening: str = "none"
):
    """
    🎯 Endpoint específico para el Orchestrator
    Devuelve POOL de ejercicios sin asignar a días
    """
    rag = get_rag()

    likes_list = [l.strip() for l in likes.split(",") if l.strip()]
    injuries_list = [i.strip() for i in injuries.split(",") if i.strip()]

    # Hardcoded lambda agent call
    agent_url = "https://ptqkrdfdipexb4sfnkztkrqvuu0dmccl.lambda-url.eu-west-1.on.aws/exercise/recommend"
    try:
        payload = {"prompt": f"Quiero un plan de {days_count} días: {free_text}. Preferencias: {likes}. Lesiones: {injuries}."}
        resp = requests.post(agent_url, json=payload, timeout=8)
        resp.raise_for_status()
        try:
            data = resp.json()
            if isinstance(data, dict) and data.get("exercise_pool"):
                return data
            if isinstance(data, dict) and data.get("response"):
                return {"exercise_pool": [], "total": 0, "agent_text": data.get("response")}
            return {"exercise_pool": [], "total": 0, "agent_text": str(data)}
        except ValueError:
            return {"exercise_pool": [], "total": 0, "agent_text": resp.text}
    except Exception as e:
        print(f"Agent call failed: {e}. Falling back to RAG.")

    # Buscar ejercicios relevantes
    results = rag.search(
        query=free_text or "ejercicios variados equilibrados",
        top_k=days_count * 3,
        likes=likes_list,
        injuries=injuries_list,
        time_pref=morning_or_evening
    )

    exercise_pool = []
    for r in results:
        ex = r["exercise"]
        duration_range = ex.get("duration_min", [40, 50])
        avg_duration = sum(duration_range) // len(duration_range)

        exercise_pool.append({
            "id": ex.get("id"),
            "name": ex.get("name"),
            "modality": ex.get("modality"),
            "intensity": ex.get("intensity"),
            "duration_min": avg_duration,
            "muscle_groups": ex.get("muscle_groups", []),
            "tags": ex.get("tags", []),
            "indoor": ex.get("indoor", False),
            "contraindications": ex.get("contraindications", []),
            "rag_score": round(r["score"], 3)
        })

    return {
        "exercise_pool": exercise_pool,
        "total": len(exercise_pool),
        "query_processed": free_text,
        "source": "bedrock-semantic-rag"
    }


@app.get("/exercises/{exercise_id}")
def get_exercise(exercise_id: str):
    """
    📋 Obtiene detalles de un ejercicio específico
    """
    rag = get_rag()
    exercise = rag.get_exercise_by_id(exercise_id)
    
    if not exercise:
        raise HTTPException(status_code=404, detail=f"Exercise {exercise_id} not found")
    
    return exercise

@app.get("/exercises")
def list_exercises(
    modality: Optional[str] = None,
    intensity: Optional[str] = None,
    indoor: Optional[bool] = None,
    limit: int = 20
):
    """
    📚 Lista ejercicios con filtros opcionales
    """
    rag = get_rag()
    exercises = rag.exercises
    
    # Aplicar filtros
    if modality:
        exercises = [e for e in exercises if e.get("modality") == modality]
    if intensity:
        exercises = [e for e in exercises if e.get("intensity") == intensity]
    if indoor is not None:
        exercises = [e for e in exercises if e.get("indoor", False) == indoor]
    
    return {
        "total": len(exercises),
        "limit": limit,
        "exercises": exercises[:limit]
    }

@app.get("/exercises/recommend")
def recommend_exercises(
    free_text: str = "",
    days_count: int = 4,
    likes: str = "",
    injuries: str = "",
    morning_or_evening: str = "none"
):
    """
    🎯 Endpoint específico para el Orchestrator
    Devuelve POOL de ejercicios sin asignar a días
    """
    rag = get_rag()
    
    likes_list = [l.strip() for l in likes.split(",") if l.strip()]
    injuries_list = [i.strip() for i in injuries.split(",") if i.strip()]
    
    # Hardcode the external agent URL (Lambda) to call
    agent_url = "https://ptqkrdfdipexb4sfnkztkrqvuu0dmccl.lambda-url.eu-west-1.on.aws/exercise/recommend"
    if agent_url:
        try:
            payload = {
                "prompt": f"Quiero un plan de {days_count} días para: {free_text}. Preferencias: {likes}. Lesiones: {injuries}."
            }
            resp = requests.post(agent_url, json=payload, timeout=8)
            resp.raise_for_status()
            # Agent may return plain text or JSON - try to parse JSON first
            try:
                data = resp.json()
                # If agent returns a nested structure, try to find 'exercise_pool' or 'response'
                if isinstance(data, dict) and data.get("exercise_pool"):
                    return data
                if isinstance(data, dict) and data.get("response"):
                    return {"exercise_pool": [], "total": 0, "agent_text": data.get("response")}
                # Fallback to put the text in agent_text
                return {"exercise_pool": [], "total": 0, "agent_text": str(data)}
            except ValueError:
                # Not JSON, return text
                return {"exercise_pool": [], "total": 0, "agent_text": resp.text}
        except Exception as e:
            print(f"Agent call failed: {e}. Falling back to RAG.")

    # Buscar ejercicios relevantes
    results = rag.search(
        query=free_text or "ejercicios variados equilibrados",
        top_k=days_count * 3,  # 3x para dar opciones al Scheduler
        likes=likes_list,
        injuries=injuries_list,
        time_pref=morning_or_evening
    )
    
    exercise_pool = []
    for r in results:
        ex = r["exercise"]
        duration_range = ex.get("duration_min", [40, 50])
        avg_duration = sum(duration_range) // len(duration_range)
        
        exercise_pool.append({
            "id": ex.get("id"),
            "name": ex.get("name"),
            "modality": ex.get("modality"),
            "intensity": ex.get("intensity"),
            "duration_min": avg_duration,
            "muscle_groups": ex.get("muscle_groups", []),
            "tags": ex.get("tags", []),
            "indoor": ex.get("indoor", False),
            "contraindications": ex.get("contraindications", []),
            "rag_score": round(r["score"], 3)
        })
    
    return {
        "exercise_pool": exercise_pool,
        "total": len(exercise_pool),
        "query_processed": free_text,
        "source": "bedrock-semantic-rag"
    }

@app.get("/stats")
def get_stats():
    """
    📊 Estadísticas del catálogo de ejercicios
    """
    rag = get_rag()
    exercises = rag.exercises
    
    modalities = {}
    intensities = {}
    muscle_groups = {}
    
    for ex in exercises:
        # Contar modalidades
        mod = ex.get("modality", "unknown")
        modalities[mod] = modalities.get(mod, 0) + 1
        
        # Contar intensidades
        intensity = ex.get("intensity", "unknown")
        intensities[intensity] = intensities.get(intensity, 0) + 1
        
        # Contar grupos musculares
        for mg in ex.get("muscle_groups", []):
            muscle_groups[mg] = muscle_groups.get(mg, 0) + 1
    
    return {
        "total_exercises": len(exercises),
        "modalities": modalities,
        "intensities": intensities,
        "muscle_groups": muscle_groups,
        "embeddings_ready": len(rag.embeddings) > 0
    }

# Para ejecutar localmente
if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=settings.APP_PORT)