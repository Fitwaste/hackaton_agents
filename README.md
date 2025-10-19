# AI Fitness & Food — README de Deploy, Salud y Operación (AWS Copilot)

Este README trae **todo** lo necesario para desplegar y operar la demo multi-servicio en **AWS ECS Fargate** con **AWS Copilot**:

- **exercises** (Backend Service, puerto 8002)
- **food** (Backend Service, puerto 8001)
- **scheduler** (Backend Service, puerto 8003)
- **orchestrator** (Load Balanced Web Service, expone `/api`)
- **frontend** (Load Balanced Web Service, expone `/`)

> ⚠️ Los comandos están pensados para **PowerShell en Windows** (tu contexto). En Linux/Mac, sustituye `^` por `\` en `curl` y quita backticks.

---

## 0) Requisitos

- **Docker Desktop** encendido.
- **AWS CLI v2** y **Copilot CLI** instalados.
- Usuario IAM con permisos para ECS/ECR/CloudFormation, y región **eu-west-1**.

Comprobación de credenciales:
```powershell
aws sts get-caller-identity
# Si falla, configura:
aws configure
# Default region: eu-west-1
# Default output: json
```

Asegúrate de no tener credenciales en variables de entorno que pisen tu perfil:
```powershell
Remove-Item Env:AWS_ACCESS_KEY_ID     -ErrorAction SilentlyContinue
Remove-Item Env:AWS_SECRET_ACCESS_KEY -ErrorAction SilentlyContinue
Remove-Item Env:AWS_SESSION_TOKEN     -ErrorAction SilentlyContinue
```

---

## 1) Estructura (referencia rápida)

```
.
├─ services/
│  ├─ exercises/
│  ├─ food/
│  ├─ scheduler/
│  └─ orchestrator/
├─ app-frontend/        # Streamlit frontend
└─ copilot/
   ├─ exercises/manifest.yml
   ├─ food/manifest.yml
   ├─ scheduler/manifest.yml
   ├─ orchestrator/manifest.yml
   └─ frontend/manifest.yml
```

**Manifest de `orchestrator` (resumen):**
```yaml
name: orchestrator
type: Load Balanced Web Service

image:
  build:
    context: ./services/orchestrator
    dockerfile: ./services/orchestrator/Dockerfile
port: 8000

http:
  path: /api
  healthcheck:
    path: /healthz
    healthy_threshold: 2
    interval: 10s
    timeout: 5s

cpu: 256
memory: 512

variables:
  EXER_PLANNER_URL: "http://exercises.${COPILOT_ENVIRONMENT_NAME}.${COPILOT_APPLICATION_NAME}.local:8002"
  EXER_TIMEOUT_SEC: 8
  EXER_RETRIES: 0
  FOOD_AGENT_URL:   "http://food.${COPILOT_ENVIRONMENT_NAME}.${COPILOT_APPLICATION_NAME}.local:8001"
  FOOD_TIMEOUT_SEC: 10
  FOOD_RETRIES: 0
  SCHEDULER_URL:    "http://scheduler.${COPILOT_ENVIRONMENT_NAME}.${COPILOT_APPLICATION_NAME}.local:8003"
  APP_VERSION: 0.1.0
  ENVIRONMENT: ${COPILOT_ENVIRONMENT_NAME}
```

**Manifest de `frontend` (resumen):**
```yaml
name: frontend
type: Load Balanced Web Service

image:
  build: app-frontend/Dockerfile
  port: 8501

http:
  path: "/"
  healthcheck:
    path: "/"
    grace_period: 30s

network:
  connect: true

variables:
  # DNS interno vía Service Connect
  ORCHESTRATOR_URL: "http://orchestrator.${COPILOT_ENVIRONMENT_NAME}.${COPILOT_APPLICATION_NAME}.local:8000/orchestrator/plan"
```

> **DNS internos (Service Connect):**
> - `exercises.${ENV}.${APP}.local:8002`
> - `food.${ENV}.${APP}.local:8001`
> - `scheduler.${ENV}.${APP}.local:8003`
> - `orchestrator.${ENV}.${APP}.local:8000`

---

## 2) Inicialización (solo 1ª vez)

Desde la **raíz del repo**:

```powershell
# Crea la app y el entorno (una vez)
copilot app init --name fitness-food-app
copilot env init --name prod --region eu-west-1
```

Si NO existen manifests y quieres generarlos (no los dupliques si ya están):
```powershell
copilot svc init --name exercises    --svc-type "Backend Service"           --dockerfile ./services/exercises/Dockerfile     --port 8002
copilot svc init --name food         --svc-type "Backend Service"           --dockerfile ./services/food/Dockerfile          --port 8001
copilot svc init --name scheduler    --svc-type "Backend Service"           --dockerfile ./services/scheduler/Dockerfile     --port 8003
copilot svc init --name orchestrator --svc-type "Load Balanced Web Service" --dockerfile ./services/orchestrator/Dockerfile  --port 8000
copilot svc init --name frontend     --svc-type "Load Balanced Web Service" --dockerfile ./app-frontend/Dockerfile           --port 8501
```

---

## 3) Despliegue (orden recomendado)

Asegúrate de que **Docker Desktop** está “Running”.

```powershell
# 1) Servicios internos
copilot svc deploy --name exercises  --env prod
copilot svc deploy --name food       --env prod
copilot svc deploy --name scheduler  --env prod

# 2) Orchestrator (API pública /api)
copilot svc deploy --name orchestrator --env prod

