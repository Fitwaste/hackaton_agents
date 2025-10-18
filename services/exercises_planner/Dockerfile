FROM python:3.11-slim
WORKDIR /app
COPY services/exercises_planner/requirements.txt /app/requirements.txt
RUN pip install --no-cache-dir -r requirements.txt
COPY services/ /app/services/
ENV PYTHONUNBUFFERED=1
EXPOSE 8002
CMD ["uvicorn","services.exercises_planner.main:app","--host","0.0.0.0","--port","8002"]
