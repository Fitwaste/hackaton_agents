# 🤖 Bedrock Agent Replication Guide

This guide helps anyone replicate the `grocercy_shopper` Bedrock agent and knowledge base setup in a new AWS account or region.

## 📋 Overview

**What you'll get:**
- A Spanish grocery shopping assistant powered by Claude 3 Haiku
- Knowledge base with food products and nutritional information
- Integration with FastAPI application
- Complete working setup matching the original

**Original Agent Details:**
- **Agent ID:** QYN1EI0AJJ
- **Working Alias:** X7SZ6FAGXS (noLambda)
- **Knowledge Base:** food_products (JB9WWPQ8BP)
- **Foundation Model:** anthropic.claude-3-haiku-20240307-v1:0
- **Language:** Spanish grocery assistant

## 🔧 Prerequisites

### 1. AWS Setup
```bash
# Install AWS CLI
curl "https://awscli.amazonaws.com/awscli-exe-linux-x86_64.zip" -o "awscliv2.zip"
unzip awscliv2.zip
sudo ./aws/install

# Configure AWS credentials
aws configure --profile your-profile
```

### 2. Required Permissions
Your AWS user/role needs these permissions:
- `bedrock:*` - Bedrock service access
- `s3:*` - S3 bucket operations
- `iam:*` - IAM role management
- `aoss:*` - OpenSearch Serverless
- `sts:GetCallerIdentity` - Account verification

### 3. Enable Bedrock Models
In AWS Console → Bedrock → Model access:
- Enable `anthropic.claude-3-haiku-20240307-v1:0`
- Enable `amazon.titan-embed-text-v2:0`

## 📁 Required Files

From this repository, you'll need:
```
hackaton_agents/
├── services/grocery_shopper/deployment/            # All deployment files
│   ├── agent_config_template_*.json                # Agent configuration  
│   ├── deploy_from_template.py                     # Deployment script
│   ├── deploy_bedrock_agent.py                     # Legacy deployment script
│   ├── upload_grocery_data.py                      # Data upload script
│   ├── save_agent_config.py                        # Configuration backup script
│   ├── save_config.sh                              # Quick backup script
│   ├── test_template_deployment.sh                 # Test deployment script
│   └── AGENT_REPLICATION_GUIDE.md                  # This guide
├── services/grocery_shopper/                       # Application code
├── services/grocery_shopper/data/exports/          # Sample data
│   ├── focused_food_5000.json
│   └── sample_food_5000.csv
├── copilot/environments/prod/addons/               # Infrastructure
└── requirements.txt                               # Dependencies
```

## 🚀 Step-by-Step Replication

### Step 1: Clone and Setup Environment
```bash
# Clone repository
git clone <your-repo-url>
cd hackaton_agents

# Create virtual environment
python3 -m venv .venv
source .venv/bin/activate

# Install dependencies
pip install -r requirements.txt
```

### Step 2: Prepare Your Data
```bash
# Check available data files
ls -la grocery_shopper/data/exports/

# You should see:
# - focused_food_5000.json (5000 product records)
# - sample_food_5000.csv (nutrition data)
# - rag_*.jsonl (RAG-ready format)
```

### Step 3: Upload Data to S3
```bash
# Upload grocery data to your S3 bucket
python3 services/grocery_shopper/deployment/upload_grocery_data.py \
  --profile your-profile \
  --region your-region \
  --bucket-name your-bucket-name
```

### Step 4: Deploy Bedrock Agent
```bash
# Deploy using the saved configuration
python3 services/grocery_shopper/deployment/deploy_from_template.py \
  --template-file services/grocery_shopper/deployment/agent_config_template_*.json \
  --profile your-profile \
  --region your-region \
  --agent-name "grocercy_shopper_replica"
```

### Step 5: Update Application Configuration
Edit `services/grocery_shopper/main.py`:
```python
# Update these values with your new agent details
AGENT_ID = "YOUR_NEW_AGENT_ID"         # From deployment output
AGENT_ALIAS_ID = "YOUR_NEW_ALIAS_ID"   # From deployment output
AWS_REGION = "your-region"
AWS_PROFILE = "your-profile"
```

### Step 6: Test Your Agent
```bash
# Start the service locally
python3 -m uvicorn services.grocery_shopper.main:app --host 0.0.0.0 --port 8001

# Test the agent
curl -X POST http://localhost:8001/agent/query \
  -H "Content-Type: application/json" \
  -d '{
    "query": "¿Qué productos proteicos tienes disponibles?",
    "use_agent": true
  }'
```

## 📊 Expected Data Structure

### Knowledge Base Data Sources
Your knowledge base should contain:

