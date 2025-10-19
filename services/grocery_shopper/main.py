# services/grocery_shopper/main.py
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from typing import List, Dict, Any, Optional
import os, json, re, random, statistics
import pandas as pd
from datetime import datetime, timedelta
from services.grocery_shopper import settings


# ----------------- Data Loaders (local o S3) -----------------
def load_products() -> List[Dict[str, Any]]:
    """Carga el catálogo de productos de supermercado"""
    if settings.PRODUCTS_BUCKET:
        import boto3
        s3 = boto3.client("s3", region_name=settings.AWS_REGION)
        obj = s3.get_object(Bucket=settings.PRODUCTS_BUCKET, Key=settings.PRODUCTS_KEY)
        return json.loads(obj["Body"].read())
    
    here = os.path.dirname(__file__)
    file_path = os.path.join(here, "data", "exports", "productos_supermercado_es_1000.json")
    with open(file_path, "r", encoding="utf-8") as f:
        return json.load(f)

def load_nutrition_data() -> List[Dict[str, Any]]:
    """Carga los datos nutricionales en formato JSONL"""
    nutrition_items = []
    
    if settings.NUTRITION_BUCKET:
        import boto3
        s3 = boto3.client("s3", region_name=settings.AWS_REGION)
        obj = s3.get_object(Bucket=settings.NUTRITION_BUCKET, Key=settings.NUTRITION_KEY)
        content = obj["Body"].read().decode('utf-8')
        lines = content.strip().split('\n')
    else:
        here = os.path.dirname(__file__)
        file_path = os.path.join(here, "data", "exports", "supermercado_es_rag_1000.jsonl")
        with open(file_path, "r", encoding="utf-8") as f:
            lines = f.readlines()
    
    for line in lines:
        if line.strip():
            nutrition_items.append(json.loads(line.strip()))
    
    return nutrition_items


# ----------------- RAG simple para búsqueda de productos -----------------
TOKEN_RE = re.compile(r"[a-záéíóúüñ0-9']+")

def tokenize(txt: str) -> List[str]:
    """Tokeniza texto para búsqueda"""
    return [t for t in TOKEN_RE.findall((txt or "").lower()) if len(t) > 2]

def score_product(product: Dict[str, Any], q_tokens: List[str], preferences: List[str], exclusions: List[str]) -> float:
    """Puntúa un producto basado en la consulta y preferencias"""
    
    # Filtro duro por exclusiones
    product_text = " ".join([
        product.get("name", ""), 
        product.get("description", ""),
        product.get("category", "")
    ]).lower()
    
    for exclusion in exclusions:
        if exclusion.lower() in product_text:
            return -1e9
    
    # Texto buscable del producto
    searchable = " ".join([
        product.get("name", ""), 
        product.get("description", ""),
        product.get("category", ""),
        product.get("supermarket", "")
    ]).lower()
    
    tokens_product = set(tokenize(searchable))
    
    # Puntuación base por overlap de tokens
    overlap = len(tokens_product & set(q_tokens))
    
    # Bonus por preferencias
    pref_bonus = 0
    for pref in preferences:
        if pref.lower() in searchable:
            pref_bonus += 2
    
    # Bonus por precio (productos más baratos mejor puntuados)
    price = product.get("price", 999)
    price_bonus = max(0, (10 - price) * 0.1)  # Normalizar precio
    
    # Bonus por supermercado conocido
    supermarket_bonus = 1 if product.get("supermarket") in ["mercadona-es", "carrefour-es"] else 0
    
    return overlap + pref_bonus + price_bonus + supermarket_bonus

def search_products(query: str, preferences: List[str], exclusions: List[str], max_results: int = 20) -> List[Dict[str, Any]]:
    """Busca productos usando RAG simple"""
    random.seed(settings.RANDOM_SEED)
    products = load_products()
    q_tokens = tokenize(query or "")
    
    # Puntuar todos los productos
    scored = [(score_product(prod, q_tokens, preferences, exclusions), prod) for prod in products]
    scored = [x for x in scored if x[0] > -1e5]  # Filtrar productos excluidos
    scored.sort(key=lambda x: (x[0] + random.random() * 0.01), reverse=True)
    
    return [item[1] for item in scored[:max_results]]

