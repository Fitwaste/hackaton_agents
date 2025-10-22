#!/bin/bash
# Complete Bedrock Agent and Knowledge Base creation script

set -e

echo "🚀 Creating Bedrock Agent and Knowledge Base for Exercises Planner"
echo "=================================================================="

REGION="eu-west-1"
ACCOUNT_ID=$(aws sts get-caller-identity --query Account --output text)
KB_ROLE_ARN="arn:aws:iam::${ACCOUNT_ID}:role/BedrockExercisesKBRole"
AGENT_ROLE_ARN="arn:aws:iam::${ACCOUNT_ID}:role/BedrockExercisesAgentRole"

echo "Account ID: $ACCOUNT_ID"
echo "Region: $REGION"

# Step 1: Create OpenSearch Serverless collection
echo ""
echo "📚 Step 1: Creating OpenSearch Serverless collection..."
COLLECTION_NAME="exercises-kb-collection"

# Check if collection already exists
if aws opensearchserverless list-collections --region "$REGION" | grep -q "$COLLECTION_NAME"; then
    echo "✅ Collection $COLLECTION_NAME already exists"
    COLLECTION_ARN=$(aws opensearchserverless list-collections --region "$REGION" --query "collectionSummaries[?name=='$COLLECTION_NAME'].arn" --output text)
else
    echo "Creating collection: $COLLECTION_NAME"
    COLLECTION_RESULT=$(aws opensearchserverless create-collection \
        --name "$COLLECTION_NAME" \
        --type VECTORSEARCH \
        --region "$REGION")
    
    COLLECTION_ARN=$(echo "$COLLECTION_RESULT" | grep -o '"arn":"[^"]*"' | cut -d'"' -f4)
    
    echo "⏳ Waiting for collection to be active..."
    sleep 30
fi

echo "Collection ARN: $COLLECTION_ARN"

# Step 2: Create Knowledge Base
echo ""
echo "🧠 Step 2: Creating Knowledge Base..."

KB_CONFIG='{
  "type": "VECTOR",
  "vectorKnowledgeBaseConfiguration": {
    "embeddingModelArn": "arn:aws:bedrock:'$REGION'::foundation-model/amazon.titan-embed-text-v2:0"
  }
}'

STORAGE_CONFIG='{
  "type": "OPENSEARCH_SERVERLESS",
  "opensearchServerlessConfiguration": {
    "collectionArn": "'$COLLECTION_ARN'",
    "vectorIndexName": "exercises-index",
    "fieldMapping": {
      "vectorField": "embedding",
      "textField": "text",
      "metadataField": "metadata"
    }
  }
}'

KB_RESULT=$(aws bedrock-agent create-knowledge-base \
    --name "exercises-knowledge-base" \
    --description "Exercise recommendations knowledge base for personalized fitness planning" \
    --role-arn "$KB_ROLE_ARN" \
    --knowledge-base-configuration "$KB_CONFIG" \
    --storage-configuration "$STORAGE_CONFIG" \
    --region "$REGION")

KB_ID=$(echo "$KB_RESULT" | grep -o '"knowledgeBaseId":"[^"]*"' | cut -d'"' -f4)
echo "✅ Knowledge Base created with ID: $KB_ID"

# Step 3: Create Data Source
echo ""
echo "📄 Step 3: Creating Data Source..."

DS_CONFIG='{
  "type": "S3",
  "s3Configuration": {
    "bucketArn": "arn:aws:s3:::hackathon-exercises-1760825496",
    "inclusionPrefixes": ["knowledge-base/"]
  }
}'

DS_RESULT=$(aws bedrock-agent create-data-source \
    --knowledge-base-id "$KB_ID" \
    --name "exercises-s3-source" \
    --description "S3 data source with exercise documentation and data" \
    --data-source-configuration "$DS_CONFIG" \
    --region "$REGION")

DS_ID=$(echo "$DS_RESULT" | grep -o '"dataSourceId":"[^"]*"' | cut -d'"' -f4)
echo "✅ Data Source created with ID: $DS_ID"

# Step 4: Start ingestion job
echo ""
echo "🔄 Step 4: Starting data ingestion..."

INGESTION_RESULT=$(aws bedrock-agent start-ingestion-job \
    --knowledge-base-id "$KB_ID" \
    --data-source-id "$DS_ID" \
    --region "$REGION")

INGESTION_JOB_ID=$(echo "$INGESTION_RESULT" | grep -o '"ingestionJobId":"[^"]*"' | cut -d'"' -f4)
echo "✅ Ingestion job started: $INGESTION_JOB_ID"

