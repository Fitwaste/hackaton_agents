import os

# URLs internas vía Service Connect (Copilot) o absolutas si pruebas en local
FOOD_AGENT_URL   = os.getenv("FOOD_AGENT_URL",   "http://food:8001")
EXER_PLANNER_URL = os.getenv("EXER_PLANNER_URL", "http://exercises:8002")
SCHEDULER_URL    = os.getenv("SCHEDULER_URL",    "http://scheduler:8003")

# Timeouts / Retries
FOOD_TIMEOUT_SEC = int(os.getenv("FOOD_TIMEOUT_SEC", "10"))
EXER_TIMEOUT_SEC = int(os.getenv("EXER_TIMEOUT_SEC", "8"))
FOOD_RETRIES     = int(os.getenv("FOOD_RETRIES", "0"))
EXER_RETRIES     = int(os.getenv("EXER_RETRIES", "0"))

# App meta
APP_VERSION = os.getenv("APP_VERSION", "0.1.0")
ENVIRONMENT = os.getenv("ENVIRONMENT", "dev")
