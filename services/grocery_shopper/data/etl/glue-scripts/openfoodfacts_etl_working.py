"""
OpenFoodFacts ETL Job - Working Version
Based on notebook approach using sample data generation
"""

import sys
from awsglue.transforms import *
from awsglue.utils import getResolvedOptions
from pyspark.context import SparkContext
from awsglue.context import GlueContext
from awsglue.job import Job
import boto3
import json
import datetime
from typing import List, Dict, Any, Optional

# Initialize Glue context
sc = SparkContext()
glueContext = GlueContext(sc)
spark = glueContext.spark_session
job = Job(glueContext)

# Get job parameters
args = getResolvedOptions(sys.argv, [
    'JOB_NAME',
    'DATA_BUCKET',
    'KB_BUCKET',
    'ENVIRONMENT',
    'N_SAMPLE'
])

# Configuration
JOB_NAME = args['JOB_NAME']
DATA_BUCKET = args['DATA_BUCKET']
KB_BUCKET = args['KB_BUCKET']
ENVIRONMENT = args['ENVIRONMENT']
N_SAMPLE = int(args.get('N_SAMPLE', '100'))

# Constants
S3_PREFIX = "openfoodfacts"

# Initialize AWS clients
s3_client = boto3.client('s3')

# Initialize Glue job
job.init(JOB_NAME, args)

def log_info(message: str):
    """Log info message"""
    timestamp = datetime.datetime.now().isoformat()
    print(f"[{timestamp}] INFO: {message}")

def create_sample_products() -> List[Dict[str, Any]]:
    """Create sample OpenFoodFacts products"""
    log_info(f"Creating {N_SAMPLE} sample OpenFoodFacts products")
    
    # Base product templates
    product_templates = [
        {
            "name": "Leche Entera", 
            "category": "Lácteos", 
            "energy": 61, 
            "protein": 3.2, 
            "fat": 3.5,
            "brands": "Central Lechera Asturiana",
            "ingredients": "Leche de vaca",
            "stores": "Mercadona, Carrefour"
        },
        {
            "name": "Yogur Natural", 
            "category": "Lácteos", 
            "energy": 59, 
            "protein": 10, 
            "fat": 0.4,
            "brands": "Danone",
            "ingredients": "Leche, fermentos lácticos",
            "stores": "Mercadona, Eroski"
        },
        {
            "name": "Pechuga de Pollo", 
            "category": "Carnes", 
            "energy": 165, 
            "protein": 31, 
            "fat": 3.6,
            "brands": "El Pozo",
            "ingredients": "Pechuga de pollo",
            "stores": "Carrefour, Día"
        },
        {
            "name": "Arroz Integral", 
            "category": "Cereales", 
            "energy": 111, 
            "protein": 2.6, 
            "fat": 0.9,
            "brands": "SOS",
            "ingredients": "Arroz integral",
            "stores": "Mercadona, Hipercor"
        },
        {
            "name": "Brócoli", 
            "category": "Verduras", 
            "energy": 34, 
            "protein": 2.8, 
            "fat": 0.4,
            "brands": "Verduras del Campo",
            "ingredients": "Brócoli",
            "stores": "Mercadona, Alcampo"
        }
    ]
    
    products = []
    for i in range(N_SAMPLE):
        template = product_templates[i % len(product_templates)]
        
        product = {
            'code': f'openfoodfacts_{i+1:06d}',
            'product_name': f"{template['name']} - {i+1}",
            'brands': template['brands'],
            'categories': template['category'],
            'ingredients_text': template['ingredients'],
            'nutrition_grades': 'A',
            'ecoscore_grade': 'B',
            'energy_100g': template['energy'] + (i % 20) - 10,
            'fat_100g': template['fat'] + (i % 10) * 0.1,
            'proteins_100g': template['protein'] + (i % 8) * 0.1,
            'salt_100g': 0.5 + (i % 5) * 0.1,
            'fiber_100g': 2.0 + (i % 8) * 0.1,
            'countries': 'España',
            'stores': template['stores'],
            'packaging': 'Envase reciclable'
        }
        products.append(product)
    
    log_info(f"Created {len(products)} sample products")
    return products

