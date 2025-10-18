import os

RAG_URL   = os.getenv("RAG_URL", "http://127.0.0.1:8002")
GROCERY_URL = os.getenv("GROCERY_URL", "http://127.0.0.1:8001")
TIMEOUT_SEC = int(os.getenv("TIMEOUT_SEC", "6"))
