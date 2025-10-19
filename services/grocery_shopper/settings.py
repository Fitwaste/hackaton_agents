# services/grocery_shopper/settings.py
import os

# ───────────────────────────────────────────────
# Config por entorno (con valores por defecto)
# ───────────────────────────────────────────────
AWS_REGION = os.getenv("AWS_REGION", "eu-west-1")

# Catálogo de productos de supermercado:
# - local:   services/grocery_shopper/data/exports/productos_supermercado_es_1000.json
# - o S3:    exporta PRODUCTS_BUCKET y (opcional) PRODUCTS_KEY
PRODUCTS_BUCKET = os.getenv("PRODUCTS_BUCKET")  # p.ej. "mi-bucket"
PRODUCTS_KEY = os.getenv("PRODUCTS_KEY", "productos_supermercado_es_1000.json")

# OpenFoodFacts data for nutritional information:
# - local:   services/grocery_shopper/data/exports/supermercado_es_rag_1000.jsonl
# - o S3:    exporta NUTRITION_BUCKET y (opcional) NUTRITION_KEY
NUTRITION_BUCKET = os.getenv("NUTRITION_BUCKET")  # p.ej. "mi-bucket"
NUTRITION_KEY = os.getenv("NUTRITION_KEY", "supermercado_es_rag_1000.jsonl")

# Configuración RAG para búsqueda de productos
# Si activas un modelo de embeddings externo, define aquí el nombre y umbrales
USE_EMBEDDINGS = os.getenv("USE_EMBEDDINGS", "false").lower() == "true"
EMBEDDINGS_MODEL_ID = os.getenv("EMBEDDINGS_MODEL_ID", "none")

# Configuración de presupuesto por defecto
DEFAULT_BUDGET_EUR_PER_WEEK = int(os.getenv("DEFAULT_BUDGET_EUR_PER_WEEK", "45"))
DEFAULT_CITY = os.getenv("DEFAULT_CITY", "Barcelona")

# Parámetros de optimización nutricional
NUTRITION_WEIGHT = float(os.getenv("NUTRITION_WEIGHT", "0.4"))  # peso de la puntuación nutricional
PRICE_WEIGHT = float(os.getenv("PRICE_WEIGHT", "0.3"))  # peso del precio
EXPIRY_WEIGHT = float(os.getenv("EXPIRY_WEIGHT", "0.3"))  # peso de productos próximos a caducar

# Logging
LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO")

# Seed para resultados reproducibles en desarrollo
RANDOM_SEED = int(os.getenv("RANDOM_SEED", "42"))