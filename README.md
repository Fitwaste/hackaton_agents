# Fitness-Food App · Microservicios en AWS Copilot (FastAPI)

Orquesta un plan semanal de **nutrición + ejercicio + calendario** con microservicios en **AWS ECS Fargate** usando **AWS Copilot** y **Service Connect** (DNS interno).

## 🚀 Objetivo
- Generar un plan semanal que combine **macros**, **lista de la compra** y **sesiones de entrenamiento**, y lo **calendarice**.
- Exponer un único endpoint público (orchestrator) y comunicar el resto **por red interna** con Service Connect.

## 🧱 Arquitectura
```
Internet ─▶ ALB (orchestrator) ─▶ /api/*
                    │
                    ├─ exercises.{env}.{app}.local:8002
                    ├─ food.{env}.{app}.local:8001
                    └─ scheduler.{env}.{app}.local:8003
```
Servicios:
- **orchestrator (LB Web Service)**: API pública `/api/*` (FastAPI). Llama a los demás.
- **food (Backend)**: RAG/Mock para **lista de la compra + meal plan**.
- **exercises (Backend)**: RAG para **pool** de ejercicios.
- **scheduler (Backend)**: compone el **calendario** final.

> Los dominios internos los crea Copilot: `http://{service}.{env}.{app}.local:{port}` (ej.: `http://food.prod.fitness-food-app.local:8001`).

## 🔁 Flujo de orquestación
1. **Macros** locales (rápido, determinista).
2. **Exercises**: consulta RAG (3–8s típicamente).
3. **Food**: intenta **agente** (Bedrock) y, si no, **local/mock**.
4. **Scheduler**: compone la semana (10–25s con agente).
5. Devuelve: macros, cesta/menús, calendario, métricas y **warnings**.

## 🗂️ Estructura (resumen)
```
copilot/
  orchestrator/manifest.yml
  food/manifest.yml
  exercises/manifest.yml
  scheduler/manifest.yml
services/
  orchestrator/ (FastAPI)
  grocery_shopper/ (servicio "food")
  exercises/
  scheduler/
```

## ⚙️ Puntos clave de configuración
- **Service Connect** activado en todos los servicios (`network.connect: true`).
- **Healthchecks** activos (si no, el DNS interno no se publica).
- **orchestrator** sirve en `/api` (usar `root_path="/api"` en FastAPI).
- Variables de entorno para **timeouts** y **retries**.
- En `food`, puedes usar `USE_MOCK_FOOD=true` para forzar respuesta local sin Bedrock.

## ▶️ Despliegue (mínimo necesario)
1) Crear app/entorno (una vez):
```bash
copilot app init fitness-food-app
copilot env init --name prod --region eu-west-1
copilot env deploy --name prod
```

2) Desplegar (orden recomendado):
```bash
copilot svc deploy --name food --env prod
copilot svc deploy --name exercises --env prod
copilot svc deploy --name scheduler --env prod
copilot svc deploy --name orchestrator --env prod
```

3) Obtener URL pública del ALB:
```bash
copilot svc show --name orchestrator --env prod
```

## 🧪 Pruebas rápidas
- **Health** (ALB): `GET https://<TU-ALB>/api/healthz`  
- **Plan**: POST a `/api/orchestrator/plan` con el perfil del usuario.  
- **Debug** del orchestrator:  
  - `/api/debug/connectivity` (pings internos)  
  - `/api/debug/last-calls`  
  - `/api/debug/service-stats`

## 🧰 Comandos útiles
- Logs:
```bash
copilot svc logs --name orchestrator --env prod --since 1h
copilot svc logs --name food --env prod --since 1h
```
- Exec (imágenes slim traen pocas utilidades):
```bash
copilot svc exec --name food --env prod --command sh
# prueba simple:
curl -s localhost:8001/healthz
```

## 🧑‍⚕️ Troubleshooting
- **No resuelve `food.prod.fitness-food-app.local`**  
  - Falta **healthcheck** en `food` → la malla no publica el endpoint.  
  - `network.connect` desactivado.  
  - El servicio no arrancó o está en `Stopped`.  
  - Revisa `copilot svc logs --name food`.

- **ECS Deployment Circuit Breaker**  
  - El contenedor no llega a `healthy`.  
  - Verifica que escucha en el **puerto** correcto, variables requeridas y healthcheck `/healthz`.  
  - Revisa eventos con `copilot svc show` y logs de arranque.