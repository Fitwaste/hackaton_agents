from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import List, Dict, Any, Optional, Union, Tuple
import time, uuid, logging, requests, re
from collections import deque
from datetime import datetime, timedelta

# ---------- Settings ----------
try:
    from services.orchestrator.settings import (
        FOOD_AGENT_URL, FOOD_TIMEOUT_SEC, FOOD_RETRIES,
        EXER_PLANNER_URL, EXER_TIMEOUT_SEC, EXER_RETRIES,
        APP_VERSION, ENVIRONMENT, SCHEDULER_URL, SCHEDULER_TIMEOUT_SEC,
    )
except Exception:
    from .settings import (
        FOOD_AGENT_URL, FOOD_TIMEOUT_SEC, FOOD_RETRIES,
        EXER_PLANNER_URL, EXER_TIMEOUT_SEC, EXER_RETRIES,
        APP_VERSION, ENVIRONMENT, SCHEDULER_URL, SCHEDULER_TIMEOUT_SEC,
    )

app = FastAPI(title="Orchestrator", root_path="/api")

logger = logging.getLogger("orchestrator")
if not logger.handlers:
    h = logging.StreamHandler()
    h.setFormatter(logging.Formatter('%(message)s'))
    logger.addHandler(h)
logger.setLevel(logging.INFO)

LAST_CALLS = deque(maxlen=100)

# ========================================
# 🎭 MOCKS COMPLETOS Y REALISTAS
# ========================================

def get_mock_exercise_pool(profile) -> List[Dict[str, Any]]:
    """Mock completo de ejercicios según objetivo y días"""
    goal = profile.goal
    days = len(profile.days_available)
    exp = profile.experience
    
    pool = []
    
    # Strength sessions (según objetivo)
    if goal in ["gain", "recomp"] or exp in ["intermediate", "advanced"]:
        pool.extend([
            {
                "name": "Full Body Strength A",
                "modality": "strength",
                "duration_min": 55,
                "intensity": "high",
                "target_zones": ["upper", "lower", "core"],
                "equipment": ["barbell", "dumbbells", "bench"],
                "blocks": [
                    {"name": "Back Squat", "sets": 4, "reps": 8, "RPE": 8},
                    {"name": "Bench Press", "sets": 4, "reps": 8, "RPE": 8},
                    {"name": "Barbell Rows", "sets": 3, "reps": 10, "RPE": 7},
                    {"name": "Romanian Deadlift", "sets": 3, "reps": 10, "RPE": 7},
                    {"name": "Plank Hold", "sets": 3, "time_sec": 45, "RPE": 7}
                ]
            },
            {
                "name": "Upper Body Power",
                "modality": "strength",
                "duration_min": 50,
                "intensity": "medium-high",
                "target_zones": ["upper", "core"],
                "equipment": ["dumbbells", "pullup_bar", "cables"],
                "blocks": [
                    {"name": "Pull-ups", "sets": 4, "reps": "8-10", "RPE": 8},
                    {"name": "Overhead Press", "sets": 4, "reps": 8, "RPE": 8},
                    {"name": "Dumbbell Rows", "sets": 3, "reps": 12, "RPE": 7},
                    {"name": "Face Pulls", "sets": 3, "reps": 15, "RPE": 6},
                    {"name": "Bicep Curls", "sets": 3, "reps": 12, "RPE": 7}
                ]
            },
            {
                "name": "Lower Body Hypertrophy",
                "modality": "strength",
                "duration_min": 50,
                "intensity": "medium-high",
                "target_zones": ["lower", "glutes"],
                "equipment": ["barbell", "dumbbells", "leg_press"],
                "blocks": [
                    {"name": "Front Squat", "sets": 4, "reps": 10, "RPE": 8},
                    {"name": "Bulgarian Split Squat", "sets": 3, "reps": 12, "RPE": 8},
                    {"name": "Leg Curl", "sets": 3, "reps": 12, "RPE": 7},
                    {"name": "Calf Raises", "sets": 4, "reps": 15, "RPE": 7}
                ]
            }
        ])
    else:
        # Beginner friendly
        pool.extend([
            {
                "name": "Beginner Full Body",
                "modality": "strength",
                "duration_min": 40,
                "intensity": "moderate",
                "target_zones": ["full_body"],
                "equipment": ["dumbbells", "mat"],
                "blocks": [
                    {"name": "Goblet Squat", "sets": 3, "reps": 12, "RPE": 6},
                    {"name": "Push-ups", "sets": 3, "reps": 10, "RPE": 6},
                    {"name": "Dumbbell Rows", "sets": 3, "reps": 12, "RPE": 6},
                    {"name": "Plank", "sets": 3, "time_sec": 30, "RPE": 6}
                ]
            }
        ])
    
    # Cardio (según objetivo)
    if goal == "fat_loss" or days >= 4:
        pool.extend([
            {
                "name": "Morning Trail Run",
                "modality": "cardio",
                "duration_min": 45,
                "intensity": "moderate",
                "target_zones": ["legs", "cardiovascular"],
                "equipment": [],
                "conditioning": {
                    "type": "steady_state_run",
                    "duration_min": 45,
                    "target_hr": [135, 155],
                    "notes": "Zone 2 aerobic base building"
                }
            },
            {
                "name": "HIIT Intervals",
                "modality": "cardio",
                "duration_min": 30,
                "intensity": "very_high",
                "target_zones": ["full_body", "cardiovascular"],
                "equipment": [],
                "conditioning": {
                    "type": "intervals",
                    "duration_min": 30,
                    "target_hr": [160, 180],
                    "notes": "8x (2min hard / 1min easy)"
                }
            }
        ])
    
    # Recovery/Active rest
    if days >= 5:
        pool.append({
            "name": "Yoga & Mobility",
            "modality": "flexibility",
            "duration_min": 35,
            "intensity": "low",
            "target_zones": ["full_body"],
            "equipment": ["mat"],
            "blocks": [
                {"name": "Sun Salutations", "sets": 3, "reps": 5, "RPE": 3},
                {"name": "Hip Flexor Stretch", "sets": 2, "time_sec": 60, "RPE": 3},
                {"name": "Thoracic Rotation", "sets": 2, "reps": 10, "RPE": 3},
                {"name": "Hamstring Stretch", "sets": 2, "time_sec": 60, "RPE": 3}
            ]
        })
    
    # Paddle (weekend activity mencionado en preset)
    if "Sun" in profile.days_available or "Sat" in profile.days_available:
        pool.append({
            "name": "Paddle Session",
            "modality": "sport",
            "duration_min": 60,
            "intensity": "moderate",
            "target_zones": ["upper", "core", "cardiovascular"],
            "equipment": [],
            "conditioning": {
                "type": "sport_specific",
                "duration_min": 60,
                "target_hr": [120, 145],
                "notes": "Weekend paddle - fun & social"
            }
        })
    
    # Limitar al número de días disponibles
    return pool[:days]


