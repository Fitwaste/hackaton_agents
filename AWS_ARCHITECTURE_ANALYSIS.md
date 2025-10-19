# 🏗️ AWS Architecture & Services Analysis - Hackathon Agents Project

## 📊 **Complete AWS Services Inventory**

Based on the comprehensive project scan, here are all the AWS services identified:

---

## 🎯 **Core AWS Services Used**

### 1. **AWS Bedrock** 🤖
- **Service**: Amazon Bedrock (AI/ML Platform)
- **Usage**: 
  - Foundation Models (Claude 3 Sonnet, Amazon Nova Lite)
  - Bedrock Agents for conversational AI
  - Knowledge Bases for RAG (Retrieval Augmented Generation)
- **Components**:
  - Agent ID: `QYN1EI0AJJ`
  - Agent Alias: `GKWXWBSWGC` and `ILXVGUIVFC`
  - Foundation Model ARN: `arn:aws:bedrock:eu-west-3:033995042753:inference-profile/eu.amazon.nova-lite-v1:0`
- **Region**: `eu-west-3`
- **Files**: `/services/grocery_shopper/agent/` (multiple notebooks)

### 2. **AWS Lambda** ⚡
- **Service**: AWS Lambda (Serverless Functions)
- **Usage**: 
  - Action Group executors for Bedrock Agents
  - Fitness tool processing
  - Mercadona supermarket API integration
- **Functions**:
  - `crawlingSupermarket-r3xb3` (ARN: `arn:aws:lambda:eu-west-3:033995042753:function:crawlingSupermarket-r3xb3`)
  - Fitness tool lambda (in `/lambdas/fitness_tool/`)
- **Runtime**: Python 3.12
- **Files**: `/lambdas/`, agent diagnosis reports

### 3. **Amazon S3** 🗂️
- **Service**: Amazon Simple Storage Service
- **Usage**:
  - Data storage for exercises and nutrition data
  - Knowledge Base data source
  - Configuration and static assets
- **Buckets**:
  - `grocercyproducts` (OpenFoodFacts nutrition data)
  - `hackathon-exercises-1760825496` (exercises catalog)
- **Files**: Multiple data export notebooks, Copilot configurations

### 4. **AWS ECS (via Copilot)** 🐳
- **Service**: Amazon Elastic Container Service
- **Usage**: Container orchestration for microservices
- **Services**:
  - `food` (grocery shopper service) - Port 8001
  - `exercises` (exercise planner service) - Port 8002
  - `orchestrator` (coordination service) - Port 8000
  - `frontend` (Streamlit web app) - Port 8501
- **Resource Allocation**: 256 CPU units, 512 MiB memory per service
- **Files**: `/copilot/*/manifest.yml`

### 5. **Application Load Balancer (ALB)** ⚖️
- **Service**: Elastic Load Balancing (ALB)
- **Usage**: Load balancing for frontend service
- **Configuration**: Public-facing for web interface
- **Health Checks**: Configured for all services
- **Files**: `/copilot/frontend/manifest.yml`

### 6. **AWS VPC & Networking** 🌐
- **Service**: Amazon Virtual Private Cloud
- **Usage**: Network isolation and security
- **Components**: 
  - Private subnets for backend services
  - Public subnets for load balancer
  - Security groups for service communication
- **Service Connect**: Enabled for inter-service communication
- **Files**: Copilot environment configurations

### 7. **AWS IAM** 🔐
- **Service**: Identity and Access Management
- **Usage**: 
  - Service roles for ECS tasks
  - Lambda execution roles
  - Bedrock permissions
  - S3 access policies
- **Policies**:
  - S3 read permissions for exercises service
  - Bedrock invocation permissions
  - Lambda execution permissions
- **Files**: `/copilot/exercises/addons/s3-read-policy.yml`, `/infra/iam/`

### 8. **AWS CloudWatch** 📊
- **Service**: Amazon CloudWatch
- **Usage**: 
  - Logging for all services
  - Monitoring and metrics
  - Health checks and alarms
- **Log Groups**: Auto-created by Copilot for each service
- **Files**: Implicit in Copilot configurations

### 9. **AWS Systems Manager** 🔧
- **Service**: AWS Systems Manager (Parameter Store)
- **Usage**: Secrets and configuration management
- **Components**: Environment variables and secrets
- **Files**: Copilot manifest files (commented sections)

---

## 🏗️ **AWS Copilot Architecture**

