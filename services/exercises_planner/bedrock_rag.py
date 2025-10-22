# services/exercises_planner/bedrock_rag.py
import boto3
import json
import numpy as np
from typing import List, Dict, Any, Optional
import pickle
from services.exercises_planner import settings
import os
import random

class BedrockRAG:
    """
    RAG Engine usando Bedrock Embeddings + Búsqueda vectorial in-memory
    """
    
    def __init__(self):
        self.bedrock = boto3.client(
            "bedrock-runtime", 
            region_name=settings.BEDROCK_REGION
        )
        self.s3 = boto3.client("s3", region_name=settings.AWS_REGION)
        
        self.exercises: List[Dict[str, Any]] = []
        self.embeddings: List[List[float]] = []
        
        print("🔄 Initializing BedrockRAG...")
        self._load_exercises()
        self._load_or_generate_embeddings()
        print(f"✅ RAG ready: {len(self.exercises)} exercises, {len(self.embeddings)} embeddings")
    
    def _load_exercises(self):
        """Carga ejercicios desde S3"""
        try:
            response = self.s3.get_object(
                Bucket=settings.EXERCISES_BUCKET,
                Key=settings.EXERCISES_KEY
            )
            self.exercises = json.loads(response["Body"].read())
            print(f"✅ Loaded {len(self.exercises)} exercises from S3")
        except Exception as e:
            print(f"❌ Error loading exercises: {e}")
            # Fallback a archivo local si existe
            try:
                import os
                here = os.path.dirname(__file__)
                local_path = os.path.join(here, "data", "exercises.json")
                with open(local_path, "r", encoding="utf-8") as f:
                    self.exercises = json.load(f)
                print(f"✅ Loaded {len(self.exercises)} exercises from local file")
            except:
                print("❌ No exercises found (local or S3)")
                self.exercises = []
    
    def _load_or_generate_embeddings(self):
        """Carga embeddings desde S3 o los genera"""
        
        # Intentar cargar embeddings pre-generados
        try:
            response = self.s3.get_object(
                Bucket=settings.EXERCISES_BUCKET,
                Key=settings.EMBEDDINGS_KEY
            )
            self.embeddings = pickle.loads(response["Body"].read())
            
            # Validar que coincidan
            if len(self.embeddings) == len(self.exercises):
                print(f"✅ Loaded {len(self.embeddings)} pre-computed embeddings from S3")
                return
            else:
                print("⚠️ Embeddings count mismatch, regenerating...")
        except Exception as e:
            print(f"⚠️ No pre-computed embeddings found: {e}")
        
        # Generar embeddings
        self._generate_all_embeddings()
    
    def _get_embedding(self, text: str) -> List[float]:
        """Genera embedding usando Bedrock Titan"""
        try:
            body = json.dumps({"inputText": text})
            response = self.bedrock.invoke_model(
                modelId=settings.BEDROCK_EMBEDDING_MODEL,
                body=body,
                contentType="application/json",
                accept="application/json"
            )
            result = json.loads(response["body"].read())
            return result["embedding"]
        except Exception as e:
            print(f"❌ Error generating embedding: {e}")
            return []
    
    def _exercise_to_text(self, exercise: Dict[str, Any]) -> str:
        """Convierte ejercicio a texto enriquecido para embedding"""
        return f"""
{exercise.get('name', 'Sin nombre')}
Modalidad: {exercise.get('modality', '')}
Intensidad: {exercise.get('intensity', '')}
Grupos musculares: {' '.join(exercise.get('muscle_groups', []))}
Tags: {' '.join(exercise.get('tags', []))}
Ubicación: {'Interior' if exercise.get('indoor', False) else 'Exterior'}
Duración: {exercise.get('duration_min', [40, 50])[0]}-{exercise.get('duration_min', [40, 50])[1]} minutos
        """.strip()
    
    def _generate_all_embeddings(self):
        """Genera embeddings para todos los ejercicios"""
        print(f"🔄 Generating embeddings for {len(self.exercises)} exercises...")
        
        self.embeddings = []
        for i, exercise in enumerate(self.exercises):
            text = self._exercise_to_text(exercise)
            # If mock mode is enabled, generate a deterministic pseudo-embedding
            if os.getenv("USE_MOCK_EXERCISES", "false").lower() == "true":
                random.seed(hash(text) & 0xffffffff)
                embedding = [random.random() for _ in range(128)]
            else:
                embedding = self._get_embedding(text)
            
            if embedding:
                self.embeddings.append(embedding)
                if (i + 1) % 10 == 0:
                    print(f"   Generated {i + 1}/{len(self.exercises)} embeddings...")
            else:
                print(f"⚠️ Failed to generate embedding for: {exercise.get('id', i)}")
                self.embeddings.append([0.0] * 1536)  # Placeholder
        
        # Guardar embeddings en S3 para próxima vez
        try:
            self.s3.put_object(
                Bucket=settings.EXERCISES_BUCKET,
                Key=settings.EMBEDDINGS_KEY,
                Body=pickle.dumps(self.embeddings),
                ContentType="application/octet-stream"
            )
            print(f"✅ Embeddings saved to S3: s3://{settings.EXERCISES_BUCKET}/{settings.EMBEDDINGS_KEY}")
        except Exception as e:
            print(f"⚠️ Could not save embeddings to S3: {e}")
    
    def _cosine_similarity(self, vec1: List[float], vec2: List[float]) -> float:
        """Calcula similitud coseno entre dos vectores"""
        v1 = np.array(vec1)
        v2 = np.array(vec2)
        
        norm1 = np.linalg.norm(v1)
        norm2 = np.linalg.norm(v2)
        
        if norm1 == 0 or norm2 == 0:
            return 0.0
        
        return float(np.dot(v1, v2) / (norm1 * norm2))
    
    def search(
        self,
        query: str,
        top_k: int = 10,
        likes: Optional[List[str]] = None,
        injuries: Optional[List[str]] = None,
        time_pref: Optional[str] = None
    ) -> List[Dict[str, Any]]:
        """
        Búsqueda semántica de ejercicios
        
        Returns:
            List of dicts with 'exercise' and 'score' keys
        """
        
        if not self.exercises or not self.embeddings:
            print("⚠️ No exercises or embeddings available")
            return []
        
        # Enriquecer query con contexto
        enriched_query = query
        if likes:
            enriched_query += f" preferencias: {' '.join(likes)}"
        if time_pref and time_pref != "none":
            enriched_query += f" horario: {time_pref}"
        
        # Generar embedding de la query
        query_embedding = self._get_embedding(enriched_query)
        if not query_embedding:
            print("❌ Failed to generate query embedding")
            return []
        
        # Calcular similitudes
        similarities = []
        for i, emb in enumerate(self.embeddings):
            if not emb or len(emb) == 0:
                continue
            
            similarity = self._cosine_similarity(query_embedding, emb)
            similarities.append((similarity, i))
        
        # Ordenar por similitud (mayor a menor)
        similarities.sort(reverse=True, key=lambda x: x[0])
        
        # Filtrar por contraindicaciones
        injury_keywords = []
        if injuries:
            injury_keywords = [inj.lower().replace("_", " ") for inj in injuries]
        
        results = []
        for score, idx in similarities:
            if len(results) >= top_k:
                break
            
            exercise = self.exercises[idx]
            
            # Verificar contraindicaciones
            if injury_keywords:
                contraindications = [
                    c.lower().replace("_", " ") 
                    for c in exercise.get("contraindications", [])
                ]
                
                has_conflict = any(
                    inj in contra or contra in inj
                    for inj in injury_keywords
                    for contra in contraindications
                )
                
                if has_conflict:
                    continue  # Saltar este ejercicio
            
            results.append({
                "exercise": exercise,
                "score": float(score)
            })
        
        return results
    
    def get_exercise_by_id(self, exercise_id: str) -> Optional[Dict[str, Any]]:
        """Obtiene un ejercicio por su ID"""
        for ex in self.exercises:
            if ex.get("id") == exercise_id:
                return ex
        return None


# Singleton global
_rag_instance: Optional[BedrockRAG] = None

def get_rag() -> BedrockRAG:
    """Factory para obtener instancia singleton del RAG"""
    global _rag_instance
    if _rag_instance is None:
        _rag_instance = BedrockRAG()
    return _rag_instance