def get_mock_food_basket(profile) -> Dict[str, Any]:
    """Mock completo de food basket con near-expiry y savings REALES"""
    budget = profile.diet.budget_eur_per_week
    
    # Fechas
    today = datetime.now().date()
    
    # Productos CON near-expiry (para mostrar savings)
    basket_items = [
        {
            "product_id": "CHKN-BR-001",
            "name": "Chicken Breast (1kg pack)",
            "qty": 2,
            "unit": "pack",
            "price_eur": 6.99,
            "original_price_eur": 9.99,
            "near_expiry_date": (today + timedelta(days=2)).strftime("%Y-%m-%d"),
            "discount_pct": 30
        },
        {
            "product_id": "RICE-BR-002",
            "name": "Brown Rice (500g)",
            "qty": 3,
            "unit": "pack",
            "price_eur": 1.49,
            "original_price_eur": 1.75,
            "near_expiry_date": (today + timedelta(days=5)).strftime("%Y-%m-%d"),
            "discount_pct": 15
        },
        {
            "product_id": "BANA-003",
            "name": "Organic Bananas",
            "qty": 2,
            "unit": "bunch",
            "price_eur": 1.99,
            "original_price_eur": 2.49,
            "near_expiry_date": (today + timedelta(days=3)).strftime("%Y-%m-%d"),
            "discount_pct": 20
        },
        {
            "product_id": "EGGS-004",
            "name": "Free Range Eggs (12 pack)",
            "qty": 2,
            "unit": "pack",
            "price_eur": 2.79,
            "original_price_eur": 2.79,
            "near_expiry_date": (today + timedelta(days=8)).strftime("%Y-%m-%d"),
            "discount_pct": 0
        },
        {
            "product_id": "BROC-005",
            "name": "Fresh Broccoli (500g)",
            "qty": 3,
            "unit": "pack",
            "price_eur": 1.49,
            "original_price_eur": 1.99,
            "near_expiry_date": (today + timedelta(days=2)).strftime("%Y-%m-%d"),
            "discount_pct": 25
        },
        {
            "product_id": "SWPT-006",
            "name": "Sweet Potato (1kg)",
            "qty": 2,
            "unit": "kg",
            "price_eur": 2.29,
            "original_price_eur": 2.55,
            "near_expiry_date": (today + timedelta(days=6)).strftime("%Y-%m-%d"),
            "discount_pct": 10
        },
        {
            "product_id": "SPIN-007",
            "name": "Baby Spinach (200g)",
            "qty": 3,
            "unit": "pack",
            "price_eur": 1.79,
            "original_price_eur": 2.29,
            "near_expiry_date": (today + timedelta(days=3)).strftime("%Y-%m-%d"),
            "discount_pct": 22
        },
        {
            "product_id": "YOGU-008",
            "name": "Greek Yogurt (500g)",
            "qty": 4,
            "unit": "pot",
            "price_eur": 1.99,
            "original_price_eur": 2.49,
            "near_expiry_date": (today + timedelta(days=4)).strftime("%Y-%m-%d"),
            "discount_pct": 20
        },
        {
            "product_id": "OLIV-009",
            "name": "Extra Virgin Olive Oil (500ml)",
            "qty": 1,
            "unit": "bottle",
            "price_eur": 5.99,
            "original_price_eur": 5.99,
            "near_expiry_date": None,
            "discount_pct": 0
        },
        {
            "product_id": "OATS-010",
            "name": "Rolled Oats (1kg)",
            "qty": 2,
            "unit": "pack",
            "price_eur": 2.49,
            "original_price_eur": 2.49,
            "near_expiry_date": (today + timedelta(days=60)).strftime("%Y-%m-%d"),
            "discount_pct": 0
        },
        {
            "product_id": "ALMO-011",
            "name": "Almonds (200g)",
            "qty": 1,
            "unit": "pack",
            "price_eur": 3.49,
            "original_price_eur": 3.99,
            "near_expiry_date": (today + timedelta(days=30)).strftime("%Y-%m-%d"),
            "discount_pct": 13
        },
        {
            "product_id": "TOMA-012",
            "name": "Cherry Tomatoes (250g)",
            "qty": 2,
            "unit": "pack",
            "price_eur": 1.89,
            "original_price_eur": 2.39,
            "near_expiry_date": (today + timedelta(days=3)).strftime("%Y-%m-%d"),
            "discount_pct": 21
        }
    ]
    
    # Calcular costos
    actual_cost = sum(item["price_eur"] * item["qty"] for item in basket_items)
    original_cost = sum(item["original_price_eur"] * item["qty"] for item in basket_items)
    
    # Ajustar para no exceder budget
    if actual_cost > budget:
        factor = budget / actual_cost
        for item in basket_items:
            item["qty"] = max(1, round(item["qty"] * factor))
        actual_cost = sum(item["price_eur"] * item["qty"] for item in basket_items)
        original_cost = sum(item["original_price_eur"] * item["qty"] for item in basket_items)
    
    # Meal plan diario COMPLETO
    days_order = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
    available_days = [d for d in days_order if d in profile.days_available]
    
    daily_meal_plan = []
    for day in available_days:
        daily_meal_plan.append({
            "day": day,
            "meals": [
                {
                    "name": "Breakfast",
                    "time": "08:00",
                    "kcal": 485,
                    "items": [
                        {"product_id": "OATS-010", "name": "Oats", "qty": 80, "unit": "g"},
                        {"product_id": "BANA-003", "name": "Banana", "qty": 1, "unit": "piece"},
                        {"product_id": "ALMO-011", "name": "Almonds", "qty": 20, "unit": "g"},
                        {"product_id": "YOGU-008", "name": "Greek Yogurt", "qty": 150, "unit": "g"}
                    ]
                },
                {
                    "name": "Lunch",
                    "time": "13:30",
                    "kcal": 680,
                    "items": [
                        {"product_id": "CHKN-BR-001", "name": "Chicken Breast", "qty": 180, "unit": "g"},
                        {"product_id": "RICE-BR-002", "name": "Brown Rice", "qty": 120, "unit": "g"},
                        {"product_id": "BROC-005", "name": "Broccoli", "qty": 150, "unit": "g"},
                        {"product_id": "OLIV-009", "name": "Olive Oil", "qty": 10, "unit": "ml"}
                    ]
                },
                {
                    "name": "Snack",
                    "time": "17:00",
                    "kcal": 280,
                    "items": [
                        {"product_id": "YOGU-008", "name": "Greek Yogurt", "qty": 200, "unit": "g"},
                        {"product_id": "BANA-003", "name": "Banana", "qty": 1, "unit": "piece"}
                    ]
                },
                {
                    "name": "Dinner",
                    "time": "20:30",
                    "kcal": 620,
                    "items": [
                        {"product_id": "CHKN-BR-001", "name": "Chicken Breast", "qty": 150, "unit": "g"},
                        {"product_id": "SWPT-006", "name": "Sweet Potato", "qty": 250, "unit": "g"},
                        {"product_id": "SPIN-007", "name": "Baby Spinach", "qty": 100, "unit": "g"},
                        {"product_id": "TOMA-012", "name": "Cherry Tomatoes", "qty": 80, "unit": "g"},
                        {"product_id": "OLIV-009", "name": "Olive Oil", "qty": 10, "unit": "ml"}
                    ]
                }
            ]
        })
    
    # Contar near-expiry items (≤3 días)
    near_expiry_count = sum(
        1 for item in basket_items 
        if item.get("near_expiry_date") and 
        (datetime.strptime(item["near_expiry_date"], "%Y-%m-%d").date() - today).days <= 3
    )
    
    return {
        "basket": basket_items,
        "daily_meal_plan": daily_meal_plan,
        "coverage": {
            "protein_pct": 0.93,
            "carb_pct": 0.89,
            "fat_pct": 0.86
        },
        "weekly_cost_eur": round(actual_cost, 2),
        "baseline_cost_eur": round(original_cost, 2),
        "sustainability_score": 0.82,
        "substitutions": [
            f"✅ Chicken breast (near expiry in 2 days) → 30% OFF",
            f"✅ Broccoli (expires in 2 days) → 25% OFF",
            f"✅ Organic Bananas (3 days) → 20% OFF",
            f"✅ Greek Yogurt (4 days) → 20% OFF"
        ],
        "fallback": True,
        "notes": [
            "🎭 Mock data - Food Agent not available",
            f"💰 Saved {round(original_cost - actual_cost, 2)}€ with near-expiry optimization",
            f"🔥 {near_expiry_count} items expiring in ≤3 days"
        ],
        "near_expiry_count": near_expiry_count,
        "actual_savings_eur": round(original_cost - actual_cost, 2)
    }