def generate_knowledge_base_documents(products: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Generate Knowledge Base documents from products"""
    log_info(f"Generating Knowledge Base documents for {len(products)} products")
    
    documents = []
    
    for product in products:
        try:
            # Create rich product description
            content = f"""**{product['product_name']}**

**Marca:** {product['brands']}
**Categoría:** {product['categories']}
**Código de producto:** {product['code']}

**Ingredientes:** {product['ingredients_text']}

**Información nutricional por 100g:**
- Energía: {product['energy_100g']:.1f} kcal
- Proteínas: {product['proteins_100g']:.1f}g
- Grasas: {product['fat_100g']:.1f}g
- Fibra: {product['fiber_100g']:.1f}g
- Sal: {product['salt_100g']:.1f}g

**Disponibilidad:**
- Países: {product['countries']}
- Tiendas: {product['stores']}
- Envase: {product['packaging']}

**Valoraciones:**
- Nutri-Score: {product['nutrition_grades']}
- Eco-Score: {product['ecoscore_grade']}"""

            document = {
                "content": content,
                "metadata": {
                    "source": "openfoodfacts",
                    "product_code": product['code'],
                    "product_name": product['product_name'],
                    "brands": product['brands'],
                    "categories": product['categories'],
                    "energy_kcal": product['energy_100g'],
                    "protein": product['proteins_100g'],
                    "fat": product['fat_100g']
                }
            }
            documents.append(document)
            
        except Exception as e:
            log_info(f"Error processing product {product.get('code', 'unknown')}: {str(e)}")
            continue
    
    log_info(f"Generated {len(documents)} Knowledge Base documents")
    return documents

def upload_to_s3(data: Any, key: str, bucket: str, format_type: str = 'json'):
    """Upload data to S3"""
    log_info(f"Uploading {key} to s3://{bucket}")
    
    try:
        if format_type == 'json':
            content = json.dumps(data, ensure_ascii=False, indent=2)
            content_type = 'application/json'
        elif format_type == 'jsonl':
            content = '\n'.join([json.dumps(item, ensure_ascii=False) for item in data])
            content_type = 'application/x-ndjson'
        else:
            raise ValueError(f"Unsupported format: {format_type}")
        
        s3_client.put_object(
            Bucket=bucket,
            Key=key,
            Body=content.encode('utf-8'),
            ContentType=content_type
        )
        
        log_info(f"Successfully uploaded {key}")
        return True
        
    except Exception as e:
        log_info(f"Error uploading {key}: {str(e)}")
        raise

def main():
    """Main ETL pipeline"""
    try:
        log_info("Starting OpenFoodFacts ETL Pipeline")
        log_info(f"Configuration: DATA_BUCKET={DATA_BUCKET}, KB_BUCKET={KB_BUCKET}")
        log_info(f"Sample size: {N_SAMPLE}")
        
        # Step 1: Create sample products
        products = create_sample_products()
        
        # Step 2: Generate Knowledge Base documents
        kb_documents = generate_knowledge_base_documents(products)
        
        # Step 3: Upload results
        timestamp = datetime.datetime.now().strftime('%Y%m%d_%H%M%S')
        
        # Upload products to data bucket
        products_key = f"{S3_PREFIX}/products_openfoodfacts_{N_SAMPLE}_{timestamp}.json"
        upload_to_s3(products, products_key, DATA_BUCKET, 'json')
        
        # Upload KB documents to KB bucket  
        kb_key = f"openfoodfacts/kb_openfoodfacts_{N_SAMPLE}_{timestamp}.jsonl"
        upload_to_s3(kb_documents, kb_key, KB_BUCKET, 'jsonl')
        
        # Step 4: Job completion
        log_info("OpenFoodFacts ETL completed successfully")
        
        job_metrics = {
            'products_processed': len(products),
            'kb_documents_generated': len(kb_documents),
            'data_file': f"s3://{DATA_BUCKET}/{products_key}",
            'kb_file': f"s3://{KB_BUCKET}/{kb_key}",
            'processing_time': datetime.datetime.now().isoformat(),
            'status': 'SUCCESS'
        }
        
        log_info(f"Job metrics: {json.dumps(job_metrics, indent=2)}")
        
    except Exception as e:
        log_info(f"OpenFoodFacts ETL failed: {str(e)}")
        import traceback
        log_info(f"Full traceback: {traceback.format_exc()}")
        raise
    
    finally:
        job.commit()

if __name__ == "__main__":
    main()