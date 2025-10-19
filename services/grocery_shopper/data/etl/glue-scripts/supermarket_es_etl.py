"""
AWS Glue ETL Job: Spanish Supermarket Data Pipeline
Converts SupermarketData_ES.ipynb notebook logic to production Glue job
"""

import sys
import boto3
import json
import datetime
import pandas as pd
from typing import Any, Dict, List, Optional
from awsglue.utils import getResolvedOptions
from awsglue.context import GlueContext
from awsglue.job import Job
from pyspark.context import SparkContext
import requests
from io import StringIO

# Initialize Glue context
sc = SparkContext()
glueContext = GlueContext(sc)
spark = glueContext.spark_session
job = Job(glueContext)

# Get job parameters
args = getResolvedOptions(sys.argv, [
    'JOB_NAME',
    'environment',
    'data-bucket',
    'kb-bucket',
    's3-prefix',
    'sample-size'
])

job.init(args['JOB_NAME'], args)

# Configuration
ENVIRONMENT = args['environment']
DATA_BUCKET = args['data_bucket']
KB_BUCKET = args['kb_bucket']
S3_PREFIX = args['s3_prefix']
N_SAMPLE = int(args['sample_size'])
AWS_REGION = 'eu-west-3'

# Data source configuration
GITHUB_CSV_URL = "https://raw.githubusercontent.com/Data-Market/productos-de-supermercados/main/productos-de-supermercado-sample.csv"

# AWS clients
s3_client = boto3.client('s3', region_name=AWS_REGION)

def log_info(message: str):
    """Log info message with timestamp"""
    timestamp = datetime.datetime.now().isoformat()
    print(f"[{timestamp}] INFO: {message}")

def fetch_supermarket_data() -> pd.DataFrame:
    """Fetch Spanish supermarket data from GitHub CSV"""
    log_info(f"Fetching Spanish supermarket data from {GITHUB_CSV_URL}")
    
    try:
        # Download CSV data
        response = requests.get(GITHUB_CSV_URL, timeout=60)
        response.raise_for_status()
        
        # Parse CSV
        csv_data = StringIO(response.text)
        df = pd.read_csv(csv_data)
        
        # Sample if needed
        if len(df) > N_SAMPLE:
            df = df.sample(n=N_SAMPLE, random_state=42)
        
        log_info(f"Fetched {len(df)} records from Spanish supermarket database")
        return df
    
    except Exception as e:
        log_info(f"Error fetching supermarket data: {str(e)}")
        raise

def clean_and_process_data(df: pd.DataFrame) -> pd.DataFrame:
    """Clean and process Spanish supermarket data"""
    log_info("Starting data cleaning and processing")
    
    # Remove rows with missing essential data (using actual column names)
    df = df.dropna(subset=['name'])
    
    # Clean price data
    if 'price' in df.columns:
        df['price'] = pd.to_numeric(df['price'], errors='coerce')
    
    # Clean and standardize text fields (using actual column names)
    text_columns = ['name', 'category', 'description', 'supermarket']
    for col in text_columns:
        if col in df.columns:
            df[col] = df[col].astype(str).str.strip()
            df[col] = df[col].replace('nan', '')
    
    log_info(f"After cleaning: {len(df)} records remaining")
    return df

def process_supermarket_products(df: pd.DataFrame) -> List[Dict]:
    """Process supermarket data into structured format"""
    log_info("Processing supermarket products")
    
    products = []
    
    for _, row in df.iterrows():
        try:
            # Extract and clean product information using actual column names
            product = {
                'id': f"supermarket_{len(products) + 1}",
                'name': row.get('name', '').strip(),
                'brand': 'Marca genérica',  # Not in the CSV, use default
                'category': row.get('category', '').strip(),
                'description': row.get('description', '').strip(),
                'price': row.get('price') if pd.notna(row.get('price')) else None,
                'currency': 'EUR',
                'supermarket': row.get('supermarket', '').strip(),
                'availability': 'Disponible',  # Not in CSV, use default
                'unit': row.get('reference_unit', '').strip(),
                'reference_price': row.get('reference_price') if pd.notna(row.get('reference_price')) else None,
                'insert_date': row.get('insert_date', '').strip(),
                'processed_date': datetime.datetime.now().isoformat(),
                'source': 'spanish_supermarket'
            }
            
            # Only add products with valid names
            if product['name'] and product['name'] != '':
                products.append(product)
                
        except Exception as e:
            log_info(f"Error processing product row: {str(e)}")
            continue
    
    log_info(f"Processing completed. {len(products)} products processed")
    return products