def get_mock_calendar(profile, exercise_pool, food_data, macros) -> List[Dict[str, Any]]:
    """Mock completo de calendario semanal con meals + training distribuidos inteligentemente"""
    days_order = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
    available_days = [d for d in days_order if d in profile.days_available]
    
    calendar = []
    
    # Meals del food data
    meals_by_day = {}
    for meal_day in food_data.get("daily_meal_plan", []):
        meals_by_day[meal_day["day"]] = meal_day["meals"]
    
    # Distribuir ejercicios inteligentemente
    for i, day in enumerate(available_days):
        day_entry = {
            "day": day,
            "meals": meals_by_day.get(day, []),
            "train": None
        }
        
        # Añadir training session si hay en el pool
        if i < len(exercise_pool):
            exercise = exercise_pool[i]
            
            # Determinar hora según preferencias
            prefs = profile.exercise_prefs
            free_text = ""
            if isinstance(prefs, dict):
                free_text = prefs.get("free_text", "").lower()
            elif isinstance(prefs, str):
                free_text = prefs.lower()
            
            # Asignar hora inteligente
            modality = exercise.get("modality", "mixed")
            
            if "morning" in free_text or "mañana" in free_text:
                if modality == "cardio":
                    train_time = "07:00"  # Cardio temprano
                elif modality == "strength":
                    train_time = "08:30"  # Fuerza después de desayuno
                else:
                    train_time = "08:00"
            elif "evening" in free_text or "tarde" in free_text or "noche" in free_text:
                if modality == "strength":
                    train_time = "18:00"  # Fuerza tarde
                elif modality == "cardio":
                    train_time = "19:30"  # Cardio después del trabajo
                else:
                    train_time = "19:00"
            else:
                # Default inteligente según modalidad
                if modality == "cardio" and day in ["Mon", "Wed", "Fri"]:
                    train_time = "07:30"  # Cardio weekday mornings
                elif modality == "strength":
                    train_time = "18:00"  # Strength evenings
                elif day in ["Sat", "Sun"]:
                    train_time = "10:00"  # Weekend mornings
                else:
                    train_time = "18:30"
            
            day_entry["train"] = {
                "name": exercise.get("name", "Training"),
                "modality": modality,
                "time": train_time,
                "duration_min": exercise.get("duration_min", 45),
                "intensity": exercise.get("intensity", "moderate"),
                "blocks": exercise.get("blocks", []),
                "conditioning": exercise.get("conditioning"),
                "notes": f"Scheduled based on your preferences"
            }
        
        calendar.append(day_entry)
    
    return calendar


