# services/grocery_shopper/Dockerfile
FROM python:3.11-slim
WORKDIR /app

# deps del microservicio
COPY requirements.txt /app/services/grocery_shopper/requirements.txt
RUN pip install --no-cache-dir -r /app/services/grocery_shopper/requirements.txt

# Copy the service code from the build context (./services/grocery_shopper)
COPY . /app/services/grocery_shopper
ENV PYTHONPATH=/app

EXPOSE 8001
CMD ["uvicorn","services.grocery_shopper.main:app","--host","0.0.0.0","--port","8001"]
