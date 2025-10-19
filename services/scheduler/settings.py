import os

# timeouts
TIMEOUT_SEC = int(os.getenv("TIMEOUT_SEC", "12"))

# Endpoints internos vía Service Discovery de Copilot
# (ajusta los puertos si tus servicios usan otros)
AGENTS_URL = os.getenv("AGENTS_URL", "http://exercises.prod.fitness-food-app.local:8002")
FOOD_URL   = os.getenv("FOOD_URL",   "http://food.prod.fitness-food-app.local:8001")

APP_VERSION = os.getenv("APP_VERSION", "0.1.0")
ENVIRONMENT = os.getenv("ENVIRONMENT", "prod")
