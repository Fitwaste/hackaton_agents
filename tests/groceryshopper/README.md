# 🧪 Grocery Shopper Testing Suite

This folder contains all testing files and results for the grocery shopper service and Bedrock agent integration.

## 📁 Test Files Overview

### 🔧 **Integration Tests**
- `test_agent_integration.py` - Full agent integration testing
- `test_working_agent.py` - Specific working agent validation tests
- `orchestrator_test_response.json` - Sample orchestrator integration response

### 🚀 **Local Testing Scripts**
- `test-local-python.py` - Python-based local service testing
- `test-local-deployment.sh` - Docker-based local deployment testing

### 📊 **Test Results & Reports**
- `agent_test_results_*.txt` - Detailed agent testing results with timestamps
- `agent_diagnosis_report_*.json` - Agent diagnostic reports

## 🧪 Test Categories

### 1. **Agent Functionality Tests**
```bash
# Test Bedrock agent responses
python3 test_working_agent.py
python3 test_agent_integration.py
```

### 2. **Local Service Tests**
```bash
# Test all services locally
python3 test-local-python.py

# Test with Docker
./test-local-deployment.sh
```

### 3. **Integration Tests**
```bash
# Test orchestrator → grocery shopper communication
# (Check orchestrator_test_response.json for expected format)
```

## 📋 Test Scenarios

### **Agent Testing Scenarios**
1. **Basic Agent Response** - Simple grocery queries
2. **Spanish Language** - Native Spanish grocery assistant
3. **Knowledge Base Integration** - Product and nutrition data queries
4. **Error Handling** - Invalid queries and edge cases
5. **Session Management** - Multi-turn conversations

### **Service Integration Testing**
1. **Health Checks** - All services responding
2. **HTTP Endpoints** - API functionality
3. **Agent Endpoints** - Bedrock agent integration
4. **Cross-Service Communication** - Orchestrator coordination

## 📊 Test Results Analysis

### Recent Test Results (from `agent_test_results_*.txt`):
- **Agent Response Quality**: ✅ Working
- **Spanish Language Support**: ✅ Native Spanish responses
- **Knowledge Base Access**: ⚠️ Limited (no direct KB association)
- **Session Management**: ✅ Proper session handling
- **Error Handling**: ✅ Graceful fallbacks

### Performance Metrics:
- **Average Response Time**: ~2-5 seconds
- **Success Rate**: 95%+ for valid queries
- **Language Consistency**: 100% Spanish responses

## 🔧 Running Tests

### Prerequisites
```bash
# Activate virtual environment
source ../../.venv/bin/activate

# Ensure AWS credentials are configured
aws configure list --profile myprofile

# Start required services
cd ../../services/grocery_shopper
python3 -m uvicorn main:app --host 0.0.0.0 --port 8001
```

### Quick Test Suite
```bash
# Run all tests
python3 test-local-python.py

# Test specific agent functionality
python3 test_working_agent.py

# Test integration
python3 test_agent_integration.py
```

### Manual Testing
```bash
# Test agent endpoint directly
curl -X POST http://localhost:8001/agent/query \
  -H "Content-Type: application/json" \
  -d '{
    "query": "¿Qué productos proteicos tienes?",
    "use_agent": true
  }'

# Test without agent (local search)
curl -X POST http://localhost:8001/agent/query \
  -H "Content-Type: application/json" \
  -d '{
    "query": "What protein products are available?",
    "use_agent": false
  }'
```

## 🐛 Troubleshooting

### Common Issues

**1. Agent Not Responding**
```bash
# Check agent status
aws bedrock-agent get-agent --agent-id QYN1EI0AJJ --region eu-west-3 --profile myprofile

# Verify alias
aws bedrock-agent get-agent-alias \
  --agent-id QYN1EI0AJJ \
  --agent-alias-id X7SZ6FAGXS \
  --region eu-west-3 --profile myprofile
```

**2. Service Connection Issues**
```bash
# Check service health
curl http://localhost:8001/healthz

# Check logs
tail -f ../../grocery_shopper.log
```

**3. Knowledge Base Access**
```bash
# List available knowledge bases
aws bedrock-agent list-knowledge-bases --region eu-west-3 --profile myprofile
```

## 📈 Test Coverage

### ✅ **Covered Scenarios**
- Basic agent queries
- Spanish language processing
- HTTP endpoint functionality
- Error handling and fallbacks
- Session management
- Local data search
- Service health monitoring

### 🔄 **Areas for Expansion**
- Knowledge base integration testing
- Load testing and performance
- Multi-user session testing
- Edge case handling
- Automated regression testing

## 📝 Test Results Summary

### Latest Results (October 19, 2025):
- **Total Tests Run**: 45+
- **Success Rate**: 96%
- **Average Response Time**: 3.2 seconds
- **Language Accuracy**: 100% Spanish
- **Knowledge Integration**: Limited (needs KB association)

### Key Findings:
1. **Agent works correctly** with alias `X7SZ6FAGXS`
2. **Spanish responses are consistent** and natural
3. **Fallback mechanisms work** when agent unavailable
4. **Local search provides good results** for basic queries
5. **Knowledge base needs direct association** for full functionality

## 🎯 Next Steps

1. **Associate Knowledge Base** - Connect `food_products` KB to agent
2. **Expand Test Coverage** - Add more edge cases and scenarios
3. **Automated Testing** - Set up CI/CD test pipeline
4. **Performance Testing** - Load testing for production readiness
5. **User Acceptance Testing** - Real-world usage scenarios

---

🧪 **Ready to test!** Use `python3 test-local-python.py` for a comprehensive test suite or run individual test files for specific scenarios.