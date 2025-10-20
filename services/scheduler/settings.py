import os

# cuando uses /schedule/week (modo autónomo)
AGENTS_URL  = os.getenv("AGENTS_URL",  "http://exercises:8002")
FOOD_URL    = os.getenv("FOOD_URL",    "http://food:8001")
TIMEOUT_SEC = int(os.getenv("TIMEOUT_SEC", "8"))
