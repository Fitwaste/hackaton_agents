#!/bin/bash

# Simplified Exercises Agent Deployment using existing OpenSearch collection
# Usage: ./create_exercises_agent_simple.sh exercises_planner_v2

set -e

AGENT_NAME="${1:-exercises_planner_v2}"
REGION="eu-west-1"
ACCOUNT_ID="033995042753"
COLLECTION_ARN="arn:aws:aoss:eu-west-1:033995042753:collection/0codsh31d56ylatihpp8"
KB_ROLE_ARN="arn:aws:iam::033995042753:role/BedrockExercisesKBRole"
AGENT_ROLE_ARN="arn:aws:iam::033995042753:role/BedrockExercisesAgentRole"
S3_BUCKET="hackathon-exercises-1760825496"
S3_PREFIX="knowledge-base/"

echo "🏋️‍♂️ Creating Exercises Bedrock Agent: $AGENT_NAME"
echo "=================================================="
echo "Using existing OpenSearch collection: $COLLECTION_ARN"

# Step 1: Create Knowledge Base
echo ""
echo "🧠 Step 1: Creating Knowledge Base..."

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
    "vectorIndexName": "exercises-index-'$(date +%s)'",
    "fieldMapping": {
      "vectorField": "embedding",
      "textField": "text",
      "metadataField": "metadata"
    }
  }
}'

KB_RESULT=$(aws bedrock-agent create-knowledge-base \
    --name "exercises-kb-$(date +%s)" \
    --description "Exercise recommendations knowledge base with safety guidelines and progressions" \
    --role-arn "$KB_ROLE_ARN" \
    --knowledge-base-configuration "$KB_CONFIG" \
    --storage-configuration "$STORAGE_CONFIG" \
    --region "$REGION")

KB_ID=$(echo "$KB_RESULT" | jq -r '.knowledgeBase.knowledgeBaseId')
echo "✅ Knowledge Base created: $KB_ID"

# Step 2: Create Data Source  
echo ""
echo "📄 Step 2: Creating S3 Data Source..."

DS_CONFIG='{
  "type": "S3",
  "s3Configuration": {
    "bucketArn": "arn:aws:s3:::'$S3_BUCKET'",
    "inclusionPrefixes": ["'$S3_PREFIX'"]
  }
}'

DS_RESULT=$(aws bedrock-agent create-data-source \
    --knowledge-base-id "$KB_ID" \
    --name "exercises-s3-source" \
    --description "S3 data source with exercise documentation" \
    --data-source-configuration "$DS_CONFIG" \
    --region "$REGION")

DS_ID=$(echo "$DS_RESULT" | jq -r '.dataSource.dataSourceId')
echo "✅ Data Source created: $DS_ID"

# Step 3: Start ingestion
echo ""
echo "🔄 Step 3: Starting data ingestion..."

INGESTION_RESULT=$(aws bedrock-agent start-ingestion-job \
    --knowledge-base-id "$KB_ID" \
    --data-source-id "$DS_ID" \
    --region "$REGION")

INGESTION_JOB_ID=$(echo "$INGESTION_RESULT" | jq -r '.ingestionJob.ingestionJobId')
echo "✅ Ingestion job started: $INGESTION_JOB_ID"

echo "⏳ Waiting for ingestion to complete..."
sleep 45

# Check ingestion status
INGESTION_STATUS=$(aws bedrock-agent get-ingestion-job \
    --knowledge-base-id "$KB_ID" \
    --data-source-id "$DS_ID" \
    --ingestion-job-id "$INGESTION_JOB_ID" \
    --region "$REGION" \
    --query "ingestionJob.status" \
    --output text)

echo "   Ingestion status: $INGESTION_STATUS"

# Step 4: Create Agent
echo ""
echo "🤖 Step 4: Creating Bedrock Agent..."

INSTRUCTIONS="You are an expert fitness coach with access to a comprehensive Knowledge Base of exercises, safety guidelines, and training progressions.