# ========================================
# 🔧 SERVICE CALL TRACKER (MEJORADO)
# ========================================

class ServiceCallTracker:
    def __init__(self):
        self.call_count = 0
        self.success_count = 0
        self.failure_count = 0
        self.total_latency_ms = 0
    
    def call(
        self,
        method: str,
        url: str,
        timeout: int = 15,  # ⬆️ Aumentado por defecto
        retries: int = 1,   # ⬆️ Al menos 1 retry
        backoff_factor: float = 1.0,
        **kwargs
    ) -> Tuple[Optional[Dict], Dict[str, Any]]:
        
        request_id = kwargs.get("headers", {}).get("X-Request-Id") or str(uuid.uuid4())
        
        if "headers" not in kwargs:
            kwargs["headers"] = {}
        
        kwargs["headers"]["X-Request-Id"] = request_id
        kwargs["headers"]["Accept"] = "application/json"
        
        service_name = self._extract_service_name(url)
        
        self.call_count += 1
        last_error = None
        
        for attempt in range(retries + 1):
            attempt_num = attempt + 1
            t0 = time.time()
            
            logger.info({
                "event": "service_call_start",
                "service": service_name,
                "method": method,
                "url": url,
                "attempt": attempt_num,
                "max_attempts": retries + 1,
                "timeout_sec": timeout,
                "request_id": request_id
            })
            
            try:
                response = requests.request(
                    method=method,
                    url=url,
                    timeout=timeout,
                    **kwargs
                )
                
                latency_ms = int((time.time() - t0) * 1000)
                
                metadata = {
                    "event": "service_call_complete",
                    "service": service_name,
                    "method": method,
                    "url": url,
                    "status_code": response.status_code,
                    "latency_ms": latency_ms,
                    "attempt": attempt_num,
                    "request_id": request_id,
                    "success": 200 <= response.status_code < 300
                }
                
                if 200 <= response.status_code < 300:
                    self.success_count += 1
                    self.total_latency_ms += latency_ms
                    
                    logger.info({**metadata, "response_size_bytes": len(response.content)})
                    LAST_CALLS.append(metadata)
                    
                    try:
                        data = response.json()
                        return data, metadata
                    except Exception:
                        return {"raw": response.text}, metadata
                
                else:
                    last_error = f"HTTP {response.status_code}"
                    metadata["error"] = last_error
                    metadata["response_body"] = response.text[:500]
                    
                    logger.warning(metadata)
                    LAST_CALLS.append(metadata)
                    
                    if 400 <= response.status_code < 500 and response.status_code != 429:
                        self.failure_count += 1
                        raise requests.HTTPError(f"Client error {response.status_code}", response=response)
                    
                    if attempt < retries:
                        wait_time = backoff_factor * (2 ** attempt)
                        logger.info({"event": "retry_scheduled", "wait_sec": wait_time})
                        time.sleep(wait_time)
                        continue
                    else:
                        self.failure_count += 1
                        raise requests.HTTPError(f"Max retries reached: {last_error}", response=response)
            
            except requests.Timeout:
                latency_ms = int((time.time() - t0) * 1000)
                last_error = f"Timeout after {timeout}s"
                
                metadata = {
                    "event": "service_call_timeout",
                    "service": service_name,
                    "latency_ms": latency_ms,
                    "timeout_sec": timeout,
                    "attempt": attempt_num,
                    "error": last_error
                }
                
                logger.error(metadata)
                LAST_CALLS.append(metadata)
                
                if attempt < retries:
                    wait_time = backoff_factor * (2 ** attempt)
                    time.sleep(wait_time)
                    continue
                else:
                    self.failure_count += 1
                    raise
            
            except requests.ConnectionError as e:
                latency_ms = int((time.time() - t0) * 1000)
                last_error = f"Connection failed: {str(e)}"
                
                metadata = {
                    "event": "service_call_connection_error",
                    "service": service_name,
                    "latency_ms": latency_ms,
                    "attempt": attempt_num,
                    "error": last_error
                }
                
                logger.error(metadata)
                LAST_CALLS.append(metadata)
                
                if attempt < retries:
                    wait_time = backoff_factor * (2 ** attempt)
                    time.sleep(wait_time)
                    continue
                else:
                    self.failure_count += 1
                    raise
            
            except Exception as e:
                latency_ms = int((time.time() - t0) * 1000)
                last_error = f"Unexpected: {type(e).__name__}: {str(e)}"
                
                metadata = {
                    "event": "service_call_error",
                    "service": service_name,
                    "latency_ms": latency_ms,
                    "error": last_error,
                    "error_type": type(e).__name__
                }
                
                logger.error(metadata)
                LAST_CALLS.append(metadata)
                self.failure_count += 1
                raise
        
        self.failure_count += 1
        raise Exception(f"Service call failed after {retries + 1} attempts: {last_error}")
    
    def _extract_service_name(self, url: str) -> str:
        if "exercises" in url or ":8002" in url:
            return "exercises"
        elif "food" in url or ":8001" in url:
            return "food"
        elif "scheduler" in url or ":8003" in url:
            return "scheduler"
        return "unknown"
    
    def get_stats(self) -> Dict[str, Any]:
        avg_latency = (
            self.total_latency_ms / self.success_count 
            if self.success_count > 0 
            else 0
        )
        
        success_rate = (
            self.success_count / self.call_count * 100
            if self.call_count > 0
            else 0
        )
        
        return {
            "total_calls": self.call_count,
            "successful": self.success_count,
            "failed": self.failure_count,
            "success_rate_pct": round(success_rate, 2),
            "avg_latency_ms": int(avg_latency)
        }


