# 🛒 Grocery Shopper Service

Servicio inteligente de compras de supermercado que combina búsqueda RAG, optimización nutricional y planificación de comidas para usuarios españoles.

## 🎯 Características

- **🔍 Búsqueda RAG**: Encuentra productos usando procesamiento de lenguaje natural
- **🥗 Datos nutricionales**: 1000+ productos con información nutricional de OpenFoodFacts
- **🛒 Catálogo español**: Productos de Mercadona, Carrefour y otros supermercados españoles
- **📊 Optimización**: Balances nutricionales, presupuesto y preferencias personales
- **📅 Planificación**: Planes de comidas semanales automatizados
- **☁️ Cloud-ready**: Listo para desplegar en AWS con Copilot

## 🏗️ Arquitectura

```
├── main.py              # FastAPI application
├── settings.py          # Configuración por entornos
├── requirements.txt     # Dependencias Python
├── Dockerfile          # Containerización
├── data/
│   └── exports/
│       ├── productos_supermercado_es_1000.json  # Catálogo productos
│       └── supermercado_es_rag_1000.jsonl      # Datos nutricionales
└── agent/              # Notebooks experimentales Bedrock Agent
```

## 📋 API Endpoints

### `GET /healthz`
- Health check del servicio
- Response: `{"status": "ok", "service": "grocery_shopper"}`

### `GET /products_catalog`
- Información del catálogo de productos
- Response: Total productos, supermercados, categorías

### `GET /nutrition_data` 
- Información de datos nutricionales disponibles
- Response: Total items, categorías, muestra

### `POST /search_products`
```json
{
  "query": "pollo saludable",
  "preferences": ["proteína", "bajo-grasa"],
  "exclusions": ["procesado"],
  "max_results": 20
}
```

### `POST /optimize_and_plan`
```json
{
  "macro_targets": {
    "kcal": 2000,
    "protein_g": 150, 
    "carbs_g": 200,
    "fat_g": 70
  },
  "preferences": {
    "preferences": ["mediterránea", "vegetales"],
    "exclusions": ["cerdo", "marisco"],
    "budget_eur_per_week": 50,
    "city": "Barcelona"
  },
  "query": "alimentación saludable"
}
```

## 🚀 Despliegue Local

### Prerrequisitos
- Python 3.11+
- Docker (opcional)

### Instalación
```bash
# Clonar el repositorio
git clone <repo>
cd hackaton_agents

# Configurar entorno Python
python -m venv .venv
source .venv/bin/activate  # Linux/Mac
pip install -r services/grocery_shopper/requirements.txt

# Ejecutar el servicio
cd services/grocery_shopper
uvicorn main:app --host 0.0.0.0 --port 8001 --reload
```

### Con Docker Compose
```bash
# Desde la raíz del proyecto
docker-compose up food --build
```

El servicio estará disponible en `http://localhost:8001`

## ☁️ Despliegue AWS

### Usando AWS Copilot
```bash
# Ejecutar script automatizado
./deploy-grocery-shopper.sh
```

### Manual con Copilot CLI
```bash
# Inicializar aplicación (primera vez)
copilot app init hackaton-agents

# Desplegar entorno
copilot env init --name prod
copilot env deploy --name prod

# Desplegar servicio
copilot svc deploy --name food --env prod
```

### Variables de Entorno

| Variable | Descripción | Default |
|----------|-------------|---------|
| `AWS_REGION` | Región AWS | `eu-west-1` |
| `PRODUCTS_BUCKET` | Bucket S3 para productos | Local file |
| `NUTRITION_BUCKET` | Bucket S3 para nutrición | Local file |
| `DEFAULT_BUDGET_EUR_PER_WEEK` | Presupuesto por defecto | `45` |
| `DEFAULT_CITY` | Ciudad por defecto | `Barcelona` |
| `LOG_LEVEL` | Nivel de logging | `INFO` |

## 🧪 Testing

```bash
# Test básico de carga
python -c "from main import load_products; print(f'✅ {len(load_products())} products loaded')"

# Test de búsqueda
python -c "from main import search_products; print(search_products('pollo', [], [], 3))"

# Test completo de API
pytest tests/  # (si hay tests implementados)
```

## 📊 Datos

### Productos de Supermercado
- **Fuente**: Catálogos de Mercadona, Carrefour, DIA
- **Formato**: JSON con nombre, precio, categoría, supermercado
- **Total**: 1,000 productos
- **Actualización**: Manual (agregar más mediante scraping)

### Datos Nutricionales
- **Fuente**: OpenFoodFacts
- **Formato**: JSONL con texto enriquecido para RAG
- **Total**: 1,000 items
- **Contenido**: Información nutricional detallada

## 🔧 Configuración Avanzada

### Usar S3 para Datos
```bash
# Subir datos a S3
aws s3 cp data/exports/productos_supermercado_es_1000.json s3://mi-bucket/
aws s3 cp data/exports/supermercado_es_rag_1000.jsonl s3://mi-bucket/

# Configurar variables de entorno
export PRODUCTS_BUCKET=mi-bucket
export PRODUCTS_KEY=productos_supermercado_es_1000.json
export NUTRITION_BUCKET=mi-bucket
export NUTRITION_KEY=supermercado_es_rag_1000.jsonl
```

### Integración con Bedrock Agent
Ver notebooks en `agent/` para integración con AWS Bedrock Agent que combina:
1. Knowledge Base con datos nutricionales
2. Lambda Function para productos actuales
3. Respuestas inteligentes en español

## 🐛 Troubleshooting

### Problemas Comunes

**Error: Módulo no encontrado**
```bash
export PYTHONPATH=/path/to/hackaton_agents:$PYTHONPATH
```

**Error: Archivos de datos no encontrados**
```bash
# Verificar que existen los archivos de datos
ls -la services/grocery_shopper/data/exports/
```

**Error: Puerto en uso**
```bash
# Cambiar puerto
uvicorn main:app --port 8002
```

### Logs y Debugging
```bash
# Logs locales
uvicorn main:app --log-level debug

# Logs en AWS
copilot svc logs --name food --env prod --follow
```

## 🤝 Contribución

1. Fork del repositorio
2. Crear branch para feature: `git checkout -b feature/nueva-funcionalidad`
3. Commit de cambios: `git commit -am 'Agregar nueva funcionalidad'`
4. Push del branch: `git push origin feature/nueva-funcionalidad`
5. Crear Pull Request

## 📄 Licencia

MIT License - Ver archivo `LICENSE` para detalles.

## 🎯 Roadmap

- [ ] Integración con más supermercados españoles
- [ ] Modelo de embeddings para mejor búsqueda semántica
- [ ] API de recommendations personalizadas
- [ ] Dashboard web para gestión
- [ ] Notificaciones de ofertas y productos próximos a caducar
- [ ] Integración con sistemas de delivery

---

**¡Disfruta de tus compras inteligentes! 🛒✨**