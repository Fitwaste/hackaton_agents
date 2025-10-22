# services/exercises_planner/main_simple.py
"""
Minimal working FastAPI service for debugging endpoint issues
"""
from fastapi import FastAPI, HTTPException
from typing import Optional

app = FastAPI(title="Exercises Planner Debug", version="1.0.0")

@app.get("/healthz")
def healthz():
    """Simple health check"""
    return {"status": "ok", "service": "exercises_debug"}

@app.get("/exercises/healthz")  
def exercises_healthz():
    """Health check with exercises prefix"""
    return {"status": "ok", "service": "exercises_debug", "path": "with_prefix"}

@app.get("/exercises/recommend")
async def recommend_exercises(
    free_text: str = "",
    days_count: int = 4,
    likes: str = "",
    injuries: str = "",
    morning_or_evening: str = "none"
):
    """Debug version of recommend endpoint with exercises prefix"""
    return {
        "exercise_pool": [
            {
                "id": "debug_1",
                "name": "Debug Exercise 1",
                "modality": "strength",
                "rag_score": 0.95
            },
            {
                "id": "debug_2", 
                "name": "Debug Exercise 2",
                "modality": "cardio",
                "rag_score": 0.85
            }
        ],
        "total": 2,
        "query_processed": free_text,
        "source": "debug-endpoint",
        "debug": True,
        "path": "with_exercises_prefix"
    }

@app.get("/exercises/recommend-simple")
async def recommend_exercises_simple(
    free_text: str = "test",
    days_count: int = 3
):
    """Debug simple recommend endpoint with exercises prefix"""
    return {
        "exercise_pool": [{"id": "simple_debug", "name": "Simple Debug Exercise"}],
        "total": 1,
        "query": free_text,
        "source": "debug-simple",
        "path": "with_exercises_prefix"
    }

@app.get("/debug/test")
def debug_test():
    """Test endpoint"""
    return {"message": "Debug endpoint working", "timestamp": "2025-10-20"}

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8002)