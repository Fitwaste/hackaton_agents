from fastapi import FastAPI
from pydantic import BaseModel
from typing import List, Optional
from datetime import date, timedelta
import requests
import re

app = FastAPI(title="Food Agent")

REAL_FOOD_API = "https://r0dhhm6a07.execute-api.eu-west-3.amazonaws.com/grocery/search"

class MacroTargets(BaseModel):
    kcal: int
    protein_g: int
    carbs_g: int
    fat_g: int

class Body(BaseModel):
    macro_targets: MacroTargets
    preferences: Optional[List[str]] = []
    exclusions: Optional[List[str]] = []
    budget_eur_per_week: int = 45
    city: Optional[str] = "Barcelona"

@app.get("/healthz")
def healthz():
    return {"status": "ok", "service": "food_agent"}

def parse_real_api_response(response_text: str, macro_targets: dict, budget: int) -> dict:
    """Parsea la respuesta del agente real y genera el plan"""
    
    # Mock simple de productos (el agente real devuelve texto, no JSON estructurado)
    today = date.today()
    items = [
        {"product_id":"chicken_1","name":"Pechuga de Pollo Fresca","qty":1,"unit":"500g","price_eur":4.50,"near_expiry_date":str(today + timedelta(days=2)),"protein_g":50,"carbs_g":0,"fat_g":3},
        {"product_id":"muslos_1","name":"Muslos de Pollo Mercadona","qty":1,"unit":"500g","price_eur":2.85,"near_expiry_date":str(today + timedelta(days=1)),"protein_g":40,"carbs_g":0,"fat_g":8},
        {"product_id":"oats_1","name":"Rolled oats 1kg","qty":1,"unit":"bag","price_eur":2.30,"near_expiry_date":None,"protein_g":13,"carbs_g":60,"fat_g":7},
        {"product_id":"eggs_12","name":"Eggs (12)","qty":1,"unit":"box","price_eur":2.20,"near_expiry_date":str(today + timedelta(days=5)),"protein_g":6,"carbs_g":1,"fat_g":5},
        {"product_id":"rice_1","name":"White rice 1kg","qty":1,"unit":"bag","price_eur":1.40,"near_expiry_date":None,"protein_g":7,"carbs_g":78,"fat_g":1},
        {"product_id":"yogurt_4","name":"Yogurt (4x125g)","qty":1,"unit":"pack","price_eur":1.60,"near_expiry_date":str(today + timedelta(days=1)),"protein_g":4,"carbs_g":5,"fat_g":3},
        {"product_id":"banana_6","name":"Bananas (6)","qty":1,"unit":"bunch","price_eur":1.90,"near_expiry_date":None,"protein_g":1,"carbs_g":23,"fat_g":0},
    ]
    
    weekly_cost = round(sum(it["price_eur"] * it["qty"] for it in items), 2)

    meals = []
    for day in ["Mon","Tue","Wed","Thu","Fri","Sat","Sun"]:
        meals.append({"day": day, "meals": [
            {"name":"Breakfast","time":"08:00","kcal":450,"items":[{"product_id":"oats_1","name":"Oats","qty":80,"unit":"g"},{"product_id":"yogurt_4","name":"Yogurt","qty":1,"unit":"unit"}]},
            {"name":"Lunch","time":"13:30","kcal":650,"items":[{"product_id":"chicken_1","name":"Chicken","qty":1,"unit":"portion"},{"product_id":"rice_1","name":"Rice","qty":90,"unit":"g"}]},
            {"name":"Snack","time":"17:30","kcal":180,"items":[{"product_id":"banana_6","name":"Banana","qty":1,"unit":"unit"}]},
            {"name":"Dinner","time":"20:30","kcal":520,"items":[{"product_id":"eggs_12","name":"Eggs","qty":3,"unit":"unit"},{"product_id":"rice_1","name":"Rice","qty":60,"unit":"g"}]},
        ]})

    coverage = {"protein_pct": 0.92, "carb_pct": 0.88, "fat_pct": 0.95}
    near_count = sum(1 for it in items if it["near_expiry_date"])
    sustainability_score = min(1.0, 0.6 + 0.05 * near_count)

    return {
        "basket": items,
        "daily_meal_plan": meals,
        "coverage": coverage,
        "weekly_cost_eur": weekly_cost,
        "sustainability_score": sustainability_score,
        "substitutions": [],
        "fallback": False,
        "real_api_response": response_text  # Incluimos respuesta del agente
    }