1. **datamarket_productos** - Spanish supermarket products
   - Location: `s3://your-bucket/spanish_supermarket/kb_spanish/`
   - Format: Markdown files with product information
   - Sample: Product names, prices, categories

2. **openfoodfacts** - Nutritional information
   - Location: `s3://your-bucket/openfoodfacts/food/kb_spanish/`
   - Format: JSONL files with nutrition data
   - Sample: Ingredients, calories, nutrients

### Sample Queries to Test
```bash
# Spanish queries (recommended)
"¿Qué productos saludables tienes?"
"Busco alimentos ricos en proteína"
"¿Tienes información sobre aceite de oliva Hacendado?"

# English queries (should work but responds in Spanish)
"What protein products are available?"
"Find healthy snacks"
"Show me low-calorie options"
```

## 🔍 Troubleshooting

### Common Issues

**1. Agent doesn't respond or gives empty results**
```bash
# Check knowledge base status
aws bedrock-agent list-knowledge-bases --region your-region

# Check data source sync status
aws bedrock-agent list-data-sources \
  --knowledge-base-id YOUR_KB_ID \
  --region your-region
```

**2. Permission errors**
```bash
# Verify your AWS identity
aws sts get-caller-identity --profile your-profile

# Check Bedrock model access
aws bedrock list-foundation-models --region your-region
```

**3. Application can't connect to agent**
```bash
# Test agent directly
aws bedrock-agent-runtime invoke-agent \
  --agent-id YOUR_AGENT_ID \
  --agent-alias-id YOUR_ALIAS_ID \
  --session-id test-session \
  --input-text "¿Qué productos tienes?" \
  --region your-region
```

### Debugging Steps
1. Check CloudWatch logs for Bedrock agent
2. Verify S3 bucket permissions and data
3. Ensure knowledge base indexing completed
4. Test with simple queries first
5. Check application logs for connection issues

## 💰 Cost Considerations

### Estimated Monthly Costs (Light Usage)
- **Claude 3 Haiku:** ~$5-20 (depends on query volume)
- **OpenSearch Serverless:** ~$10-30 (for knowledge base)
- **S3 Storage:** ~$1-5 (for data files)
- **Bedrock Knowledge Base:** ~$5-15 (for embeddings)

**Total: ~$21-70/month** for development/testing

### Cost Optimization Tips
1. Use Claude 3 Haiku (cheapest option)
2. Limit knowledge base data size
3. Monitor usage with CloudWatch
4. Delete test resources when not needed

## 🔧 Customization Options

### Change Foundation Model
In your configuration template:
```json
{
  "agent_config": {
    "foundation_model": "anthropic.claude-3-sonnet-20240229-v1:0"  // More capable but expensive
  }
}
```

### Modify Instructions
Update the `instructions` field to customize behavior:
- Change language (English, French, etc.)
- Modify response style
- Add specific domain knowledge
- Change personality

### Add More Data Sources
1. Upload additional files to S3
2. Create new data sources in knowledge base
3. Sync the data sources
4. Test with relevant queries

## 📞 Support

### Documentation
- `BEDROCK_DEPLOYMENT_GUIDE.md` - Detailed deployment instructions
- `AWS_ARCHITECTURE_ANALYSIS.md` - System architecture overview
- `TESTING_GUIDE.md` - Testing procedures

### Quick Commands
```bash
# Save current configuration
cd services/grocery_shopper/deployment && ./save_config.sh

# Test local deployment
./test-local-python.py

# Deploy complete infrastructure
./deploy_complete_bedrock.sh
```

### Getting Help
1. Check AWS CloudWatch logs
2. Review Bedrock agent console
3. Test individual components
4. Compare with working configuration template

## ✅ Success Checklist

- [ ] AWS CLI configured with correct permissions
- [ ] Bedrock models enabled in target region
- [ ] Data uploaded to S3 bucket
- [ ] Knowledge base created and indexed
- [ ] Agent created with correct configuration
- [ ] Alias created and tested
- [ ] Application configured with new agent details
- [ ] Test queries return expected results
- [ ] Local development environment working

## 🎯 Next Steps

After successful replication:
1. **Customize for your use case** - Modify instructions and data
2. **Scale the data** - Add more product information
3. **Integrate with your app** - Use the grocery shopper service
4. **Monitor and optimize** - Track usage and costs
5. **Version control** - Save configurations for future updates

---

🎉 **Congratulations!** You now have a fully functional replica of the grocery shopping agent. The agent can help users find products, provide nutritional information, and answer questions about grocery items in Spanish.

For questions or issues, refer to the troubleshooting section or check the detailed deployment guides in this repository.