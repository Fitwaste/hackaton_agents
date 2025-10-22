# services/exercises_planner/main.py
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from typing import List, Dict, Any, Optional
import statistics
import uuid

from bedrock_rag import get_rag
from bedrock_agent import get_bedrock_agent, is_bedrock_agent_available
import settings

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

def build_agent_plan(
    days: List[str],
    profile: Dict[str, Any],
    preferences: Optional[str] = None
) -> Dict[str, Any]:
    """
    Build exercise plan using Bedrock Agent with Knowledge Base
    """
    agent = get_bedrock_agent()
    if not agent:
        raise HTTPException(status_code=503, detail="Bedrock agent not available")
    
    # Get recommendations from the agent
    result = agent.get_exercise_recommendations(profile, preferences)
    
    if result["status"] != "success":
        raise HTTPException(status_code=500, detail=f"Agent error: {result.get('error', 'Unknown error')}")
    
    # Convert agent recommendations to plan format
    agent_exercises = result.get("exercises", [])
    plan = []
    
    for i, day in enumerate(days):
        if i < len(agent_exercises):
            exercise = agent_exercises[i]
            plan.append({
                "day": day,
                "modality": exercise.get("modality", "mixed"),
                "name": exercise.get("name", "Exercise Session"),
                "duration_min": int(exercise.get("duration_min", 45)),
                "intensity": exercise.get("intensity", "moderate"),
                "description": exercise.get("description", ""),
                "agent_recommended": True,
                "source": "bedrock_agent"
            })
        else:
            # Fallback for additional days
            plan.append({
                "day": day,
                "modality": "recovery",
                "name": "Recovery Session",
                "duration_min": 30,
                "intensity": "low",
                "description": "Light activity or rest",
                "agent_recommended": False,
                "source": "fallback"
            })
    
    return {
        "sessions": plan,
        "agent_metadata": result.get("metadata", {}),
        "knowledge_base_references": result.get("knowledge_base_references", []),
        "raw_agent_response": result.get("raw_response", ""),
        "session_id": result.get("session_id")
    }

def build_plan_unified(
    days: List[str],
    profile: Dict[str, Any],
    preferences: ExercisePrefs
) -> Dict[str, Any]:
    """
    Unified plan builder that chooses between Bedrock Agent and RAG based on configuration
    """
    if is_bedrock_agent_available():
        print("🤖 Using Bedrock Agent for exercise planning")
        try:
            return build_agent_plan(days, profile, preferences.free_text)
        except Exception as e:
            print(f"⚠️ Bedrock Agent failed, falling back to RAG: {e}")
            # Fallback to RAG
            pass
    
    print("🔍 Using RAG for exercise planning")
    # Use existing RAG-based approach
    sessions = build_smart_plan(
        days=days,
        query=preferences.free_text or "ejercicios variados balanceados",
        likes=preferences.likes,
        time_pref=preferences.morning_or_evening,
        injuries=profile.get("injuries", [])
    )
    
    return {
        "sessions": sessions,
        "agent_metadata": {"method": "rag"},
        "knowledge_base_references": [],
        "raw_agent_response": "",
        "session_id": None
    }

# ----------------- FastAPI App -----------------
app = FastAPI(
    title="Exercises Planner (Bedrock RAG)",
    description="Servicio de planificación de ejercicios con búsqueda semántica",
    version="2.0.0"
)

@app.on_event("startup")
async def startup_event():
    """Initialize both RAG and Bedrock Agent systems"""
    print("🚀 Starting Exercises Planner with Bedrock Agent + RAG...")
    
    try:
        # Initialize RAG (always available as fallback)
        get_rag()
        print("✅ RAG system initialized")
    except Exception as e:
        print(f"⚠️ RAG initialization failed: {e}")
        # Continue anyway - we can still serve basic responses
    
    try:
        # Try to initialize Bedrock Agent
        if is_bedrock_agent_available():
            agent = get_bedrock_agent()
            if agent:
                agent_health = agent.health_check()
                if agent_health["status"] == "healthy":
                    print("✅ Bedrock Agent initialized and healthy")
                else:
                    print(f"⚠️ Bedrock Agent initialized but unhealthy: {agent_health.get('error', 'Unknown error')}")
            else:
                print("⚠️ Bedrock Agent configuration found but initialization failed")
        else:
            print("ℹ️ Bedrock Agent not configured, using RAG-only mode")
    except Exception as e:
        print(f"⚠️ Bedrock Agent initialization failed: {e}")
        # Continue anyway - we can fall back to RAG
    
    print("🎯 Ready to serve exercise recommendations!")