def generate_knowledge_base_format(products: List[Dict]) -> List[Dict]:
    """Generate Knowledge Base compatible format"""
    log_info("Generating Knowledge Base format")
    
    kb_documents = []
    
    for product in products:
        # Create comprehensive text for knowledge base
        text_parts = []
        
        if product['name']:
            text_parts.append(f"Producto: {product['name']}")
        
        if product['brand']:
            text_parts.append(f"Marca: {product['brand']}")
            
        if product['category']:
            text_parts.append(f"Categoría: {product['category']}")
            
        if product['description']:
            text_parts.append(f"Descripción: {product['description']}")
        
        if product['price']:
            text_parts.append(f"Precio: {product['price']} {product['currency']}")
            
        if product['unit']:
            text_parts.append(f"Unidad: {product['unit']}")
        
        if product['supermarket']:
            text_parts.append(f"Disponible en: {product['supermarket']}")
            
        if product['availability']:
            text_parts.append(f"Disponibilidad: {product['availability']}")
        
        # Create knowledge base document
        kb_doc = {
            'id': f"supermarket_{product['id']}",
            'text': '. '.join(text_parts),
            'metadata': {
                'source': 'spanish_supermarket',
                'product_id': product['id'],
                'product_name': product['name'],
                'brand': product['brand'],
                'category': product['category'],
                'price': product['price'],
                'currency': product['currency'],
                'supermarket': product['supermarket'],
                'processed_date': product['processed_date']
            },
            'source': f"Supermercado Español - {product['name']}"
        }
        
        kb_documents.append(kb_doc)
    
    log_info(f"Generated {len(kb_documents)} Knowledge Base documents")
    return kb_documents

def generate_product_catalog(products: List[Dict]) -> List[Dict]:
    """Generate product catalog format for Lambda function"""
    log_info("Generating product catalog format")
    
    catalog = []
    
    for product in products:
        catalog_item = {
            'id': product['id'],
            'name': product['name'],
            'brand': product['brand'],
            'category': product['category'],
            'price': product['price'],
            'currency': product['currency'],
            'supermarket': product['supermarket'],
            'availability': product['availability'],
            'searchable_text': f"{product['name']} {product['brand']} {product['category']} {product['description']}".lower(),
            'last_updated': product['processed_date']
        }
        catalog.append(catalog_item)
    
    log_info(f"Generated catalog with {len(catalog)} products")
    return catalog

def upload_to_s3(data: Any, key: str, bucket: str, format_type: str = 'json'):
    """Upload data to S3 in specified format"""
    log_info(f"Uploading {key} to S3 bucket {bucket}")
    
    try:
        if format_type == 'json':
            content = json.dumps(data, ensure_ascii=False, indent=2)
            content_type = 'application/json'
        elif format_type == 'jsonl':
            content = '\n'.join([json.dumps(item, ensure_ascii=False) for item in data])
            content_type = 'application/x-ndjson'
        elif format_type == 'md':
            content = str(data)  # Assume data is already markdown string
            content_type = 'text/markdown'
        else:
            raise ValueError(f"Unsupported format type: {format_type}")
        
        s3_client.put_object(
            Bucket=bucket,
            Key=key,
            Body=content.encode('utf-8'),
            ContentType=content_type
        )
        
        log_info(f"Successfully uploaded {key} to s3://{bucket}/{key}")
        
    except Exception as e:
        log_info(f"Error uploading {key} to S3: {str(e)}")
        raise

