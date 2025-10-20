# services/grocery_shopper/Dockerfile
FROM python:3.11-slim
WORKDIR /app

# deps del microservicio
COPY services/grocery_shopper/requirements.txt /app/requirements.txt
RUN pip install --no-cache-dir -r /app/requirements.txt

# copia SOLO tu servicio al lugar correcto del PYTHONPATH
COPY services/grocery_shopper /app/services/grocery_shopper
ENV PYTHONPATH=/app

EXPOSE 8001
CMD ["uvicorn","services.grocery_shopper.mock_food:app","--host","0.0.0.0","--port","8001"]