service_tracker = ServiceCallTracker()

# ========================================
# CORS
# ========================================

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ========================================
# MODELS
# ========================================

class Wearable(BaseModel):
    max_hr: Optional[int] = None
    zones: Optional[Dict[str, List[int]]] = None

class Diet(BaseModel):
    preferences: List[str] = []
    exclusions: List[str] = []
    budget_eur_per_week: int = 45

class Profile(BaseModel):
    user_id: str = "demo-user"
    age: int
    sex: str
    height_cm: float
    weight_kg: float
    goal: str
    experience: str
    days_available: List[str]
    equipment: List[str] = []
    injuries: List[str] = []
    diet: Diet
    wearable_data: Optional[Wearable] = None
    location: Optional[str] = "Barcelona"
    exercise_prefs: Optional[Union[str, Dict[str, Any]]] = None

# ========================================
# HELPERS DETERMINISTAS
# ========================================

def mifflin_kcal(p: Profile) -> int:
    s = 5 if p.sex.lower() == "male" else -161
    bmr = 10*p.weight_kg + 6.25*p.height_cm - 5*p.age + s
    pal = 1.4 if len(p.days_available) <= 3 else 1.55
    tdee = bmr * pal
    if p.goal == "fat_loss": return round(tdee * 0.87)
    if p.goal == "gain":     return round(tdee * 1.10)
    if p.goal == "recomp":   return round(tdee * 0.97)
    return round(tdee)

def macro_targets(kcal: int, weight: float) -> Dict[str, int]:
    prot = max(1.8 * weight, 130)
    fat  = max(0.8 * weight, 50)
    carbs = max((kcal - (prot*4 + fat*9)) / 4, 100)
    return {
        "kcal": int(kcal),
        "protein_g": int(round(prot)),
        "carbs_g": int(round(carbs)),
        "fat_g": int(round(fat))
    }

def fitness_tool_backup(profile: Profile) -> Dict[str, Any]:
    kcal = mifflin_kcal(profile)
    macros = macro_targets(kcal, profile.weight_kg)
    return {
        "nutrition": {
            "target_kcal": macros["kcal"],
            "macro_split": {
                "protein_g": macros["protein_g"],
                "carbs_g": macros["carbs_g"],
                "fat_g": macros["fat_g"]
            }
        }
    }

def _moe_from_text(txt: str) -> str:
    t = (txt or "").lower()
    if re.search(r"\b(morning|mañana)\b", t): return "morning"
    if re.search(r"\b(evening|tarde|noche)\b", t): return "evening"
    return "none"

# ========================================
# LLAMADAS A SERVICIOS (CON FALLBACK A MOCK)
# ========================================