Provide personalized, safe, and effective exercise recommendations based on:
- User's experience level (beginner, intermediate, advanced)
- Fitness goals (fat loss, muscle gain, endurance, strength)
- Available equipment and environment preferences  
- Any injuries, limitations, or health considerations
- Available training days and time preferences

Always prioritize safety, provide proper progressions, and explain the reasoning behind your recommendations. Search the knowledge base for appropriate exercises and include specific details about form, duration, and modifications."

# Create temporary instructions file
INSTRUCTIONS_FILE=$(mktemp)
echo "$INSTRUCTIONS" > "$INSTRUCTIONS_FILE"

CREATE_RESULT=$(aws bedrock-agent create-agent \
    --agent-name "$AGENT_NAME" \
    --description "Expert fitness coach for personalized exercise recommendations" \
    --foundation-model "anthropic.claude-3-haiku-20240307-v1:0" \
    --instruction file://"$INSTRUCTIONS_FILE" \
    --agent-resource-role-arn "$AGENT_ROLE_ARN" \
    --idle-session-ttl-in-seconds 600 \
    --region "$REGION")

rm "$INSTRUCTIONS_FILE"

AGENT_ID=$(echo "$CREATE_RESULT" | jq -r '.agent.agentId')
echo "✅ Agent created: $AGENT_ID"

# Step 5: Associate Knowledge Base
echo ""
echo "🔗 Step 5: Associating Knowledge Base with Agent..."

aws bedrock-agent associate-agent-knowledge-base \
    --agent-id "$AGENT_ID" \
    --agent-version DRAFT \
    --knowledge-base-id "$KB_ID" \
    --description "Exercise recommendations knowledge base" \
    --knowledge-base-state ENABLED \
    --region "$REGION" --output json > /dev/null

echo "✅ Knowledge Base associated"

# Step 6: Prepare Agent
echo ""
echo "⚙️ Step 6: Preparing Agent..."

aws bedrock-agent prepare-agent \
    --agent-id "$AGENT_ID" \
    --region "$REGION" --output json > /dev/null

echo "⏳ Waiting for agent preparation..."
sleep 20

# Step 7: Create Alias
echo ""
echo "🏷️ Step 7: Creating Agent Alias..."

ALIAS_RESULT=$(aws bedrock-agent create-agent-alias \
    --agent-id "$AGENT_ID" \
    --agent-alias-name "${AGENT_NAME}_primary" \
    --description "Primary alias for exercises agent" \
    --region "$REGION")

ALIAS_ID=$(echo "$ALIAS_RESULT" | jq -r '.agentAlias.agentAliasId')
echo "✅ Agent Alias created: $ALIAS_ID"

# Save results
TIMESTAMP=$(date +%s)
RESULT_FILE="${AGENT_NAME}_deployment_${TIMESTAMP}.json"

cat > "$RESULT_FILE" << EOF
{
  "deployment_timestamp": "$(date -Iseconds)",
  "agent_name": "$AGENT_NAME",
  "agent_id": "$AGENT_ID",
  "agent_alias_id": "$ALIAS_ID",
  "knowledge_base_id": "$KB_ID",
  "data_source_id": "$DS_ID", 
  "ingestion_job_id": "$INGESTION_JOB_ID",
  "region": "$REGION",
  "status": "SUCCESS"
}
EOF

echo ""
echo "🎉 DEPLOYMENT COMPLETED!"
echo "========================"
echo "Agent ID: $AGENT_ID"
echo "Alias ID: $ALIAS_ID" 
echo "Knowledge Base: $KB_ID"
echo ""
echo "🔧 Environment Variables:"
echo "export BEDROCK_AGENT_ID='$AGENT_ID'"
echo "export BEDROCK_AGENT_ALIAS_ID='$ALIAS_ID'"
echo "export KNOWLEDGE_BASE_ID='$KB_ID'"
echo "export USE_BEDROCK_AGENT='true'"
echo ""
echo "🧪 Test Command:"
echo "python3 test_exercises_agent.py $AGENT_ID $ALIAS_ID $AGENT_NAME"
echo ""
echo "Results saved to: $RESULT_FILE"