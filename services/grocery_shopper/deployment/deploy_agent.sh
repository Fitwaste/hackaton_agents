#!/bin/bash

# Parameterized Bedrock Agent Deployment Script
# Usage: ./deploy_agent.sh <agent_name>

set -e

# Check arguments
if [ $# -ne 1 ]; then
    echo "Usage: $0 <agent_name>"
    echo "Example: $0 groceryshopper4"
    exit 1
fi

AGENT_NAME="$1"
TEMPLATE_FILE="agent_template.json"
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

# Load configuration from template
if [ ! -f "$SCRIPT_DIR/$TEMPLATE_FILE" ]; then
    echo "❌ Template file not found: $TEMPLATE_FILE"
    exit 1
fi

# Extract configuration
REGION=$(jq -r '.deployment_config.region' "$SCRIPT_DIR/$TEMPLATE_FILE")
PROFILE=$(jq -r '.deployment_config.aws_profile' "$SCRIPT_DIR/$TEMPLATE_FILE")
KB_ID=$(jq -r '.knowledge_base.knowledge_base_id' "$SCRIPT_DIR/$TEMPLATE_FILE")
DESCRIPTION=$(jq -r '.agent_config.description' "$SCRIPT_DIR/$TEMPLATE_FILE")
FOUNDATION_MODEL=$(jq -r '.agent_config.foundation_model' "$SCRIPT_DIR/$TEMPLATE_FILE")
INSTRUCTIONS=$(jq -r '.agent_config.instructions' "$SCRIPT_DIR/$TEMPLATE_FILE")
ROLE_ARN=$(jq -r '.agent_config.role_arn' "$SCRIPT_DIR/$TEMPLATE_FILE")
IDLE_TTL=$(jq -r '.agent_config.idle_session_ttl_in_seconds' "$SCRIPT_DIR/$TEMPLATE_FILE")
ALIAS_SUFFIX=$(jq -r '.deployment_config.alias_suffix' "$SCRIPT_DIR/$TEMPLATE_FILE")
KB_DESCRIPTION=$(jq -r '.knowledge_base.description' "$SCRIPT_DIR/$TEMPLATE_FILE")

echo "🚀 DEPLOYING BEDROCK AGENT: $AGENT_NAME"
echo "================================================="
echo "📄 Template: $TEMPLATE_FILE"
echo "🧠 Knowledge Base: $KB_ID"
echo "🌍 Region: $REGION"
echo "👤 Profile: $PROFILE"
echo ""

# Step 1: Create agent
echo "🔨 Step 1: Creating agent '$AGENT_NAME'..."

# Create temporary file for instructions
INSTRUCTIONS_FILE=$(mktemp)
echo "$INSTRUCTIONS" > "$INSTRUCTIONS_FILE"

CREATE_RESULT=$(aws bedrock-agent create-agent \
    --agent-name "$AGENT_NAME" \
    --description "$DESCRIPTION" \
    --foundation-model "$FOUNDATION_MODEL" \
    --instruction file://"$INSTRUCTIONS_FILE" \
    --agent-resource-role-arn "$ROLE_ARN" \
    --idle-session-ttl-in-seconds "$IDLE_TTL" \
    --region "$REGION" \
    --profile "$PROFILE" \
    2>/dev/null)

rm "$INSTRUCTIONS_FILE"

if [ $? -ne 0 ]; then
    echo "❌ Error creating agent"
    exit 1
fi

AGENT_ID=$(echo "$CREATE_RESULT" | jq -r '.agent.agentId')
echo "✅ Agent created: $AGENT_ID"

# Step 2: Associate knowledge base
echo ""
echo "🧠 Step 2: Associating knowledge base..."

aws bedrock-agent associate-agent-knowledge-base \
    --agent-id "$AGENT_ID" \
    --agent-version DRAFT \
    --knowledge-base-id "$KB_ID" \
    --description "$KB_DESCRIPTION" \
    --knowledge-base-state ENABLED \
    --region "$REGION" \
    --profile "$PROFILE" \
    --output json > /dev/null

if [ $? -eq 0 ]; then
    echo "✅ Knowledge base $KB_ID associated"
else
    echo "❌ Error associating knowledge base"
    exit 1
fi

# Step 3: Prepare agent
echo ""
echo "⚙️ Step 3: Preparing agent..."

aws bedrock-agent prepare-agent \
    --agent-id "$AGENT_ID" \
    --region "$REGION" \
    --profile "$PROFILE" \
    --output json > /dev/null

if [ $? -eq 0 ]; then
    echo "✅ Agent preparation initiated"
else
    echo "❌ Error preparing agent"
    exit 1
fi

# Wait for preparation
echo "⏳ Waiting for agent preparation..."
MAX_ATTEMPTS=30

for ((i=1; i<=MAX_ATTEMPTS; i++)); do
    STATUS=$(aws bedrock-agent get-agent \
        --agent-id "$AGENT_ID" \
        --region "$REGION" \
        --profile "$PROFILE" \
        --query 'agent.agentStatus' \
        --output text 2>/dev/null)
    
    echo "   Status: $STATUS (attempt $i/$MAX_ATTEMPTS)"
    
    if [ "$STATUS" = "PREPARED" ]; then
        echo "✅ Agent prepared successfully!"
        break
    elif [ "$STATUS" = "FAILED" ]; then
        echo "❌ Agent preparation failed!"
        exit 1
    fi
    
    sleep 10
done

if [ "$STATUS" != "PREPARED" ]; then
    echo "❌ Timeout waiting for agent preparation"
    exit 1
fi

# Step 4: Create alias
echo ""
echo "🏷️ Step 4: Creating agent alias..."

ALIAS_NAME="${AGENT_NAME}${ALIAS_SUFFIX}"

ALIAS_RESULT=$(aws bedrock-agent create-agent-alias \
    --agent-id "$AGENT_ID" \
    --agent-alias-name "$ALIAS_NAME" \
    --description "Primary alias for $AGENT_NAME" \
    --region "$REGION" \
    --profile "$PROFILE" \
    2>/dev/null)

if [ $? -ne 0 ]; then
    echo "❌ Error creating alias"
    exit 1
fi

ALIAS_ID=$(echo "$ALIAS_RESULT" | jq -r '.agentAlias.agentAliasId')
echo "✅ Alias created: $ALIAS_ID"

# Wait for alias preparation
echo "⏳ Waiting for alias preparation..."
sleep 5

ALIAS_STATUS=$(aws bedrock-agent get-agent-alias \
    --agent-id "$AGENT_ID" \
    --agent-alias-id "$ALIAS_ID" \
    --region "$REGION" \
    --profile "$PROFILE" \
    --query 'agentAlias.agentAliasStatus' \
    --output text 2>/dev/null)

echo "   Alias status: $ALIAS_STATUS"

# Step 5: Verify knowledge base
echo ""
echo "📋 Step 5: Verifying configuration..."

KB_CHECK=$(aws bedrock-agent list-agent-knowledge-bases \
    --agent-id "$AGENT_ID" \
    --agent-version DRAFT \
    --region "$REGION" \
    --profile "$PROFILE" \
    --query 'agentKnowledgeBaseSummaries[0].{KnowledgeBaseId:knowledgeBaseId,State:knowledgeBaseState}' \
    --output json 2>/dev/null)

if [ "$KB_CHECK" != "null" ] && [ "$KB_CHECK" != "" ]; then
    KB_VERIFIED=$(echo "$KB_CHECK" | jq -r '.KnowledgeBaseId')
    KB_STATE=$(echo "$KB_CHECK" | jq -r '.State')
    echo "✅ Knowledge Base: $KB_VERIFIED (state: $KB_STATE)"
else
    echo "⚠️ Could not verify knowledge base association"
fi

# Step 6: Save deployment results
echo ""
echo "💾 Step 6: Saving deployment results..."

TIMESTAMP=$(date +%s)
RESULT_FILE="${AGENT_NAME}_deployment_${TIMESTAMP}.json"

cat > "$SCRIPT_DIR/$RESULT_FILE" << EOF
{
  "deployment_timestamp": "$(date -Iseconds)",
  "agent_name": "$AGENT_NAME",
  "agent_id": "$AGENT_ID",
  "agent_alias_id": "$ALIAS_ID",
  "alias_name": "$ALIAS_NAME",
  "knowledge_base_id": "$KB_ID",
  "region": "$REGION",
  "foundation_model": "$FOUNDATION_MODEL",
  "status": "SUCCESS",
  "deployment_method": "parameterized_script"
}
EOF

echo "✅ Results saved to: $RESULT_FILE"

# Success summary
echo ""
echo "🎉 DEPLOYMENT COMPLETED SUCCESSFULLY!"
echo "================================================="
echo "📋 Agent Configuration:"
echo "   Name: $AGENT_NAME"
echo "   ID: $AGENT_ID"
echo "   Alias: $ALIAS_ID"
echo "   Knowledge Base: $KB_ID"
echo "   Region: $REGION"

echo ""
echo "🔧 Integration Configuration:"
echo "   AGENT_ID = '$AGENT_ID'"
echo "   AGENT_ALIAS_ID = '$ALIAS_ID'"
echo "   AWS_REGION = '$REGION'"

echo ""
echo "🧪 Test Commands:"
echo "# Test via script:"
echo "python3 test_agent.py $AGENT_ID $ALIAS_ID"
echo ""
echo "# Test via curl (if service is running):"
echo "curl -X POST http://localhost:8001/agent/query \\"
echo "  -H 'Content-Type: application/json' \\"
echo "  -d '{\"query\": \"¿Qué alimentos tienen proteína?\", \"use_agent\": true}'"

echo ""
echo "✨ Agent '$AGENT_NAME' is ready for use!"