def call_exercises_recommend(profile: Profile) -> List[Dict[str, Any]]:
    """Llama a Exercises service, fallback a mock si falla"""
    if not EXER_PLANNER_URL:
        logger.warning("⚠️ EXER_PLANNER_URL not configured, using mock")
        return get_mock_exercise_pool(profile)
    
    prefs = profile.exercise_prefs
    if isinstance(prefs, dict):
        free_text = prefs.get("free_text", "")
        likes = prefs.get("likes", [])
        moe = prefs.get("morning_or_evening", "none")
    elif isinstance(prefs, str):
        free_text = prefs
        likes = profile.diet.preferences
        moe = _moe_from_text(prefs)
    else:
        free_text = f"exercises for {profile.goal} level {profile.experience}"
        likes = []
        moe = "none"
    
    url = f"{EXER_PLANNER_URL}/exercises/recommend"
    params = {
        "free_text": free_text,
        "days_count": len(profile.days_available),
        "likes": ",".join(likes),
        "injuries": ",".join(profile.injuries),
        "morning_or_evening": moe
    }
    
    logger.info({"event": "exercises_request_start", "query": free_text[:100]})
    
    try:
        data, metadata = service_tracker.call(
            method="GET",
            url=url,
            params=params,
            timeout=30,  # ⬆️ Aumentado a 30s
            retries=1
        )
        
        exercise_pool = data.get("exercise_pool", [])
        
        if not exercise_pool:
            logger.warning("⚠️ Exercise service returned empty pool, using mock")
            return get_mock_exercise_pool(profile)
        
        logger.info({
            "event": "exercises_response_received",
            "latency_ms": metadata["latency_ms"],
            "exercises_found": len(exercise_pool)
        })
        
        return exercise_pool
        
    except Exception as e:
        logger.error({"event": "exercises_service_failure", "error": str(e)})
        logger.info("🎭 Using mock exercise pool")
        return get_mock_exercise_pool(profile)


def call_food_agent(body: Dict[str, Any], profile: Profile) -> Dict[str, Any]:
    """Llama a Food Agent, fallback a mock si falla"""
    
    if not FOOD_AGENT_URL:
        logger.warning("⚠️ FOOD_AGENT_URL not configured, using mock")
        return get_mock_food_basket(profile)
    
    optimize_url = f"{FOOD_AGENT_URL}/optimize_and_plan"
    
    logger.info({"event": "food_agent_request_start"})
    
    try:
        data, metadata = service_tracker.call(
            method="POST",
            url=optimize_url,
            json=body,
            timeout=30,  # ⬆️ Aumentado a 30s
            retries=1
        )
        
        logger.info({
            "event": "food_response_received",
            "latency_ms": metadata["latency_ms"],
            "weekly_cost": data.get("weekly_cost_eur")
        })
        
        return data
        
    except Exception as e:
        logger.error({"event": "food_service_failure", "error": str(e)})
        logger.info("🎭 Using mock food basket")
        return get_mock_food_basket(profile)


def call_scheduler_compose(
    profile: Profile,
    preferences: dict,
    macros: dict,
    exercise_pool: list,
    food: dict
) -> dict:
    """Llama a Scheduler, fallback a mock si falla"""
    
    if not SCHEDULER_URL:
        logger.warning("⚠️ SCHEDULER_URL not configured, using mock calendar")
        return {
            "calendar": get_mock_calendar(profile, exercise_pool, food, macros),
            "summary": {"mode": "mock"},
            "warnings": ["Scheduler not configured - using mock calendar"]
        }
    
    url = f"{SCHEDULER_URL}/compose/week"
    
    body = {
        "profile": {
            "user_id": profile.user_id,
            "age": profile.age,
            "sex": profile.sex,
            "height_cm": profile.height_cm,
            "weight_kg": profile.weight_kg,
            "goal": profile.goal,
            "days_available": profile.days_available,
            "injuries": profile.injuries,
            "diet": {
                "preferences": profile.diet.preferences,
                "exclusions": profile.diet.exclusions,
                "budget_eur_per_week": profile.diet.budget_eur_per_week
            },
            "location": profile.location
        },
        "preferences": preferences,
        "macros_base": macros,
        "sessions": exercise_pool,
        "food": {
            "basket": food.get("basket", []),
            "daily_meal_plan": food.get("daily_meal_plan", []),
            "coverage": food.get("coverage", {}),
            "weekly_cost_eur": food.get("weekly_cost_eur", 0.0),
            "sustainability_score": food.get("sustainability_score", 0.0),
            "fallback": food.get("fallback", False)
        }
    }
    
    logger.info({"event": "scheduler_request_start", "exercises_in_pool": len(exercise_pool)})
    
    try:
        data, metadata = service_tracker.call(
            method="POST",
            url=url,
            json=body,
            timeout=45,  # ⬆️ Aumentado a 45s para Bedrock Agent
            retries=0    # No retry (es costoso)
        )
        
        calendar = data.get("calendar", [])
        
        logger.info({
            "event": "scheduler_response_received",
            "latency_ms": metadata["latency_ms"],
            "calendar_days": len(calendar)
        })
        
        return data
        
    except Exception as e:
        logger.error({"event": "scheduler_service_failure", "error": str(e)})
        logger.info("🎭 Using mock calendar")
        
        return {
            "calendar": get_mock_calendar(profile, exercise_pool, food, macros),
            "summary": {"mode": "mock_fallback"},
            "warnings": [f"Scheduler failed: {str(e)[:100]}"]
        }


