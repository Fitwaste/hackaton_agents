# services/grocery_shopper/mock_food.py
from fastapi import FastAPI
from pydantic import BaseModel
from typing import List, Dict, Any, Optional
from datetime import date, timedelta
import random

app = FastAPI(title="Food Agent (mock)")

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
    return {"status": "ok", "service": "food_agent_mock"}

@app.post("/optimize_and_plan")
def optimize_and_plan(body: Body):
    # cesta de ejemplo con near-expiry y cálculo básico
    today = date.today()
    items = [
        {"product_id": "chicken_1", "name": "Chicken breast (pack)", "qty": 2, "unit": "pack", "price_eur": 4.80, "near_expiry_date": str(today + timedelta(days=2)), "protein_g": 50, "carbs_g": 0, "fat_g": 3},
        {"product_id": "oats_1",    "name": "Rolled oats 1kg",       "qty": 1, "unit": "bag",  "price_eur": 2.30, "near_expiry_date": None,                                  "protein_g": 13, "carbs_g": 60, "fat_g": 7},
        {"product_id": "eggs_12",   "name": "Eggs (12)",             "qty": 1, "unit": "box",  "price_eur": 2.20, "near_expiry_date": str(today + timedelta(days=5)), "protein_g": 6,  "carbs_g": 1,  "fat_g": 5},
        {"product_id": "rice_1",    "name": "White rice 1kg",        "qty": 1, "unit": "bag",  "price_eur": 1.40, "near_expiry_date": None,                                  "protein_g": 7,  "carbs_g": 78, "fat_g": 1},
        {"product_id": "yogurt_4",  "name": "Yogurt (4x125g)",       "qty": 1, "unit": "pack", "price_eur": 1.60, "near_expiry_date": str(today + timedelta(days=1)), "protein_g": 4,  "carbs_g": 5,  "fat_g": 3},
        {"product_id": "banana_6",  "name": "Bananas (6)",           "qty": 1, "unit": "bunch","price_eur": 1.90, "near_expiry_date": None,                                  "protein_g": 1,  "carbs_g": 23, "fat_g": 0},
    ]
    weekly_cost = round(sum(it["price_eur"] * it["qty"] for it in items), 2)

    # plan diario naive (3-4 comidas) priorizando near-expiry primero
    meals = []
    for d_i, day in enumerate(["Mon","Tue","Wed","Thu","Fri","Sat","Sun"]):
        day_meals = []
        # ejemplo simple
        day_meals.append({"name":"Breakfast", "time":"08:00", "kcal": 450, "items":[{"product_id":"oats_1","name":"Oats","qty":80,"unit":"g"},{"product_id":"yogurt_4","name":"Yogurt","qty":1,"unit":"unit"}]})
        day_meals.append({"name":"Lunch",     "time":"13:30", "kcal": 650, "items":[{"product_id":"chicken_1","name":"Chicken","qty":1,"unit":"portion"},{"product_id":"rice_1","name":"Rice","qty":90,"unit":"g"}]})
        day_meals.append({"name":"Snack",     "time":"17:30", "kcal": 180, "items":[{"product_id":"banana_6","name":"Banana","qty":1,"unit":"unit"}]})
        day_meals.append({"name":"Dinner",    "time":"20:30", "kcal": 520, "items":[{"product_id":"eggs_12","name":"Eggs","qty":3,"unit":"unit"},{"product_id":"rice_1","name":"Rice","qty":60,"unit":"g"}]})
        meals.append({"day": day, "meals": day_meals})

    # cobertura “fake” pero estable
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
        "fallback": False
    }
