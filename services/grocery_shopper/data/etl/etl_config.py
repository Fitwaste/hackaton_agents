#!/usr/bin/env python3

"""
ETL Configuration and Validation Script
Valida la configuración ETL y muestra el mapeo entre notebooks y scripts
"""

import json
import os
import boto3
from pathlib import Path
from typing import Dict, List

# Configuration
REGION = "eu-west-3"
ENVIRONMENT = "dev"

# Paths
GROCERY_SHOPPER_DIR = Path("/home/acraf/startup/hackaton_agents/services/grocery_shopper")
NOTEBOOKS_DIR = GROCERY_SHOPPER_DIR / "data"
ETL_SCRIPTS_DIR = GROCERY_SHOPPER_DIR / "data/etl/glue-scripts"

# AWS Resources
BUCKETS = {
    "data": "grocery-shopper-data-dev-033995042753",
    "kb": "grocery-shopper-data-kb-dev-033995042753", 
    "scripts": "grocery-shopper-data-glue-scripts-dev-033995042753"
}

GLUE_JOBS = {
    "openfoodfacts": "grocery-shopper-openfoodfacts-etl-dev",
    "supermarket": "grocery-shopper-supermarket-es-etl-dev"
}

# Notebook to Script mapping
NOTEBOOK_MAPPINGS = {
    "OpenFoodFacts.ipynb": {
        "script": "openfoodfacts_etl_working.py",
        "job": "grocery-shopper-openfoodfacts-etl-dev",
        "description": "OpenFoodFacts products with nutrition data",
        "output_prefix": "openfoodfacts/",
        "sample_size": 100
    },
    "SupermarketData_ES.ipynb": {
        "script": "supermarket_es_etl.py", 
        "job": "grocery-shopper-supermarket-es-etl-dev",
        "description": "Spanish supermarket products dataset",
        "output_prefix": "supermarket-es/",
        "sample_size": 1000
    }
}

def print_header(title: str):
    """Print formatted header"""
    print(f"\n{'='*60}")
    print(f"🔧 {title}")
    print(f"{'='*60}")

def print_section(title: str):
    """Print section header"""
    print(f"\n📋 {title}")
    print("-" * 40)

def check_local_files():
    """Check if local files exist"""
    print_section("Local File Status")
    
    # Check notebooks
    for notebook in NOTEBOOK_MAPPINGS.keys():
        notebook_path = NOTEBOOKS_DIR / notebook
        status = "✅ EXISTS" if notebook_path.exists() else "❌ MISSING"
        print(f"Notebook {notebook}: {status}")
    
    # Check ETL scripts
    for mapping in NOTEBOOK_MAPPINGS.values():
        script_path = ETL_SCRIPTS_DIR / mapping["script"]
        status = "✅ EXISTS" if script_path.exists() else "❌ MISSING"
        print(f"Script {mapping['script']}: {status}")

def check_aws_resources():
    """Check AWS resources"""
    print_section("AWS Resources Status")
    
    # Check S3 buckets
    s3_client = boto3.client('s3', region_name=REGION)
    for bucket_type, bucket_name in BUCKETS.items():
        try:
            s3_client.head_bucket(Bucket=bucket_name)
            print(f"S3 Bucket ({bucket_type}): ✅ {bucket_name}")
        except Exception as e:
            print(f"S3 Bucket ({bucket_type}): ❌ {bucket_name} - {e}")
    
    # Check Glue jobs
    glue_client = boto3.client('glue', region_name=REGION)
    for job_type, job_name in GLUE_JOBS.items():
        try:
            glue_client.get_job(JobName=job_name)
            print(f"Glue Job ({job_type}): ✅ {job_name}")
        except Exception as e:
            print(f"Glue Job ({job_type}): ❌ {job_name} - {e}")

def show_etl_pipeline_mapping():
    """Show the complete ETL pipeline mapping"""
    print_section("ETL Pipeline Mapping")
    
    for i, (notebook, config) in enumerate(NOTEBOOK_MAPPINGS.items(), 1):
        print(f"\n{i}. {config['description']}")
        print(f"   📓 Notebook: {notebook}")
        print(f"   🐍 Script: {config['script']}")
        print(f"   ⚙️  Job: {config['job']}")
        print(f"   📁 Output: s3://{BUCKETS['data']}/{config['output_prefix']}")
        print(f"   📚 KB Data: s3://{BUCKETS['kb']}/{config['output_prefix']}")
        print(f"   🔢 Sample Size: {config['sample_size']} products")

def show_usage_commands():
    """Show usage commands"""
    print_section("Usage Commands")
    
    etl_dir = GROCERY_SHOPPER_DIR / "data/etl"
    
    print(f"📍 ETL Directory: {etl_dir}")
    print(f"\n🚀 Run complete ETL pipeline:")
    print(f"   cd {etl_dir} && ./run_etl_pipeline.sh")
    
    print(f"\n👁️  Monitor ETL jobs:")
    print(f"   cd {etl_dir} && ./monitor_etl_jobs.sh")
    
    print(f"\n📤 Sync scripts to S3:")
    print(f"   cd {etl_dir} && ./sync_scripts.sh")
    
    print(f"\n⚡ Start individual jobs:")
    for job_type, job_name in GLUE_JOBS.items():
        print(f"   aws glue start-job-run --job-name {job_name} --region {REGION}")

def show_data_flow():
    """Show data flow architecture"""
    print_section("Data Flow Architecture")
    
    print("""
    📓 Notebooks (Development)
         ↓
    🐍 Glue Scripts (Production)  
         ↓
    ⚙️  AWS Glue Jobs
         ↓
    📁 S3 Data Buckets
         ↓ 
    🧠 Bedrock Knowledge Base
         ↓
    🤖 Bedrock Agent
    """)
    
    print("\nData Processing Steps:")
    print("1. 📥 Extract: Download/generate product data")
    print("2. 🧹 Transform: Clean, structure, and enrich data")  
    print("3. 📤 Load: Upload to S3 in multiple formats")
    print("4. 🔄 Sync: Ingest into Knowledge Base")
    print("5. 🎯 Query: Agent uses KB for recommendations")

def main():
    """Main configuration checker"""
    print_header("Grocery Shopper ETL Configuration")
    
    print(f"🌍 Environment: {ENVIRONMENT}")
    print(f"🏠 Region: {REGION}")
    print(f"📍 Project Dir: {GROCERY_SHOPPER_DIR}")
    
    # Run checks
    check_local_files()
    check_aws_resources()
    show_etl_pipeline_mapping()
    show_data_flow()
    show_usage_commands()
    
    print(f"\n{'='*60}")
    print("✅ Configuration check completed!")
    print("🚀 Ready to run ETL pipeline")
    print(f"{'='*60}")

if __name__ == "__main__":
    main()