# ========================================
# ENDPOINTS
# ========================================

@app.get("/healthz")
def healthz():
    return {"status": "ok", "service": "orchestrator", "env": ENVIRONMENT}

@app.get("/version")
def version():
    return {"version": APP_VERSION}

@app.get("/debug/connectivity")
def debug_connectivity():
    """Diagnóstico de conectividad"""
    results = {}
    
    # Test Food Agent
    if FOOD_AGENT_URL:
        try:
            t0 = time.time()
            resp = requests.get(f"{FOOD_AGENT_URL}/healthz", timeout=3)
            latency_ms = int((time.time() - t0) * 1000)
            
            results["food_agent"] = {
                "status": "healthy" if resp.ok else "unhealthy",
                "url": FOOD_AGENT_URL,
                "latency_ms": latency_ms,
                "status_code": resp.status_code
            }
        except Exception as e:
            results["food_agent"] = {
                "status": "unreachable",
                "url": FOOD_AGENT_URL,
                "error": str(e)
            }
    else:
        results["food_agent"] = {"status": "not_configured"}
    
    # Test Exercises
    if EXER_PLANNER_URL:
        try:
            t0 = time.time()
            resp = requests.get(f"{EXER_PLANNER_URL}/healthz", timeout=3)
            latency_ms = int((time.time() - t0) * 1000)
            
            results["exercises_planner"] = {
                "status": "healthy" if resp.ok else "unhealthy",
                "url": EXER_PLANNER_URL,
                "latency_ms": latency_ms,
                "status_code": resp.status_code
            }
        except Exception as e:
            results["exercises_planner"] = {
                "status": "unreachable",
                "url": EXER_PLANNER_URL,
                "error": str(e)
            }
    else:
        results["exercises_planner"] = {"status": "not_configured"}
    
    # Test Scheduler
    if SCHEDULER_URL:
        try:
            t0 = time.time()
            resp = requests.get(f"{SCHEDULER_URL}/healthz", timeout=3)
            latency_ms = int((time.time() - t0) * 1000)
            
            results["scheduler"] = {
                "status": "healthy" if resp.ok else "unhealthy",
                "url": SCHEDULER_URL,
                "latency_ms": latency_ms,
                "status_code": resp.status_code
            }
        except Exception as e:
            results["scheduler"] = {
                "status": "unreachable",
                "url": SCHEDULER_URL,
                "error": str(e)
            }
    else:
        results["scheduler"] = {"status": "not_configured"}
    
    all_healthy = all(
        svc.get("status") == "healthy" 
        for svc in results.values() 
        if svc.get("status") not in ["not_configured"]
    )
    
    return {
        "overall_status": "healthy" if all_healthy else "degraded",
        "timestamp": time.time(),
        "services": results,
        "tracker_stats": service_tracker.get_stats(),
        "mock_mode": not all_healthy
    }

@app.get("/debug/last-calls")
def debug_last_calls(limit: int = 20):
    return {
        "last_calls": list(LAST_CALLS)[-limit:],
        "total_tracked": len(LAST_CALLS),
        "tracker_stats": service_tracker.get_stats()
    }

@app.get("/debug/service-stats")
def debug_service_stats():
    return service_tracker.get_stats()


# ========================================
# 🎯 ENDPOINT PRINCIPAL CON MOCKS AUTOMÁTICOS
# ========================================

