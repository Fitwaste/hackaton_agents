# 🚀 Grocery Shopper Lambda API

## 📋 Overview
Lambda function that exposes your Bedrock Agent `BEXGDH6ITA` as an HTTP API in eu-west-3, allowing cross-region access from your friend's services in eu-west-1.

## 🏗️ Architecture

```
Friend's Services (eu-west-1)
    ↓ HTTP API calls
API Gateway (eu-west-3)
    ↓ Event triggers
Lambda Function (eu-west-3)
    ↓ AWS SDK calls
Bedrock Agent BEXGDH6ITA (eu-west-3)
    ↓ Local access
Knowledge Base + S3 + ETL (eu-west-3)
```

## 📁 Files

- **`lambda_function.py`** - Main Lambda handler with agent integration
- **`deploy_lambda.sh`** - Automated deployment script
- **`test_lambda.py`** - API testing script
- **`requirements.txt`** - Python dependencies
- **`README.md`** - This documentation

## 🚀 Deployment

### Prerequisites
- AWS CLI configured with appropriate permissions
- Python 3.11 environment
- Bedrock Agent `BEXGDH6ITA` exists and is prepared

### Deploy the Lambda
```bash
cd services/grocery_shopper/lambda_api
chmod +x deploy_lambda.sh
./deploy_lambda.sh
```

This will:
1. ✅ Create IAM role with Bedrock permissions
2. ✅ Package and deploy Lambda function
3. ✅ Set up HTTP API Gateway with routes
4. ✅ Configure Lambda permissions
5. ✅ Return API endpoint URL

## 🔗 API Endpoints

### Health Check
```bash
GET https://your-api-id.execute-api.eu-west-3.amazonaws.com/health
```

**Response:**
```json
{
  "status": "healthy",
  "agent_id": "BEXGDH6ITA"
}
```

### Grocery Search
```bash
POST https://your-api-id.execute-api.eu-west-3.amazonaws.com/grocery/search
Content-Type: application/json

{
  "query": "Find organic tomatoes under 3 euros",
  "session_id": "optional-session-id"
}
```

**Response:**
```json
{
  "query": "Find organic tomatoes under 3 euros",
  "session_id": "session-123",
  "response": "Based on your request for organic tomatoes under 3 euros...",
  "agent_id": "BEXGDH6ITA"
}
```

### Grocery Chat
```bash
POST https://your-api-id.execute-api.eu-west-3.amazonaws.com/grocery/chat
Content-Type: application/json

{
  "message": "¿Qué productos de pollo me recomiendas?",
  "session_id": "optional-session-id"
}
```

## 🧪 Testing

After deployment, test the API:

```bash
# Get the API endpoint from deployment output, then:
python test_lambda.py https://your-api-id.execute-api.eu-west-3.amazonaws.com
```

## 🔌 Integration Example

Your friend's services in eu-west-1 can integrate like this:

```python
import requests

# Search for products
response = requests.post(
    'https://your-api-id.execute-api.eu-west-3.amazonaws.com/grocery/search',
    json={
        'query': 'organic vegetables under 5 euros',
        'session_id': 'user-123-session'
    }
)

if response.status_code == 200:
    data = response.json()
    print(f"Agent response: {data['response']}")
else:
    print(f"Error: {response.json()}")
```

## 📊 Performance Characteristics

- **🚀 Cold Start**: ~2-3 seconds (first request)
- **⚡ Warm Requests**: ~200-500ms
- **🌐 Cross-Region Latency**: +50-100ms from eu-west-1
- **💰 Cost**: Pay-per-request (very cost-effective)
- **📈 Scaling**: Automatic (up to 1000 concurrent executions)

## 🛡️ Security Features

- **IAM Role**: Minimal permissions (Bedrock + CloudWatch only)
- **CORS**: Enabled for cross-origin requests
- **API Gateway**: Built-in DDoS protection and throttling
- **Encryption**: All data encrypted in transit and at rest

## 🔧 Troubleshooting

### Common Issues

1. **Agent not found**: Verify `BEXGDH6ITA` exists and is prepared
2. **Permission denied**: Check IAM role has Bedrock permissions
3. **Timeout**: Increase Lambda timeout in deployment script
4. **Cold starts**: Consider provisioned concurrency for production

### Logs
```bash
# View Lambda logs
aws logs tail /aws/lambda/grocery-shopper-agent-api --region eu-west-3

# View API Gateway logs (if enabled)
aws logs tail API-Gateway-Execution-Logs_your-api-id/prod --region eu-west-3
```

## 🔄 Updates

To update the Lambda function:
```bash
# Modify lambda_function.py, then:
./deploy_lambda.sh
```

The script will update the existing function without recreating infrastructure.

---

## 🎯 Summary

This Lambda API provides a simple, scalable, and cost-effective way to expose your grocery shopper agent to external services across AWS regions. Perfect for enabling your friend's services in eu-west-1 to access your agent capabilities in eu-west-3!