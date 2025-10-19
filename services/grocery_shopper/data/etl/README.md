# ETL Jobs para Grocery Shopper

Este directorio contiene los jobs de AWS Glue para automatizar la ingesta de datos.

## Scripts ETL Disponibles

### 1. OpenFoodFacts ETL (`openfoodfacts_etl_working.py`)
- **Fuente**: Datos de OpenFoodFacts 
- **Proceso**: Genera productos de muestra con información nutricional completa
- **Salida**: JSON estructurado + JSONL para Knowledge Base
- **Configuración**: 100 productos por defecto

### 2. Spanish Supermarket ETL (`supermarket_es_etl.py`) 
- **Fuente**: CSV de productos de supermercados españoles
- **Proceso**: Descarga, limpia y estructura datos reales de supermercados
- **Salida**: JSON con productos + catálogo + JSONL para Knowledge Base
- **Configuración**: 1000 productos por defecto

## Arquitectura ETL

```
Notebooks (desarrollo) → Scripts Glue (producción) → S3 → Knowledge Base
     ↓                        ↓                     ↓           ↓
OpenFoodFacts.ipynb    openfoodfacts_etl_working.py    S3 Data   Bedrock KB
SupermarketData_ES.ipynb  supermarket_es_etl.py         Buckets   Ingestion
```

## Buckets S3

- **Scripts**: `grocery-shopper-data-glue-scripts-dev-033995042753`
- **Data**: `grocery-shopper-data-dev-033995042753` 
- **Knowledge Base**: `grocery-shopper-data-kb-dev-033995042753`

## Jobs de AWS Glue

1. **grocery-shopper-openfoodfacts-etl-dev**
   - Script: `openfoodfacts_etl_working.py`
   - Parámetros: `DATA_BUCKET`, `KB_BUCKET`, `ENVIRONMENT`, `N_SAMPLE`

2. **grocery-shopper-supermarket-es-etl-dev**  
   - Script: `supermarket_es_etl.py`
   - Parámetros: `environment`, `data-bucket`, `kb-bucket`

## Uso

### Ejecutar Jobs Manualmente
```bash
# OpenFoodFacts ETL
aws glue start-job-run --job-name grocery-shopper-openfoodfacts-etl-dev --region eu-west-3

# Spanish Supermarket ETL  
aws glue start-job-run --job-name grocery-shopper-supermarket-es-etl-dev --region eu-west-3
```

### Automatizar con Scripts
```bash
# Ejecutar pipeline completo
./run_etl_pipeline.sh

# Monitorear jobs
./monitor_etl_jobs.sh
```

## Output Data Structure

### OpenFoodFacts
```json
{
  "code": "openfoodfacts_000001",
  "product_name": "Leche Entera - 1", 
  "brands": "Central Lechera Asturiana",
  "categories": "Lácteos",
  "nutrition": {
    "energy_kcal_100g": 51.0,
    "proteins_100g": 3.2,
    "fat_100g": 3.5
  }
}
```

### Spanish Supermarket
```json
{
  "id": "P001",
  "name": "Pechuga de Pollo Fresca",
  "price": 4.50,
  "category": "Carnes",
  "subcategory": "Aves y pollo", 
  "expiration_date": "2025-10-26"
}
```

## Knowledge Base Format (JSONL)
```json
{"content": "**Leche Entera**\n\n**Marca:** Central Lechera...", "metadata": {"source": "openfoodfacts", "product_code": "..."}}
```