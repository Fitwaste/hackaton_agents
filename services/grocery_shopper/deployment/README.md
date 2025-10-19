# Bedrock Agent Deployment System

This folder contains the essential tools for deploying Bedrock agents with knowledge base support.

## 🎯 Core Files

### Templates
- `agent_template.json` - Base agent configuration template with knowledge base support

### Deployment Scripts
- `deploy_agent.sh` - Main deployment script (parameterized for any agent name)
- `test_agent.py` - Test script for deployed agents (parameterized)

### Utilities
- `save_agent_config.py` - Extract configuration from existing agents
- `README.md` - This documentation
- `AGENT_REPLICATION_GUIDE.md` - Detailed deployment guide

## 🚀 Quick Start

### Deploy a New Agent
```bash
./deploy_agent.sh <agent_name>
```

Example:
```bash
./deploy_agent.sh groceryshopper4
```

### Test an Agent
```bash
python3 test_agent.py <agent_id> <alias_id>
```

Example:
```bash
python3 test_agent.py 5TLQUYTJ2W VLIVT57U28
```

### Save Configuration from Existing Agent
```bash
python3 save_agent_config.py <agent_id> <output_name>
```

## 📋 Deployment Process

1. **Create Agent**: Uses template configuration
2. **Associate Knowledge Base**: Links to food_products KB (JB9WWPQ8BP)
3. **Prepare Agent**: Initiates agent preparation
4. **Create Alias**: Creates primary alias for the agent
5. **Verify**: Tests agent functionality and KB access

## 🔧 Configuration

The system automatically uses:
- **Knowledge Base**: `JB9WWPQ8BP` (food_products)
- **Region**: `eu-west-3`
- **AWS Profile**: `myprofile`
- **Foundation Model**: `anthropic.claude-3-haiku-20240307-v1:0`

## 📊 Success Metrics

All agents deployed with this system include:
- ✅ Full knowledge base integration
- ✅ Spanish language support
- ✅ Nutritional information queries
- ✅ Product recommendations
- ✅ Automated testing verification

## 🧪 Verified Deployments

- ✅ groceryshopper3 (Agent: 5TLQUYTJ2W, Alias: VLIVT57U28)
- ✅ groceryshopper2 (Agent: MHMNFPXCAG, Alias: YRN6BAH2FL)
- ✅ Original (Agent: QYN1EI0AJJ, Alias: X7SZ6FAGXS)