@app.post("/orchestrator/plan")
def orchestrate(profile: Profile):
    """
    🎯 Endpoint principal - SIEMPRE devuelve resultado completo (mock si es necesario)
    
    ⏱️ Tiempos:
    - Macros (local): <10ms
    - Exercises: 3-30s (o mock instantáneo)
    - Food: 5-30s (o mock instantáneo)
    - Scheduler: 10-45s (o mock instantáneo)
    """
    
    request_id = str(uuid.uuid4())
    overall_start = time.time()
    
    logger.info("=" * 80)
    logger.info({
        "event": "orchestration_start",
        "request_id": request_id,
        "user_id": profile.user_id,
        "goal": profile.goal,
        "days_available": profile.days_available,
        "budget": profile.diet.budget_eur_per_week
    })
    logger.info("=" * 80)
    
    warnings = []
    timings = {}
    mock_mode = False
    
    # ===== (1) MACROS (siempre local) =====
    t0 = time.time()
    logger.info("🔢 Step 1/4: Calculating macros...")
    
    fp = fitness_tool_backup(profile)
    macros = {
        "kcal": fp["nutrition"]["target_kcal"],
        "protein_g": fp["nutrition"]["macro_split"]["protein_g"],
        "carbs_g": fp["nutrition"]["macro_split"]["carbs_g"],
        "fat_g": fp["nutrition"]["macro_split"]["fat_g"],
    }
    
    timings["macros_ms"] = int((time.time() - t0) * 1000)
    logger.info({"event": "step_complete", "step": "macros", "duration_ms": timings["macros_ms"]})
    
    # ===== (2) EXERCISES =====
    t0 = time.time()
    logger.info("💪 Step 2/4: Fetching exercises...")
    
    exercise_pool = []
    rag_used = False
    
    if profile.exercise_prefs is not None:
        exercise_pool = call_exercises_recommend(profile)
        rag_used = bool(exercise_pool)
        
        if not exercise_pool:
            exercise_pool = get_mock_exercise_pool(profile)
            mock_mode = True
    else:
        logger.info("ℹ️ No exercise_prefs provided, using mock")
        exercise_pool = get_mock_exercise_pool(profile)
        mock_mode = True
    
    timings["exercises_ms"] = int((time.time() - t0) * 1000)
    logger.info({
        "event": "step_complete",
        "step": "exercises",
        "duration_ms": timings["exercises_ms"],
        "pool_size": len(exercise_pool),
        "mock": not rag_used
    })
    
    # ===== (3) FOOD =====
    t0 = time.time()
    logger.info("🍽️ Step 3/4: Calling Food Agent...")
    
    fa = call_food_agent({
        "macro_targets": macros,
        "preferences": {
            "preferences": profile.diet.preferences,
            "exclusions": profile.diet.exclusions,
            "budget_eur_per_week": profile.diet.budget_eur_per_week
        },
        "exclusions": profile.diet.exclusions,
        "budget_eur_per_week": profile.diet.budget_eur_per_week,
        "city": profile.location or "Barcelona"
    }, profile)
    
    if fa.get("fallback"):
        mock_mode = True
    
    timings["food_ms"] = int((time.time() - t0) * 1000)
    logger.info({
        "event": "step_complete",
        "step": "food",
        "duration_ms": timings["food_ms"],
        "basket_items": len(fa.get("basket", [])),
        "mock": fa.get("fallback", False)
    })
    
    # ===== (4) SCHEDULER =====
    t0 = time.time()
    logger.info("📅 Step 4/4: Composing calendar...")
    
    free_text = ""
    if isinstance(profile.exercise_prefs, dict):
        free_text = profile.exercise_prefs.get("free_text", "") or ""
    elif isinstance(profile.exercise_prefs, str):
        free_text = profile.exercise_prefs
    
    prefs_dict = {
        "free_text": free_text,
        "morning_or_evening": _moe_from_text(free_text),
    }
    
    composed = call_scheduler_compose(profile, prefs_dict, macros, exercise_pool, fa)
    calendar = composed.get("calendar", [])
    scheduler_summary = composed.get("summary", {})
    warnings.extend(composed.get("warnings", []))
    
    if scheduler_summary.get("mode") in ["mock", "mock_fallback"]:
        mock_mode = True
    
    timings["scheduler_ms"] = int((time.time() - t0) * 1000)
    logger.info({
        "event": "step_complete",
        "step": "scheduler",
        "duration_ms": timings["scheduler_ms"],
        "calendar_days": len(calendar),
        "mock": scheduler_summary.get("mode") in ["mock", "mock_fallback"]
    })
    
    # ===== (5) RESULTADO FINAL =====
    weekly_cost = fa.get("weekly_cost_eur", 0.0)
    baseline_cost = fa.get("baseline_cost_eur", 0.0)
    
    if baseline_cost == 0:
        baseline_cost = round(weekly_cost * 1.15, 2)
    
    savings = round(baseline_cost - weekly_cost, 2)
    
    # Contar near-expiry
    near_expiry_items = sum(
        1 for item in fa.get("basket", [])
        if item.get("near_expiry_date") and 
        (datetime.strptime(item["near_expiry_date"], "%Y-%m-%d").date() - datetime.now().date()).days <= 3
    )
    
    waste_kg = round(0.15 * near_expiry_items, 2)
    
    # Rationale
    if mock_mode:
        rationale = "🎭 Demo mode with realistic mock data - services temporarily unavailable"
    elif rag_used:
        rationale = f"✨ {len(exercise_pool)} AI-selected exercises + optimized meal planning"
    else:
        rationale = "📊 Personalized plan based on your profile"
    
    # Total time
    total_time_ms = int((time.time() - overall_start) * 1000)
    timings["total_ms"] = total_time_ms
    
    # Warning si budget muy bajo
    if profile.diet.budget_eur_per_week < 25:
        warnings.append("⚠️ Low budget - consider increasing for better macro coverage")
    
    logger.info("=" * 80)
    logger.info({
        "event": "orchestration_complete",
        "request_id": request_id,
        "total_duration_ms": total_time_ms,
        "mock_mode": mock_mode,
        "calendar_days": len(calendar),
        "warnings_count": len(warnings)
    })
    logger.info("=" * 80)
    
    # ===== RESPUESTA COMPLETA =====
    return {
        "plan": {
            "duration_weeks": 1,
            "exercises_in_pool": len(exercise_pool),
            "rag_powered": rag_used,
            "sessions": []  # Para compatibilidad con frontend antiguo
        },
        "macros": macros,
        "basket": fa,
        "calendar": calendar,
        "impact": {
            "weekly_savings_eur": savings,
            "waste_avoided_kg": waste_kg,
            "baseline_cost_eur": baseline_cost,
            "optimized_cost_eur": weekly_cost,
            "near_expiry_items": near_expiry_items
        },
        "warnings": list(dict.fromkeys(warnings)),
        "rationale": rationale,
        "metadata": {
            "request_id": request_id,
            "processing_time_ms": total_time_ms,
            "processing_time_sec": round(total_time_ms / 1000, 2),
            "timings_breakdown": timings,
            "service_stats": service_tracker.get_stats(),
            "mock_mode": mock_mode,
            "version": APP_VERSION
        }
    }