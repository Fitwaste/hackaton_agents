import os

# -----------------------------
# Food Agent (tu compi)
# -----------------------------
FOOD_AGENT_URL   = os.getenv("FOOD_AGENT_URL", "http://127.0.0.1:8001")
FOOD_TIMEOUT_SEC = int(os.getenv("FOOD_TIMEOUT_SEC", "8"))
FOOD_RETRIES     = int(os.getenv("FOOD_RETRIES", "1"))

# -----------------------------
# Exercises Planner (RAG local)
# -----------------------------
EXER_PLANNER_URL = os.getenv("EXER_PLANNER_URL", "http://127.0.0.1:8002")
EXER_TIMEOUT_SEC = int(os.getenv("EXER_TIMEOUT_SEC", "6"))
EXER_RETRIES     = int(os.getenv("EXER_RETRIES", "1"))

# -----------------------------
# App
# -----------------------------
APP_VERSION = os.getenv("APP_VERSION", "0.3.0")
ENVIRONMENT = os.getenv("ENVIRONMENT", "local")  # local | dev | prod
