FROM python:3.11-slim
WORKDIR /app
COPY services/grocery_shopper/requirements.txt /app/requirements.txt
RUN pip install --no-cache-dir -r requirements.txt
COPY services/ /app/services/
ENV PYTHONUNBUFFERED=1
EXPOSE 8001
CMD ["uvicorn","services.grocery_shopper.main:app","--host","0.0.0.0","--port","8001"]
