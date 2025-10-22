# services/exercises_planner/Dockerfile
FROM public.ecr.aws/docker/library/python:3.11-slim

WORKDIR /app

# Instalar dependencias del sistema
RUN apt-get update && apt-get install -y \
    gcc \
    && rm -rf /var/lib/apt/lists/*

# Copiar requirements desde la ruta del servicio
COPY services/exercises_planner/requirements.txt /app/services/exercises_planner/requirements.txt
RUN pip install --no-cache-dir -r /app/services/exercises_planner/requirements.txt

# Copiar código de la aplicación
COPY services/exercises_planner /app/services/exercises_planner

# Hacer el paquete 'services' importable
ENV PYTHONPATH=/app

# Exponer puerto
EXPOSE 8002

# Variables de entorno por defecto
ENV PORT=8002
ENV PYTHONUNBUFFERED=1

# Healthcheck
HEALTHCHECK --interval=30s --timeout=3s --start-period=40s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:8002/healthz')"

# Comando de inicio
CMD ["python", "-m", "uvicorn", "services.exercises_planner.main:app", "--host", "0.0.0.0", "--port", "8002"]