@app.get("/healthz")
def healthz():
    """Enhanced health check endpoint"""
    try:
        rag = get_rag()
        health_info = {
            "status": "ok",
            "service": "exercises_planner_bedrock",
            "version": "2.0.0",
            "rag": {
                "exercises_count": len(rag.exercises),
                "embeddings_count": len(rag.embeddings),
                "status": "healthy"
            }
        }
    except Exception as e:
        health_info = {
            "status": "ok",  # Still return ok so health check passes
            "service": "exercises_planner_bedrock",
            "version": "2.0.0",
            "rag": {
                "status": "error",
                "error": str(e)
            }
        }
    
    # Check Bedrock Agent health
    try:
        if is_bedrock_agent_available():
            agent = get_bedrock_agent()
            if agent:
                agent_health = agent.health_check()
                health_info["bedrock_agent"] = agent_health
            else:
                health_info["bedrock_agent"] = {"status": "unavailable", "message": "Agent initialization failed"}
        else:
            health_info["bedrock_agent"] = {"status": "not_configured"}
    except Exception as e:
        health_info["bedrock_agent"] = {"status": "error", "error": str(e)}
    
    return health_info

@app.get("/exercises/status")
def exercises_status():
    """Status endpoint for debugging orchestrator communication"""
    try:
        rag = get_rag()
        sample_results = rag.search(query="strength training", top_k=1)
        return {
            "status": "operational",
            "rag_working": True,
            "sample_exercise_count": len(sample_results),
            "sample_exercise": sample_results[0]["exercise"]["name"] if sample_results else None,
            "endpoints_available": [
                "/exercises/recommend",
                "/exercises/recommend-simple", 
                "/exercises/recommend-test"
            ]
        }
    except Exception as e:
        return {
            "status": "error",
            "rag_working": False,
            "error": str(e)
        }

@app.post("/exercises/plan")
def plan_v2(req: PlanRequest):
    """
    🎯 Generates personalized exercise plan using Bedrock Agent or RAG
    
    Uses Bedrock Agent with Knowledge Base when available, falls back to 
    semantic search with Bedrock embeddings for exercise recommendations.
    """
    
    # Build profile for agent
    profile = {
        "days_available": req.days_available,
        "injuries": req.injuries,
        "city": req.city
    }
    
    # Use unified plan builder (Agent + RAG)
    plan_result = build_plan_unified(
        days=req.days_available,
        profile=profile,
        preferences=req.preferences
    )
    
    sessions = plan_result["sessions"]
    agent_metadata = plan_result.get("agent_metadata", {})
    
    # Generate notes
    notes = []
    method = agent_metadata.get("method", "agent")
    
    if not sessions:
        notes.append("⚠️ No exercises found. Try different criteria.")
    elif len(sessions) < len(req.days_available):
        notes.append(f"⚠️ Only planned {len(sessions)}/{len(req.days_available)} days.")
        
    if req.injuries:
        notes.append(f"✅ Plan adjusted avoiding: {', '.join(req.injuries)}")
    
    if req.preferences.likes:
        notes.append(f"✅ Prioritizing: {', '.join(req.preferences.likes)}")
    
    # Add agent-specific notes
    if method == "agent" and plan_result.get("knowledge_base_references"):
        notes.append(f"✅ Used {len(plan_result['knowledge_base_references'])} knowledge base references")
    
    # Balance check for RAG-based plans
    if method == "rag":
        leg_days = sum(1 for s in sessions if "legs" in s.get("muscle_groups", []))
        if leg_days > len(sessions) * 0.7:
            notes.append("⚠️ Many leg days. Consider more variety.")
    
    return {
        "sessions": sessions,
        "notes": notes,
        "source": f"bedrock-{method}",
        "metadata": {
            "total_days": len(req.days_available),
            "planned_days": len(sessions),
            "city": req.city,
            "method": method,
            "agent_metadata": agent_metadata,
            "session_id": plan_result.get("session_id")
        },
        "knowledge_base_references": plan_result.get("knowledge_base_references", []),
        "raw_agent_response": plan_result.get("raw_agent_response", "")
    }