echo "⏳ Waiting for ingestion to complete (this may take a few minutes)..."
sleep 60

# Check ingestion status
INGESTION_STATUS=$(aws bedrock-agent get-ingestion-job \
    --knowledge-base-id "$KB_ID" \
    --data-source-id "$DS_ID" \
    --ingestion-job-id "$INGESTION_JOB_ID" \
    --region "$REGION" \
    --query "ingestionJob.status" \
    --output text)

echo "Ingestion status: $INGESTION_STATUS"

# Step 5: Create Bedrock Agent
echo ""
echo "🤖 Step 5: Creating Bedrock Agent..."

AGENT_INSTRUCTION="You are an expert fitness coach that provides personalized exercise recommendations. Use the knowledge base to find appropriate exercises based on user preferences, experience level, goals, and any limitations. Always consider safety and provide clear, actionable advice. When providing recommendations:

1. Consider the user's experience level (beginner, intermediate, advanced)
2. Match exercises to their stated goals (fat loss, muscle gain, endurance, etc.)
3. Respect any injuries or limitations mentioned
4. Provide variety in exercise modalities when possible
5. Give specific details about duration, intensity, and progression
6. Always prioritize safety and proper form

Format your responses with clear exercise names, descriptions, and practical guidance."

AGENT_RESULT=$(aws bedrock-agent create-agent \
    --agent-name "exercises-planner-agent" \
    --description "AI agent for personalized exercise recommendations with knowledge base" \
    --foundation-model "anthropic.claude-3-haiku-20240307-v1:0" \
    --instruction "$AGENT_INSTRUCTION" \
    --agent-resource-role-arn "$AGENT_ROLE_ARN" \
    --region "$REGION")

AGENT_ID=$(echo "$AGENT_RESULT" | grep -o '"agentId":"[^"]*"' | cut -d'"' -f4)
echo "✅ Bedrock Agent created with ID: $AGENT_ID"

# Step 6: Associate Knowledge Base with Agent
echo ""
echo "🔗 Step 6: Associating Knowledge Base with Agent..."

ASSOCIATION_RESULT=$(aws bedrock-agent associate-agent-knowledge-base \
    --agent-id "$AGENT_ID" \
    --agent-version "DRAFT" \
    --knowledge-base-id "$KB_ID" \
    --description "Exercise recommendations knowledge base" \
    --knowledge-base-state "ENABLED" \
    --region "$REGION")

echo "✅ Knowledge Base associated with Agent"

# Step 7: Prepare and create agent alias
echo ""
echo "📝 Step 7: Preparing Agent..."

echo "⏳ Preparing agent (this may take a moment)..."
aws bedrock-agent prepare-agent \
    --agent-id "$AGENT_ID" \
    --region "$REGION" > /dev/null

sleep 10

# Create agent alias
echo "🏷️ Creating Agent Alias..."
ALIAS_RESULT=$(aws bedrock-agent create-agent-alias \
    --agent-id "$AGENT_ID" \
    --agent-alias-name "exercises-planner-live" \
    --description "Live alias for exercises planner agent" \
    --region "$REGION")

ALIAS_ID=$(echo "$ALIAS_RESULT" | grep -o '"agentAliasId":"[^"]*"' | cut -d'"' -f4)
echo "✅ Agent Alias created with ID: $ALIAS_ID"

# Final output
echo ""
echo "🎉 Setup Complete!"
echo "=================="
echo ""
echo "📋 Configuration Details:"
echo "Knowledge Base ID: $KB_ID"
echo "Data Source ID: $DS_ID"  
echo "Agent ID: $AGENT_ID"
echo "Agent Alias ID: $ALIAS_ID"
echo "Collection ARN: $COLLECTION_ARN"
echo ""
echo "🔧 Environment Variables to set:"
echo "export BEDROCK_AGENT_ID='$AGENT_ID'"
echo "export BEDROCK_AGENT_ALIAS_ID='$ALIAS_ID'"
echo "export KNOWLEDGE_BASE_ID='$KB_ID'"
echo "export USE_BEDROCK_AGENT='true'"
echo ""
echo "⚡ Test the agent:"
echo "aws bedrock-agent-runtime invoke-agent \\"
echo "  --agent-id '$AGENT_ID' \\"
echo "  --agent-alias-id '$ALIAS_ID' \\"
echo "  --session-id 'test-session' \\"
echo "  --input-text 'I need beginner cardio exercises for fat loss' \\"
echo "  --region '$REGION'"