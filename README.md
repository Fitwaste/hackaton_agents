# Fitness-Food App · Microservices on AWS Copilot (FastAPI)

Orchestrate a weekly plan of **nutrition + exercise + calendar** using microservices on **AWS ECS Fargate** with **AWS Copilot** and **Service Connect** (internal DNS).

## 🚀 Objective
- Generate a weekly plan combining **macros**, **shopping list**, and **training sessions**, and **schedule** it.
- Expose a single **public endpoint** (orchestrator) and communicate internally using **Service Connect**.

## 🧱 Architecture
```
Internet ─▶ ALB (orchestrator) ─▶ /api/*
                    │
                    ├─ exercises.{env}.{app}.local:8002
                    ├─ food.{env}.{app}.local:8001
                    └─ scheduler.{env}.{app}.local:8003
```
Services:
- **orchestrator (LB Web Service)**: Public API `/api/*` (FastAPI). Calls the rest.
- **food (Backend)**: RAG/Mock for **shopping list + meal plan**.
- **exercises (Backend)**: RAG for **exercise pool**.
- **scheduler (Backend)**: builds the **final schedule**.

> Copilot creates internal domains: `http://{service}.{env}.{app}.local:{port}` (e.g. `http://food.prod.fitness-food-app.local:8001`).

## 🔁 Orchestration Flow
1. **Macros** locally (fast, deterministic).
2. **Exercises**: RAG query (typically 3–8s).
3. **Food**: tries **agent** (Bedrock) and if not, **local/mock**.
4. **Scheduler**: builds the week (10–25s with agent).
5. Returns: macros, basket/menus, calendar, metrics and **warnings**.

## 🗂️ Structure (summary)
```
copilot/
  orchestrator/manifest.yml
  food/manifest.yml
  exercises/manifest.yml
  scheduler/manifest.yml
services/
  orchestrator/ (FastAPI)
  grocery_shopper/ (service "food")
  exercises/
  scheduler/
```

## ⚙️ Key Configuration Points
- **Service Connect** enabled in every service (`network.connect: true`).
- **Healthchecks** active (if not, internal DNS is not published).
- **orchestrator** serves at `/api` (use `root_path="/api"` in FastAPI).
- Environment variables for **timeouts** and **retries**.
- In `food`, you can use `USE_MOCK_FOOD=true` to force local response without Bedrock.

## ▶️ Deployment (minimal required)
1) Create app/environment (once):
```bash
copilot app init fitness-food-app
copilot env init --name prod --region eu-west-1
copilot env deploy --name prod
```

2) Deploy (recommended order):
```bash
copilot svc deploy --name food --env prod
copilot svc deploy --name exercises --env prod
copilot svc deploy --name scheduler --env prod
copilot svc deploy --name orchestrator --env prod
```

3) Get public ALB URL:
```bash
copilot svc show --name orchestrator --env prod
```

## 🧪 Quick Tests
- **Health** (ALB): `GET https://<YOUR-ALB>/api/healthz`  
- **Plan**: POST to `/api/orchestrator/plan` with user profile.  
- **Debug** on orchestrator:  
  - `/api/debug/connectivity` (internal pings)  
  - `/api/debug/last-calls`  
  - `/api/debug/service-stats`

## 🧰 Useful Commands
- Logs:
```bash
copilot svc logs --name orchestrator --env prod --since 1h
copilot svc logs --name food --env prod --since 1h
```
- Exec (slim images have few tools):
```bash
copilot svc exec --name food --env prod --command sh
# simple test:
curl -s localhost:8001/healthz
```

## 🧑‍⚕️ Troubleshooting
- **Cannot resolve `food.prod.fitness-food-app.local`**  
  - Missing **healthcheck** in `food` → mesh won’t publish endpoint.  
  - `network.connect` disabled.  
  - Service didn't start or is `Stopped`.  
  - Check `copilot svc logs --name food`.

- **ECS Deployment Circuit Breaker**  
  - Container never becomes `healthy`.  
  - Verify it listens on the correct **port**, required variables, and healthcheck `/healthz`.  
  - Check events via `copilot svc show` and startup logs.
