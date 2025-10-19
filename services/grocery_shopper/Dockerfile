FROM python:3.11-slim
WORKDIR /app

COPY requirements.txt /app/requirements.txt
RUN pip install --no-cache-dir -r /app/requirements.txt

# instalamos el código del servicio bajo el paquete "services/grocery_shopper"
RUN mkdir -p /app/services/grocery_shopper
COPY . /app/services/grocery_shopper

EXPOSE 8001
CMD ["uvicorn","services.grocery_shopper.mock_food:app","--host","0.0.0.0","--port","8001"]
