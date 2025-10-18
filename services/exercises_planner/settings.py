# services/exercises_planner/settings.py
import os

# ───────────────────────────────────────────────
# Config por entorno (con valores por defecto)
# ───────────────────────────────────────────────
AWS_REGION            = os.getenv("AWS_REGION", "eu-west-1")

# Catálogo de ejercicios:
# - local:   services/exercises_planner/data/exercises.json
# - o S3:    exporta EXERCISES_BUCKET y (opcional) EXERCISES_KEY
EXERCISES_BUCKET      = os.getenv("EXERCISES_BUCKET")            # p.ej. "mi-bucket"
EXERCISES_KEY         = os.getenv("EXERCISES_KEY", "exercises.json")

# RAG “ligero”: no usamos embeddings externos en esta versión.
# Si luego activas un modelo de embeddings, define aquí el nombre y umbrales.
USE_EMBEDDINGS        = os.getenv("USE_EMBEDDINGS", "false").lower() == "true"
EMBEDDINGS_MODEL_ID   = os.getenv("EMBEDDINGS_MODEL_ID", "none")

# Logging
LOG_LEVEL             = os.getenv("LOG_LEVEL", "INFO")
