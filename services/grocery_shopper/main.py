# services/grocery_shopper/main.py
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from typing import List, Dict, Any, Optional
import os, json, re, random, statistics, uuid
import pandas as pd
from datetime import datetime, timedelta
from services.grocery_shopper import settings
from services.grocery_shopper import mock_food

# Import Bedrock agent utilities
try:
    from services.grocery_shopper.agent.util import invoke_agent
    import boto3
    BEDROCK_AVAILABLE = True
except ImportError:
    BEDROCK_AVAILABLE = False


# ----------------- Bedrock Agent Configuration -----------------
# Final test agent with Knowledge Base + Lambda integration
AGENT_ID = 'BEXGDH6ITA'
AGENT_ALIAS_ID = 'DIG52JJQOQ'
AWS_REGION = 'eu-west-3'
AWS_PROFILE = 'myprofile'

def get_bedrock_session():
    """Get Bedrock session with proper profile"""
    try:
        return boto3.Session(profile_name=AWS_PROFILE)
    except Exception:
        # Fallback to default session
        return boto3.Session()

def invoke_bedrock_agent(query: str, session_id: Optional[str] = None) -> Dict[str, Any]:
    """Invoke the Bedrock agent with a query"""
    if not BEDROCK_AVAILABLE:
        raise HTTPException(status_code=503, detail="Bedrock agent not available")
    
    if not session_id:
        session_id = str(uuid.uuid4())
    
    try:
        session = get_bedrock_session()
        
        # Capture agent response
        agent_response = ""
        traces = []
        
        # Create a custom version of invoke_agent that returns the response
        bedrock_agent_runtime = session.client(service_name='bedrock-agent-runtime', region_name=AWS_REGION)
        
        response = bedrock_agent_runtime.invoke_agent(
            agentId=AGENT_ID,
            agentAliasId=AGENT_ALIAS_ID,
            sessionId=session_id,
            inputText=query,
            endSession=False,
            enableTrace=True
        )
        
        event_stream = response["completion"]
        
        for event in event_stream:
            if 'chunk' in event:
                chunk_text = event['chunk'].get('bytes', b'').decode('utf-8')
                agent_response += chunk_text
            elif 'trace' in event:
                traces.append(event['trace'])
        
        return {
            "response": agent_response.strip(),
            "session_id": session_id,
            "traces": traces,
            "status": "success"
        }
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error invoking Bedrock agent: {str(e)}")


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

class AgentQueryRequest(BaseModel):
    query: str
    session_id: Optional[str] = None
    use_agent: bool = True  # Flag to choose between agent and local processing

class AgentSessionRequest(BaseModel):
    session_id: str
    query: str


# ----------------- FastAPI App -----------------
app = FastAPI(title="Grocery Shopper (RAG + Optimization)")

@app.get("/healthz")
def healthz():
    return {"status": "ok", "service": "grocery_shopper", "bedrock_available": BEDROCK_AVAILABLE}

@app.post("/agent/query")
def agent_query(req: AgentQueryRequest):
    """Query the Bedrock agent with grocery shopping questions"""
    try:
        if req.use_agent and BEDROCK_AVAILABLE:
            result = invoke_bedrock_agent(req.query, req.session_id)
            return {
                "type": "agent_response",
                "response": result["response"],
                "session_id": result["session_id"],
                "query": req.query,
                "traces_count": len(result.get("traces", [])),
                "agent_id": AGENT_ID
            }
        else:
            # Fallback to local search
            products = search_products(req.query, [], [], max_results=5)
            return {
                "type": "local_fallback",
                "response": f"Found {len(products)} products locally. Top result: {products[0]['name'] if products else 'No products found'}",
                "session_id": req.session_id or str(uuid.uuid4()),
                "query": req.query,
                "products": products[:3]  # Return top 3 for reference
            }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error processing query: {str(e)}")

@app.post("/agent/session_query")
def agent_session_query(req: AgentSessionRequest):
    """Continue a conversation with the Bedrock agent using existing session"""
    try:
        if not BEDROCK_AVAILABLE:
            raise HTTPException(status_code=503, detail="Bedrock agent not available")
            
        result = invoke_bedrock_agent(req.query, req.session_id)
        return {
            "response": result["response"],
            "session_id": result["session_id"],
            "query": req.query,
            "continued_session": True
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error in session query: {str(e)}")

@app.get("/agent/info")
def agent_info():
    """Get information about the Bedrock agent configuration"""
    return {
        "bedrock_available": BEDROCK_AVAILABLE,
        "agent_id": AGENT_ID if BEDROCK_AVAILABLE else None,
        "agent_alias_id": AGENT_ALIAS_ID if BEDROCK_AVAILABLE else None,
        "region": AWS_REGION,
        "profile": AWS_PROFILE,
        "capabilities": [
            "Grocery product search",
            "Nutritional information",
            "Meal planning suggestions",
            "Shopping list optimization",
            "Dietary preference filtering"
        ] if BEDROCK_AVAILABLE else ["Local product search only"]
    }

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
    """Optimiza y crea plan de compras y comidas - can use agent or local processing"""
    try:
        # If configured to use mock, return mock directly
        use_mock = os.getenv("USE_MOCK_FOOD", "false").lower() == "true"
        if use_mock:
            # mock expects an object with attributes and nested macro_targets
            # Build a proper Pydantic Body object expected by mock
            mock_macro = mock_food.MacroTargets(**req.macro_targets.dict())
            mock_body = mock_food.Body(
                macro_targets=mock_macro,
                preferences=req.preferences.preferences,
                exclusions=req.preferences.exclusions,
                budget_eur_per_week=req.preferences.budget_eur_per_week,
                city=req.preferences.city,
            )
            return mock_food.optimize_and_plan(mock_body)

        # Try agent first if available
        if BEDROCK_AVAILABLE:
            agent_query = f"""
            Create a meal plan and shopping list with these requirements:
            - Target calories: {req.macro_targets.kcal} kcal
            - Protein: {req.macro_targets.protein_g}g
            - Carbs: {req.macro_targets.carbs_g}g  
            - Fat: {req.macro_targets.fat_g}g
            - Budget: {req.preferences.budget_eur_per_week}€ per week
            - Preferences: {', '.join(req.preferences.preferences)}
            - Exclusions: {', '.join(req.preferences.exclusions)}
            - Additional query: {req.query or 'healthy meal planning'}
            
            Please provide a detailed meal plan with specific products and shopping list.
            """
            
            try:
                agent_result = invoke_bedrock_agent(agent_query)
                return {
                    "type": "agent_optimized",
                    "agent_response": agent_result["response"],
                    "session_id": agent_result["session_id"],
                    "macro_targets": req.macro_targets.dict(),
                    "preferences": req.preferences.dict(),
                    "fallback": False
                }
            except Exception as agent_error:
                print(f"Agent failed, falling back to local: {agent_error}")
        
        # Fallback to local optimization
        search_query = req.query or " ".join(req.preferences.preferences)
        if not search_query:
            search_query = "alimentación saludable"
            
        products = search_products(
            search_query, 
            req.preferences.preferences, 
            req.preferences.exclusions,
            max_results=50
        )
        
        # Local optimization
        optimization_result = optimize_meal_plan(
            products,
            req.macro_targets.dict(),
            req.preferences.budget_eur_per_week
        )
        
        optimization_result["type"] = "local_optimized"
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