import os

APP_VERSION   = os.getenv("APP_VERSION", "1.0.0")
ENVIRONMENT   = os.getenv("ENVIRONMENT", "prod")

FOOD_AGENT_URL   = os.getenv("FOOD_AGENT_URL",   "http://food.prod.fitness-food-app.local:8001")
EXER_PLANNER_URL = os.getenv("EXER_PLANNER_URL", "http://exercises.prod.fitness-food-app.local:8002")

SCHEDULER_URL    = os.getenv("SCHEDULER_URL",    "http://scheduler.prod.fitness-food-app.local:8003")  # 👈

FOOD_TIMEOUT_SEC = int(os.getenv("FOOD_TIMEOUT_SEC", "20"))
FOOD_RETRIES     = int(os.getenv("FOOD_RETRIES", "1"))
EXER_TIMEOUT_SEC = int(os.getenv("EXER_TIMEOUT_SEC", "20"))
EXER_RETRIES     = int(os.getenv("EXER_RETRIES", "1"))
