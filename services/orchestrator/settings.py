# services/orchestrator/settings.py

import os

# URLs internas vía Service Connect (Copilot)
FOOD_AGENT_URL = os.getenv("FOOD_AGENT_URL", "http://food.prod.fitness-food-app.local:8001")
EXER_PLANNER_URL = os.getenv("EXER_PLANNER_URL", "http://exercises.prod.fitness-food-app.local:8002")
SCHEDULER_URL = os.getenv("SCHEDULER_URL", "http://scheduler.prod.fitness-food-app.local:8003")

# ⏱️ TIMEOUTS AJUSTADOS PARA AGENTES BEDROCK
# Food Agent: puede tardar 5-15s con Bedrock
FOOD_TIMEOUT_SEC = int(os.getenv("FOOD_TIMEOUT_SEC", "15"))

# Exercises Planner: RAG puede tardar 3-8s
EXER_TIMEOUT_SEC = int(os.getenv("EXER_TIMEOUT_SEC", "10"))

# Scheduler: Bedrock Agent puede tardar 10-25s
SCHEDULER_TIMEOUT_SEC = int(os.getenv("SCHEDULER_TIMEOUT_SEC", "25"))

# 🔄 RETRIES
# Food: 1 retry (es costoso con Bedrock)
FOOD_RETRIES = int(os.getenv("FOOD_RETRIES", "1"))

# Exercises: 1 retry
EXER_RETRIES = int(os.getenv("EXER_RETRIES", "1"))

# Scheduler: sin retry (muy costoso)
SCHEDULER_RETRIES = int(os.getenv("SCHEDULER_RETRIES", "0"))

# App meta
APP_VERSION = os.getenv("APP_VERSION", "0.2.0")
ENVIRONMENT = os.getenv("ENVIRONMENT", "prod")