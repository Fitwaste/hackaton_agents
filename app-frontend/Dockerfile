FROM python:3.11-slim
WORKDIR /app

# 1) copia requirements desde el contexto actual (app-frontend)
COPY requirements.txt /app/requirements.txt
RUN pip install --no-cache-dir -r /app/requirements.txt

# 2) copia todo el proyecto del frontend
COPY . /app/

ENV PYTHONUNBUFFERED=1 \
    STREAMLIT_SERVER_HEADLESS=true \
    STREAMLIT_BROWSER_GATHERUSAGESTATS=false

EXPOSE 8501
CMD ["streamlit","run","app.py","--server.port","8501","--server.headless","true"]