### **Application**: `fitness-food-app`
```
├── Environments
│   └── prod (Production Environment)
│
├── Services
│   ├── frontend (Load Balanced Web Service)
│   ├── orchestrator (Backend Service) 
│   ├── food (Backend Service)
│   └── exercises (Backend Service)
│
└── Addons
    └── s3-read-policy (CloudFormation Template)
```

---

## 🌍 **Regional Distribution**

### **Primary Region**: `eu-west-3` (Europe - Paris)
- Bedrock Agents & Knowledge Bases
- Lambda Functions
- Main data processing

### **Secondary Region**: `eu-west-1` (Europe - Ireland)  
- ECS Services (via Copilot)
- Application infrastructure
- Load balancers

### **Multi-Region Components**:
- S3 buckets (configured per region)
- IAM roles (global)

---

## 📂 **Data Storage Architecture**

### **S3 Bucket Structure**:
```
grocercyproducts/
├── openfoodfacts/
│   └── food/
│       ├── jsonl/ (RAG data)
│       ├── kb/ (Knowledge Base CSV)
│       ├── focused_food_5000.parquet
│       └── sample_food_5000.json

hackathon-exercises-1760825496/
└── exercises.json
```

---

## 🔗 **Service Communication Flow**

```
Internet → ALB → Frontend (Streamlit)
                     ↓
            Orchestrator Service
                 ↓       ↓
         Food Service  Exercise Service
             ↓             ↓
        Bedrock Agent   S3 Data
             ↓
      Lambda Functions
             ↓
    Knowledge Base (S3)
```

---

## 🛡️ **Security & Access**

### **IAM Roles & Policies**:
- **Task Execution Roles**: For ECS tasks
- **S3 Access Policies**: Read-only for data buckets
- **Bedrock Permissions**: Agent invocation and model access
- **Lambda Permissions**: Cross-service invocation

### **Network Security**:
- **Private Subnets**: Backend services
- **Security Groups**: Service-to-service communication
- **Service Connect**: Encrypted inter-service communication

---

## 💰 **Cost Centers**

### **Primary Cost Drivers**:
1. **Bedrock Model Invocations** (Pay-per-use)
2. **ECS Tasks** (Continuous running)
3. **Lambda Invocations** (Per request)
4. **S3 Storage** (Data storage)
5. **Load Balancer** (Hourly cost)

### **Optimization Opportunities**:
- Auto-scaling for ECS services
- Lambda function optimization
- S3 lifecycle policies
- CloudWatch log retention

---

## 🚀 **Deployment Pipeline**

### **Infrastructure as Code**:
- **Copilot CLI**: Service definitions and deployment
- **CloudFormation**: Underlying infrastructure (auto-generated)
- **Docker**: Container images for all services

### **Deployment Commands**:
```bash
# Deploy infrastructure
copilot env deploy --name prod

# Deploy services
copilot svc deploy --name food --env prod
copilot svc deploy --name exercises --env prod
copilot svc deploy --name orchestrator --env prod
copilot svc deploy --name frontend --env prod
```

---

## 📈 **Architecture Diagram Requirements**

### **Suggested Architecture Diagram Layers**:

1. **User Layer**: Web Browser, Mobile Apps
2. **CDN/Edge Layer**: CloudFront (if implemented)
3. **Load Balancer Layer**: Application Load Balancer
4. **Application Layer**: ECS Services (Frontend, Orchestrator, Food, Exercises)
5. **AI/ML Layer**: Bedrock Agents, Foundation Models, Knowledge Bases
6. **Compute Layer**: Lambda Functions
7. **Data Layer**: S3 Buckets, Parameter Store
8. **Security Layer**: IAM, Security Groups, VPC
9. **Monitoring Layer**: CloudWatch Logs and Metrics

### **Service Dependencies**:
- Frontend → Orchestrator
- Orchestrator → Food + Exercises Services
- Food Service → Bedrock Agent → Lambda → S3
- Exercises Service → S3
- All Services → CloudWatch

---

## 🔧 **Configuration Management**

### **Environment Variables by Service**:
- **Global**: `AWS_REGION`, `AWS_PROFILE`
- **Food Service**: Budget, nutrition weights, S3 buckets
- **Exercises Service**: Exercise bucket, embedding settings
- **Orchestrator**: Service URLs, timeouts, retries

This comprehensive analysis provides all the necessary information to create detailed AWS architecture diagrams showing the complete service topology, data flows, and infrastructure components.