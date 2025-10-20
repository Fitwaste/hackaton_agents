# services/exercises_planner/scripts/generate_embeddings.py
"""
Script para pre-generar embeddings y subirlos a S3.

Uso desde la raíz del proyecto:
    python -m services.exercises_planner.scripts.generate_embeddings
"""

import sys
import os

# Agregar directorio raíz al path
root_dir = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
sys.path.insert(0, root_dir)

import boto3
import json
from services.exercises_planner.bedrock_rag import BedrockRAG
from services.exercises_planner import settings

def main():
    print("=" * 60)
    print("🚀 Generador de Embeddings para Exercises Planner")
    print("=" * 60)
    
    # Verificar configuración
    print(f"\n📋 Configuración:")
    print(f"   Bucket: {settings.EXERCISES_BUCKET}")
    print(f"   Exercises Key: {settings.EXERCISES_KEY}")
    print(f"   Embeddings Key: {settings.EMBEDDINGS_KEY}")
    print(f"   Region: {settings.AWS_REGION}")
    print(f"   Model: {settings.BEDROCK_EMBEDDING_MODEL}")
    
    # Confirmar
    response = input("\n¿Continuar? (y/n): ")
    if response.lower() != 'y':
        print("❌ Cancelado")
        return
    
    # Inicializar RAG (esto generará los embeddings)
    print("\n🔄 Inicializando RAG y generando embeddings...")
    rag = BedrockRAG()
    
    # Verificar resultados
    print(f"\n✅ Completado!")
    print(f"   Ejercicios cargados: {len(rag.exercises)}")
    print(f"   Embeddings generados: {len(rag.embeddings)}")
    
    # Verificar en S3
    s3 = boto3.client("s3", region_name=settings.AWS_REGION)
    try:
        response = s3.head_object(
            Bucket=settings.EXERCISES_BUCKET,
            Key=settings.EMBEDDINGS_KEY
        )
        size_mb = response['ContentLength'] / (1024 * 1024)
        print(f"   Archivo en S3: {size_mb:.2f} MB")
        print(f"\n✅ Los embeddings están listos en:")
        print(f"   s3://{settings.EXERCISES_BUCKET}/{settings.EMBEDDINGS_KEY}")
    except Exception as e:
        print(f"\n⚠️ Advertencia: No se pudo verificar el archivo en S3: {e}")
    
    # Test de búsqueda
    print("\n🧪 Probando búsqueda semántica...")
    test_queries = [
        "carrera larga de resistencia",
        "entrenamiento de fuerza",
        "bicicleta intervalos"
    ]
    
    for query in test_queries:
        results = rag.search(query, top_k=3)
        print(f"\n   Query: '{query}'")
        if results:
            for i, r in enumerate(results[:3], 1):
                print(f"      {i}. {r['exercise']['name']} (score: {r['score']:.3f})")
        else:
            print(f"      Sin resultados")
    
    print("\n" + "=" * 60)
    print("✅ Todo listo para deployment!")
    print("=" * 60)

if __name__ == "__main__":
    main()