# 3) Frontend (UI pública /)
copilot svc deploy --name frontend --env prod
```

**Forzar redeploy** si no detecta cambios:
```powershell
copilot svc deploy --name orchestrator --env prod --force
copilot svc deploy --name frontend     --env prod --force
```

---

## 4) URLs públicas

Cuando despliegas un **LB Web Service**, Copilot imprime el **ALB**:
```
http://fitnes-Publi-XXXXXXXX.eu-west-1.elb.amazonaws.com
```

- **Frontend (UI):**  
  `http://fitnes-Publi-XXXXXXXX.eu-west-1.elb.amazonaws.com/`

- **Orchestrator (API):**  
  Health: `http://fitnes-Publi-XXXXXXXX.eu-west-1.elb.amazonaws.com/api/healthz`  
  Plan:   `http://fitnes-Publi-XXXXXXXX.eu-west-1.elb.amazonaws.com/api/orchestrator/plan`

Obtener la URL vía CloudFormation:
```powershell
aws cloudformation describe-stacks ^
  --stack-name fitness-food-app-prod-orchestrator ^
  --query "Stacks[0].Outputs[?OutputKey=='ServiceURL'].OutputValue" ^
  --output text
```

---

## 5) Health checks y pruebas

**Orchestrator – healthz (público):**
```powershell
curl -sS http://fitnes-Publi-XXXXXXXX.eu-west-1.elb.amazonaws.com/api/healthz
```

**Orchestrator – `/orchestrator/plan` (público):**
```powershell
$body = @{
  user_id         = "demo-user"
  age             = 29
  sex             = "male"
  height_cm       = 178
  weight_kg       = 83.5
  goal            = "fat_loss"
  experience      = "beginner"
  days_available  = @("Mon","Wed","Fri","Sun")
  injuries        = @()
  diet            = @{ preferences=@(); exclusions=@(); budget_eur_per_week=45 }
  location        = "Barcelona"
  exercise_prefs  = @{ free_text="morning runs and 2 strength" }
} | ConvertTo-Json

curl -sS -X POST "http://fitnes-Publi-XXXXXXXX.eu-west-1.elb.amazonaws.com/api/orchestrator/plan" `
  -H "Content-Type: application/json" `
  -d $body
```

**Health interno (desde un contenedor, Service Connect):**
```powershell
copilot svc exec --name frontend --env prod --command "curl -sS http://orchestrator.prod.fitness-food-app.local:8000/healthz"
```

---

## 6) Estado, logs y depuración

**Estado de servicios:**
```powershell
copilot svc status --name exercises
copilot svc status --name food
copilot svc status --name scheduler
copilot svc status --name orchestrator
copilot svc status --name frontend
```

**Logs en tiempo real:**
```powershell
copilot svc logs --name orchestrator --follow
copilot svc logs --name frontend --follow
```

**Variables dentro del contenedor:**
```powershell
copilot svc exec --name frontend --env prod --command "printenv ORCHESTRATOR_URL"
```

**Shell/Comandos en contenedor:**
```powershell
copilot svc exec --name orchestrator --env prod --command "ls -la"
```

---

## 7) Problemas comunes

**`The security token included in the request is invalid` (AWS CLI):**
```powershell
aws sts get-caller-identity
# Si falla:
aws configure
# Region: eu-west-1 | output: json

# Elimina variables de entorno que pisen tu perfil:
Remove-Item Env:AWS_ACCESS_KEY_ID     -ErrorAction SilentlyContinue
Remove-Item Env:AWS_SECRET_ACCESS_KEY -ErrorAction SilentlyContinue
Remove-Item Env:AWS_SESSION_TOKEN     -ErrorAction SilentlyContinue
```

**`docker daemon is not responsive` durante deploy:**
- Abre **Docker Desktop**, espera a “Running”.

**Frontend muestra `{"detail":"Not Found"}`:**
- Estás abriendo la **URL del orchestrator**; usa la **URL del frontend**.
- O bien el ALB aún no ha pasado health; espera unos segundos y refresca.

**El frontend llama a `localhost`:**
- En `copilot/frontend/manifest.yml` debe estar:
  ```yaml
  ORCHESTRATOR_URL: "http://orchestrator.${COPILOT_ENVIRONMENT_NAME}.${COPILOT_APPLICATION_NAME}.local:8000/orchestrator/plan"
  ```
- Redeploy:
  ```powershell
  copilot svc deploy --name frontend --env prod --force
  ```

---

## 8) Mantenimiento

**Mostrar detalles de un servicio:**
```powershell
copilot svc show --name orchestrator
```

**Eliminar servicio (⚠️ destruye la pila de ese servicio):**
```powershell
copilot svc delete --name orchestrator --env prod
```

**Eliminar app completa (⚠️ destruye TODO):**
```powershell
copilot app delete
```

---

## 9) Orden de arranque recomendado (resumen)

```powershell
# Internos
copilot svc deploy --name exercises  --env prod
copilot svc deploy --name food       --env prod
copilot svc deploy --name scheduler  --env prod

# Público API
copilot svc deploy --name orchestrator --env prod

# Web UI
copilot svc deploy --name frontend --env prod
```

---

## 10) Endpoints de referencia

- **Orchestrator (público):**
  - `GET  /api/healthz`
  - `POST /api/orchestrator/plan`

- **Frontend (público):**
  - `GET /` (Streamlit UI)

- **Servicios internos (solo dentro del VPC mediante Service Connect):**
  - `http://exercises.${ENV}.${APP}.local:8002/...`
  - `http://food.${ENV}.${APP}.local:8001/...`
  - `http://scheduler.${ENV}.${APP}.local:8003/...`
  - `http://orchestrator.${ENV}.${APP}.local:8000/...`

---

**Listo.** Con este README puedes **inicializar**, **desplegar**, **verificar health**, **ver logs** y **depurar** la conectividad entre servicios en tu entorno **prod** de AWS Copilot.