def optimize_meal_plan(products: List[Dict[str, Any]], macro_targets: Dict[str, int], budget: float) -> Dict[str, Any]:
    """Optimiza la selección de productos para crear un plan de comidas"""
    
    # Seleccionar productos que se ajusten al presupuesto
    affordable_products = [p for p in products if p.get("price", 0) <= budget * 0.3]  # Max 30% del presupuesto por producto
    
    if not affordable_products:
        affordable_products = sorted(products, key=lambda x: x.get("price", 999))[:10]
    
    # Crear una cesta básica
    basket = []
    current_cost = 0
    
    # Categorías nutricionales básicas
    protein_products = [p for p in affordable_products if any(word in p.get("name", "").lower() 
                       for word in ["pollo", "pescado", "huevo", "lenteja", "quinoa", "atún"])]
    carb_products = [p for p in affordable_products if any(word in p.get("name", "").lower() 
                    for word in ["arroz", "pasta", "pan", "patata", "avena"])]
    veggie_products = [p for p in affordable_products if any(word in p.get("name", "").lower() 
                      for word in ["verdura", "ensalada", "tomate", "brócoli", "espinaca"])]
    
    # Añadir productos de cada categoría
    for category, products_cat in [("protein", protein_products[:3]), 
                                  ("carbs", carb_products[:2]), 
                                  ("veggies", veggie_products[:2])]:
        for prod in products_cat:
            if current_cost + prod.get("price", 0) <= budget:
                basket.append({
                    "product_id": f"{prod.get('supermarket', 'unknown')}_{len(basket)}",
                    "name": prod.get("name", "Producto"),
                    "qty": 1,
                    "unit": "ud",
                    "price_eur": prod.get("price", 0),
                    "supermarket": prod.get("supermarket", "unknown"),
                    "category": category
                })
                current_cost += prod.get("price", 0)
    
    # Si no hay suficientes productos, añadir más hasta alcanzar el presupuesto
    remaining_products = [p for p in affordable_products if p not in 
                         [item for sublist in [protein_products[:3], carb_products[:2], veggie_products[:2]] 
                          for item in sublist]]
    
    for prod in remaining_products:
        if current_cost + prod.get("price", 0) <= budget and len(basket) < 15:
            basket.append({
                "product_id": f"{prod.get('supermarket', 'unknown')}_{len(basket)}",
                "name": prod.get("name", "Producto"),
                "qty": 1,
                "unit": "ud", 
                "price_eur": prod.get("price", 0),
                "supermarket": prod.get("supermarket", "unknown"),
                "category": "other"
            })
            current_cost += prod.get("price", 0)
    
    # Crear plan de comidas semanal básico
    daily_meal_plan = []
    days = ["Lunes", "Martes", "Miércoles", "Jueves", "Viernes", "Sábado", "Domingo"]
    
    for day in days:
        meals = []
        
        # Desayuno
        meals.append({
            "name": "Desayuno",
            "time": "08:00",
            "kcal": 400,
            "items": [{"product_id": "generic_breakfast", "name": "Desayuno completo", "qty": 1, "unit": "porción"}]
        })
        
        # Comida
        meals.append({
            "name": "Comida", 
            "time": "14:00",
            "kcal": 600,
            "items": [{"product_id": "generic_lunch", "name": "Comida completa", "qty": 1, "unit": "porción"}]
        })
        
        # Cena
        meals.append({
            "name": "Cena",
            "time": "21:00", 
            "kcal": 500,
            "items": [{"product_id": "generic_dinner", "name": "Cena ligera", "qty": 1, "unit": "porción"}]
        })
        
        daily_meal_plan.append({"day": day, "meals": meals})
    
    # Cobertura nutricional estimada
    coverage = {
        "protein_pct": min(1.0, len([p for p in basket if p["category"] == "protein"]) * 0.3),
        "carb_pct": min(1.0, len([p for p in basket if p["category"] == "carbs"]) * 0.4),
        "fat_pct": 0.85  # Asumimos cobertura básica
    }
    
    return {
        "basket": basket,
        "daily_meal_plan": daily_meal_plan,
        "coverage": coverage,
        "weekly_cost_eur": round(current_cost, 2),
        "sustainability_score": 0.8,  # Score básico
        "substitutions": [],
        "fallback": len(basket) < 5
    }


# ----------------- Modelos Pydantic -----------------
class MacroTargets(BaseModel):
    kcal: int
    protein_g: int
    carbs_g: int
    fat_g: int

class FoodPreferences(BaseModel):
    preferences: List[str] = []  # ["vegetariano", "sin_lactosa", "mediterránea"]
    exclusions: List[str] = []   # ["cerdo", "marisco", "frutos_secos"]
    budget_eur_per_week: int = settings.DEFAULT_BUDGET_EUR_PER_WEEK
    city: str = settings.DEFAULT_CITY

class OptimizeRequest(BaseModel):
    macro_targets: MacroTargets
    preferences: FoodPreferences
    query: Optional[str] = ""  # Texto libre para búsqueda

class SearchRequest(BaseModel):
    query: str
    preferences: List[str] = []
    exclusions: List[str] = []
    max_results: int = 20


# ----------------- FastAPI App -----------------
app = FastAPI(title="Grocery Shopper (RAG + Optimization)")

@app.get("/healthz")
def healthz():
    return {"status": "ok", "service": "grocery_shopper"}

@app.post("/search_products")
def search_products_endpoint(req: SearchRequest):
    """Busca productos usando RAG simple"""
    try:
        products = search_products(req.query, req.preferences, req.exclusions, req.max_results)
        return {
            "products": products,
            "total_found": len(products),
            "query": req.query
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error searching products: {str(e)}")

@app.post("/optimize_and_plan")
def optimize_and_plan(req: OptimizeRequest):
    """Optimiza y crea plan de compras y comidas"""
    try:
        # Buscar productos relevantes
        search_query = req.query or " ".join(req.preferences.preferences)
        if not search_query:
            search_query = "alimentación saludable"
            
        products = search_products(
            search_query, 
            req.preferences.preferences, 
            req.preferences.exclusions,
            max_results=50
        )
        
        # Optimizar selección
        optimization_result = optimize_meal_plan(
            products,
            req.macro_targets.dict(),
            req.preferences.budget_eur_per_week
        )
        
        return optimization_result
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error optimizing meal plan: {str(e)}")

@app.get("/nutrition_data")
def get_nutrition_data():
    """Obtiene datos nutricionales disponibles"""
    try:
        nutrition_items = load_nutrition_data()
        return {
            "total_items": len(nutrition_items),
            "sample": nutrition_items[:5] if nutrition_items else [],
            "categories": list(set([item.get("metadata", {}).get("category", "unknown") for item in nutrition_items]))
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error loading nutrition data: {str(e)}")

@app.get("/products_catalog")
def get_products_catalog():
    """Obtiene información del catálogo de productos"""
    try:
        products = load_products()
        supermarkets = list(set([p.get("supermarket", "unknown") for p in products]))
        categories = list(set([p.get("category", "unknown") for p in products]))
        
        return {
            "total_products": len(products),
            "supermarkets": supermarkets,
            "categories": categories[:10],  # Primeras 10 categorías
            "sample_products": products[:5]
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error loading products catalog: {str(e)}")

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8001)