# services/grocery_shopper/Dockerfile

FROM python:3.11-slim

# Directorio de trabajo
WORKDIR /app

# ✅ 1. Instalar herramientas útiles para debugging
RUN apt-get update && \
    apt-get install -y --no-install-recommends \
        curl \
        procps \
        net-tools && \
    apt-get clean && \
    rm -rf /var/lib/apt/lists/*

# ✅ 2. Copiar requirements y instalar dependencias
COPY requirements.txt /app/requirements.txt
RUN pip install --no-cache-dir --upgrade pip && \
    pip install --no-cache-dir -r /app/requirements.txt

# ✅ 3. Copiar TODO el código DIRECTAMENTE a /app
#        (no a /app/services/grocery_shopper)
COPY . /app/

# ✅ 4. Variables de entorno
ENV PYTHONUNBUFFERED=1 \
    PORT=8001 \
    USE_MOCK_FOOD=true

# ✅ 5. Usuario no-root (seguridad)
RUN useradd -m -u 1000 appuser && \
    chown -R appuser:appuser /app
USER appuser

EXPOSE 8001

# ✅ 6. Health check (para que ECS sepa si está vivo)
HEALTHCHECK --interval=30s --timeout=10s --start-period=40s --retries=3 \
    CMD curl -f http://localhost:8001/healthz || exit 1

# ✅ 7. Comando SIMPLE (main.py está en /app directamente)
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8001"]
#               ^^^^^^^^ CAMBIO: Ya no dice "services.grocery_shopper.main"