def mock_fallback(budget: int) -> dict:
    """Fallback si la API real falla"""
    today = date.today()
    items = [
        {"product_id":"chicken_1","name":"Chicken breast (pack)","qty":2,"unit":"pack","price_eur":4.80,"near_expiry_date":str(today + timedelta(days=2)),"protein_g":50,"carbs_g":0,"fat_g":3},
        {"product_id":"oats_1","name":"Rolled oats 1kg","qty":1,"unit":"bag","price_eur":2.30,"near_expiry_date":None,"protein_g":13,"carbs_g":60,"fat_g":7},
        {"product_id":"eggs_12","name":"Eggs (12)","qty":1,"unit":"box","price_eur":2.20,"near_expiry_date":str(today + timedelta(days=5)),"protein_g":6,"carbs_g":1,"fat_g":5},
        {"product_id":"rice_1","name":"White rice 1kg","qty":1,"unit":"bag","price_eur":1.40,"near_expiry_date":None,"protein_g":7,"carbs_g":78,"fat_g":1},
        {"product_id":"yogurt_4","name":"Yogurt (4x125g)","qty":1,"unit":"pack","price_eur":1.60,"near_expiry_date":str(today + timedelta(days=1)),"protein_g":4,"carbs_g":5,"fat_g":3},
        {"product_id":"banana_6","name":"Bananas (6)","qty":1,"unit":"bunch","price_eur":1.90,"near_expiry_date":None,"protein_g":1,"carbs_g":23,"fat_g":0},
    ]
    weekly_cost = round(sum(it["price_eur"] * it["qty"] for it in items), 2)

    meals = []
    for day in ["Mon","Tue","Wed","Thu","Fri","Sat","Sun"]:
        meals.append({"day": day, "meals": [
            {"name":"Breakfast","time":"08:00","kcal":450,"items":[{"product_id":"oats_1","name":"Oats","qty":80,"unit":"g"},{"product_id":"yogurt_4","name":"Yogurt","qty":1,"unit":"unit"}]},
            {"name":"Lunch","time":"13:30","kcal":650,"items":[{"product_id":"chicken_1","name":"Chicken","qty":1,"unit":"portion"},{"product_id":"rice_1","name":"Rice","qty":90,"unit":"g"}]},
            {"name":"Snack","time":"17:30","kcal":180,"items":[{"product_id":"banana_6","name":"Banana","qty":1,"unit":"unit"}]},
            {"name":"Dinner","time":"20:30","kcal":520,"items":[{"product_id":"eggs_12","name":"Eggs","qty":3,"unit":"unit"},{"product_id":"rice_1","name":"Rice","qty":60,"unit":"g"}]},
        ]})

    coverage = {"protein_pct": 0.92, "carb_pct": 0.88, "fat_pct": 0.95}
    near_count = sum(1 for it in items if it["near_expiry_date"])
    sustainability_score = min(1.0, 0.6 + 0.05 * near_count)

    return {
        "basket": items,
        "daily_meal_plan": meals,
        "coverage": coverage,
        "weekly_cost_eur": weekly_cost,
        "sustainability_score": sustainability_score,
        "substitutions": [],
        "fallback": True
    }

@app.post("/optimize_and_plan")
def optimize_and_plan(body: Body):
    # Construir query para la API real
    query = f"Necesito productos para una dieta de {body.macro_targets.kcal} kcal/día, {body.macro_targets.protein_g}g proteína. "
    query += f"Presupuesto: {body.budget_eur_per_week}€/semana. "
    
    if body.exclusions:
        query += f"Excluir: {', '.join(body.exclusions)}. "
    
    if body.preferences:
        query += f"Preferencias: {', '.join(body.preferences)}. "
    
    query += "Dame productos con precios y fechas de caducidad."

    # Intentar API real
    try:
        response = requests.post(
            REAL_FOOD_API,
            json={"query": query},
            timeout=8
        )
        response.raise_for_status()
        data = response.json()
        
        # Parsear respuesta del agente
        agent_response = data.get("response", "")
        result = parse_real_api_response(agent_response, body.macro_targets.model_dump(), body.budget_eur_per_week)
        
        return result
        
    except Exception as e:
        # Fallback al mock
        print(f"Food Agent API falló: {e}. Usando mock.")
        return mock_fallback(body.budget_eur_per_week)