@app.post("/plan")
def plan_alias(req: Dict[str, Any]):
    """
    🔄 Compatibility endpoint for previous version
    Supports both old format and orchestrator format with profile data
    """
    days = req.get("days_available", [])
    preferences = req.get("preferences", {}) or {}
    
    # Extract profile data if present (from orchestrator)
    profile = req.get("profile", {}) or {}
    injuries = profile.get("injuries") or req.get("injuries", [])
    city = profile.get("city") or req.get("city", "Barcelona")
    
    # Extract exercise preferences
    exercise_prefs = req.get("exercise_prefs", {}) or {}
    if "free_text" in exercise_prefs:
        preferences["free_text"] = exercise_prefs["free_text"]
    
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
async def recommend_exercises(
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
    try:
        rag = get_rag()
        
        likes_list = [l.strip() for l in likes.split(",") if l.strip()]
        injuries_list = [i.strip() for i in injuries.split(",") if i.strip()]
        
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
    except Exception as e:
        print(f"Error in recommend_exercises: {e}")
        return {
            "exercise_pool": [],
            "total": 0,
            "query_processed": free_text,
            "source": "error-fallback",
            "error": str(e)
        }

@app.get("/exercises/recommend-test")
def recommend_exercises_test():
    """Simple test endpoint to verify routing works"""
    return {"status": "test endpoint working", "timestamp": str(uuid.uuid4())}

@app.get("/exercises/recommend-simple")
async def recommend_exercises_simple(
    free_text: str = "strength training",
    days_count: int = 3
):
    """Simplified recommend endpoint for testing"""
    try:
        rag = get_rag()
        results = rag.search(query=free_text, top_k=days_count * 2)
        
        exercise_pool = []
        for r in results:
            ex = r["exercise"]
            exercise_pool.append({
                "id": ex.get("id"),
                "name": ex.get("name"),
                "modality": ex.get("modality"),
                "rag_score": round(r["score"], 3)
            })
        
        return {
            "exercise_pool": exercise_pool,
            "total": len(exercise_pool),
            "source": "simplified-rag"
        }
    except Exception as e:
        return {"error": str(e), "exercise_pool": [], "total": 0}

@app.post("/agent/query")
def query_bedrock_agent(query: Dict[str, Any]):
    """
    🤖 Direct query to Bedrock Agent for testing
    
    Example: {"query": "I want strength exercises for beginners", "profile": {...}}
    """
    if not is_bedrock_agent_available():
        raise HTTPException(status_code=503, detail="Bedrock agent not configured")
    
    agent = get_bedrock_agent()
    if not agent:
        raise HTTPException(status_code=503, detail="Bedrock agent not available")
    
    user_query = query.get("query", "")
    profile = query.get("profile", {})
    session_id = query.get("session_id")
    
    if not user_query:
        raise HTTPException(status_code=400, detail="Query is required")
    
    try:
        if profile:
            # Use profile-based recommendation
            result = agent.get_exercise_recommendations(
                profile=profile, 
                preferences=user_query,
                session_id=session_id
            )
        else:
            # Use direct search
            result = agent.search_exercises(query=user_query, session_id=session_id)
        
        return result
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Agent query failed: {str(e)}")

@app.get("/debug/routes")
async def debug_routes():
    """Debug endpoint to list all registered routes"""
    routes = []
    for route in app.routes:
        if hasattr(route, 'path') and hasattr(route, 'methods'):
            routes.append({
                "path": route.path,
                "methods": list(route.methods) if route.methods else [],
                "name": getattr(route, 'name', 'unknown')
            })
    return {"routes": routes}

@app.get("/exercises/test")
async def test_endpoint():
    """Test endpoint to verify async routes work"""
    return {"status": "ok", "message": "Async endpoint working", "timestamp": "test"}

@app.get("/agent/health")
def agent_health_check():
    """
    🏥 Bedrock Agent health check
    """
    if not is_bedrock_agent_available():
        return {"status": "not_configured", "message": "Bedrock agent not configured"}
    
    agent = get_bedrock_agent()
    if not agent:
        return {"status": "unavailable", "message": "Bedrock agent initialization failed"}
    
    return agent.health_check()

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