def generate_markdown_summary(products: List[Dict]) -> str:
    """Generate markdown summary of the data"""
    timestamp = datetime.datetime.now().isoformat()
    
    # Calculate statistics
    categories = {}
    brands = {}
    supermarkets = {}
    price_stats = {'with_price': 0, 'total': len(products), 'prices': []}
    
    for product in products:
        # Category stats
        cat = product.get('category', 'Unknown')
        categories[cat] = categories.get(cat, 0) + 1
        
        # Brand stats
        brand = product.get('brand', 'Unknown')
        brands[brand] = brands.get(brand, 0) + 1
        
        # Supermarket stats
        super_name = product.get('supermarket', 'Unknown')
        supermarkets[super_name] = supermarkets.get(super_name, 0) + 1
        
        # Price stats
        if product.get('price'):
            price_stats['with_price'] += 1
            price_stats['prices'].append(product['price'])
    
    # Calculate price statistics
    if price_stats['prices']:
        avg_price = sum(price_stats['prices']) / len(price_stats['prices'])
        min_price = min(price_stats['prices'])
        max_price = max(price_stats['prices'])
    else:
        avg_price = min_price = max_price = 0
    
    markdown = f"""# Spanish Supermarket Product Data Summary

## Processing Information
- **Processed Date**: {timestamp}
- **Total Products**: {len(products)}
- **Source**: Spanish Supermarkets GitHub Database
- **Sample Size**: {N_SAMPLE}
- **Environment**: {ENVIRONMENT}

## Data Quality Metrics
- **Products with Names**: {len([p for p in products if p.get('name')])}
- **Products with Prices**: {price_stats['with_price']}
- **Products with Brands**: {len([p for p in products if p.get('brand')])}
- **Products with Categories**: {len([p for p in products if p.get('category')])}

## Price Analysis
- **Average Price**: {avg_price:.2f} EUR
- **Min Price**: {min_price:.2f} EUR
- **Max Price**: {max_price:.2f} EUR
- **Products with Price Info**: {price_stats['with_price']}/{price_stats['total']} ({price_stats['with_price']/price_stats['total']*100:.1f}%)

## Top Categories
"""
    
    # Add top categories
    sorted_categories = sorted(categories.items(), key=lambda x: x[1], reverse=True)[:10]
    for category, count in sorted_categories:
        markdown += f"- **{category}**: {count} products\n"
    
    markdown += "\n## Top Brands\n"
    
    # Add top brands
    sorted_brands = sorted(brands.items(), key=lambda x: x[1], reverse=True)[:10]
    for brand, count in sorted_brands:
        markdown += f"- **{brand}**: {count} products\n"
    
    markdown += "\n## Supermarkets\n"
    
    # Add supermarkets
    sorted_supermarkets = sorted(supermarkets.items(), key=lambda x: x[1], reverse=True)
    for supermarket, count in sorted_supermarkets:
        markdown += f"- **{supermarket}**: {count} products\n"
    
    markdown += "\n## Sample Products\n"
    
    # Add first 5 products as examples
    for i, product in enumerate(products[:5]):
        price_info = f"{product.get('price', 'N/A')} EUR" if product.get('price') else 'N/A'
        markdown += f"""
### {i+1}. {product.get('name', 'Unknown Product')}
- **Brand**: {product.get('brand', 'N/A')}
- **Category**: {product.get('category', 'N/A')}
- **Price**: {price_info}
- **Supermarket**: {product.get('supermarket', 'N/A')}
- **Availability**: {product.get('availability', 'N/A')}
"""
    
    return markdown

def main():
    """Main ETL pipeline"""
    try:
        log_info("Starting Spanish Supermarket ETL pipeline")
        
        # Step 1: Fetch data
        raw_df = fetch_supermarket_data()
        
        # Step 2: Clean and process
        cleaned_df = clean_and_process_data(raw_df)
        
        # Step 3: Process products
        products = process_supermarket_products(cleaned_df)
        
        # Step 4: Generate Knowledge Base format
        kb_documents = generate_knowledge_base_format(products)
        
        # Step 5: Generate product catalog for Lambda
        product_catalog = generate_product_catalog(products)
        
        # Step 6: Generate outputs
        timestamp = datetime.datetime.now().strftime('%Y%m%d_%H%M%S')
        
        # Upload JSON to data bucket
        upload_to_s3(
            products, 
            f"{S3_PREFIX}/productos_supermercados_es_{N_SAMPLE}_{timestamp}.json",
            DATA_BUCKET,
            'json'
        )
        
        # Upload JSONL for Knowledge Base to KB bucket
        upload_to_s3(
            kb_documents,
            f"supermarket-es/kb_supermercados_es_{N_SAMPLE}_{timestamp}.jsonl",
            KB_BUCKET,
            'jsonl'
        )
        
        # Upload Product Catalog for Lambda to data bucket
        upload_to_s3(
            product_catalog,
            f"{S3_PREFIX}/catalog_supermercados_es_{N_SAMPLE}_{timestamp}.json",
            DATA_BUCKET,
            'json'
        )
        
        # Upload Markdown summary to data bucket
        markdown_summary = generate_markdown_summary(products)
        upload_to_s3(
            markdown_summary,
            f"{S3_PREFIX}/summary_supermercados_es_{N_SAMPLE}_{timestamp}.md",
            DATA_BUCKET,
            'md'
        )
        
        log_info("Spanish Supermarket ETL pipeline completed successfully")
        
        # Job metrics
        job_metrics = {
            'total_products_processed': len(products),
            'kb_documents_generated': len(kb_documents),
            'catalog_items_generated': len(product_catalog),
            'processing_time': datetime.datetime.now().isoformat(),
            'status': 'SUCCESS'
        }
        
        log_info(f"Job metrics: {json.dumps(job_metrics)}")
        
    except Exception as e:
        log_info(f"Pipeline failed with error: {str(e)}")
        raise
    
    finally:
        job.commit()

if __name__ == "__main__":
    main()