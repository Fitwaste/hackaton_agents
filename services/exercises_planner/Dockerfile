FROM python:3.11-slim
WORKDIR /app

# El contexto de build será la carpeta services/exercises_planner,
# por eso copiamos requirements.txt desde AQUÍ (sin prefijos).
COPY requirements.txt /app/requirements.txt
RUN pip install --no-cache-dir -r /app/requirements.txt

# Colocamos el código del servicio bajo el paquete "services/exercises_planner"
RUN mkdir -p /app/services/exercises_planner
COPY . /app/services/exercises_planner

ENV PYTHONUNBUFFERED=1
EXPOSE 8002

# Arranque del planner (tu main es services/exercises_planner/main.py)
CMD ["uvicorn", "services.exercises_planner.main:app", "--host", "0.0.0.0", "--port", "8002"]
