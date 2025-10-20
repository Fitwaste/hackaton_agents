# services/exercises_planner/settings.py
import os

AWS_REGION = os.getenv("AWS_REGION", "eu-west-1")
EXERCISES_BUCKET = os.getenv("EXERCISES_BUCKET", "hackathon-exercises-1760825496")
EXERCISES_KEY = os.getenv("EXERCISES_KEY", "exercises/exercises.json")
EMBEDDINGS_KEY = os.getenv("EMBEDDINGS_KEY", "exercises/embeddings.pkl")
APP_PORT = int(os.getenv("PORT", "8002"))

# Bedrock - USAR VERSIÓN 2 (disponible en tu cuenta)
BEDROCK_EMBEDDING_MODEL = os.getenv(
    "BEDROCK_EMBEDDING_MODEL",
    "amazon.titan-embed-text-v2:0"  # ⬅️ CAMBIO AQUÍ
)
BEDROCK_REGION = AWS_REGION