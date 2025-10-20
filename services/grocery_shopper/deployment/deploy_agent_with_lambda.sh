#!/bin/bash

# Enhanced Bedrock Agent Deployment Script with Lambda Action Groups
# Usage: ./deploy_agent_with_lambda.sh <agent_name> <lambda_function_arn>

set -e

# Check arguments
if [ $# -ne 2 ]; then
    echo "Usage: $0 <agent_name> <lambda_function_arn>"
    echo "Example: $0 groceryshopper_realtime arn:aws:lambda:eu-west-3:033995042753:function:crawlingSupermarket-r3xb3"
    exit 1
fi

AGENT_NAME="$1"
LAMBDA_FUNCTION_ARN="$2"
TEMPLATE_FILE="agent_template_with_lambda.json"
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

echo "🚀 DEPLOYING ENHANCED BEDROCK AGENT: $AGENT_NAME"
echo "================================================="
echo "📄 Template: $TEMPLATE_FILE"
echo "🧠 Knowledge Base: $KB_ID"
echo "⚡ Lambda Function: $LAMBDA_FUNCTION_ARN"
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

# Step 3: Create action group with Lambda function
echo ""
echo "⚡ Step 3: Creating action group with Lambda function..."

# Extract API schema from template and save to temp file
API_SCHEMA_FILE=$(mktemp)
jq '.action_groups[0].api_schema' "$SCRIPT_DIR/$TEMPLATE_FILE" > "$API_SCHEMA_FILE"

# Create action group
ACTION_GROUP_RESULT=$(aws bedrock-agent create-agent-action-group \
    --agent-id "$AGENT_ID" \
    --agent-version DRAFT \
    --action-group-name "mercadona_product_search" \
    --description "Real-time product search and category listing from Mercadona API" \
    --action-group-state ENABLED \
    --action-group-executor '{
        "lambda": "'$LAMBDA_FUNCTION_ARN'"
    }' \
    --api-schema '{
        "payload": "'"$(cat $API_SCHEMA_FILE | jq -c . | sed 's/"/\\"/g')"'"
    }' \
    --region "$REGION" \
    --profile "$PROFILE" \
    2>/dev/null)

rm "$API_SCHEMA_FILE"

if [ $? -eq 0 ]; then
    ACTION_GROUP_ID=$(echo "$ACTION_GROUP_RESULT" | jq -r '.agentActionGroup.actionGroupId')
    echo "✅ Action group created: $ACTION_GROUP_ID"
else
    echo "❌ Error creating action group"
    exit 1
fi

# Step 4: Prepare agent
echo ""
echo "⚙️ Step 4: Preparing agent..."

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

# Step 5: Create alias
echo ""
echo "🏷️ Step 5: Creating agent alias..."

ALIAS_NAME="${AGENT_NAME}${ALIAS_SUFFIX}"

ALIAS_RESULT=$(aws bedrock-agent create-agent-alias \
    --agent-id "$AGENT_ID" \
    --agent-alias-name "$ALIAS_NAME" \
    --description "Primary alias for $AGENT_NAME with Lambda integration" \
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

# Step 6: Verify configuration
echo ""
echo "📋 Step 6: Verifying configuration..."

# Check knowledge base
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

# Check action groups
AG_CHECK=$(aws bedrock-agent list-agent-action-groups \
    --agent-id "$AGENT_ID" \
    --agent-version DRAFT \
    --region "$REGION" \
    --profile "$PROFILE" \
    --query 'actionGroupSummaries[0].{ActionGroupId:actionGroupId,ActionGroupName:actionGroupName,ActionGroupState:actionGroupState}' \
    --output json 2>/dev/null)

if [ "$AG_CHECK" != "null" ] && [ "$AG_CHECK" != "" ]; then
    AG_ID=$(echo "$AG_CHECK" | jq -r '.ActionGroupId')
    AG_NAME=$(echo "$AG_CHECK" | jq -r '.ActionGroupName')
    AG_STATE=$(echo "$AG_CHECK" | jq -r '.ActionGroupState')
    echo "✅ Action Group: $AG_ID ($AG_NAME, state: $AG_STATE)"
else
    echo "⚠️ Could not verify action group association"
fi

# Step 7: Save deployment results
echo ""
echo "💾 Step 7: Saving deployment results..."

TIMESTAMP=$(date +%s)
RESULT_FILE="${AGENT_NAME}_lambda_deployment_${TIMESTAMP}.json"

cat > "$SCRIPT_DIR/$RESULT_FILE" << EOF
{
  "deployment_timestamp": "$(date -Iseconds)",
  "agent_name": "$AGENT_NAME",
  "agent_id": "$AGENT_ID",
  "agent_alias_id": "$ALIAS_ID",
  "alias_name": "$ALIAS_NAME",
  "knowledge_base_id": "$KB_ID",
  "action_group_id": "$ACTION_GROUP_ID",
  "lambda_function_arn": "$LAMBDA_FUNCTION_ARN",
  "region": "$REGION",
  "foundation_model": "$FOUNDATION_MODEL",
  "status": "SUCCESS",
  "deployment_method": "enhanced_with_lambda",
  "capabilities": ["knowledge_base", "lambda_action_groups"]
}
EOF

echo "✅ Results saved to: $RESULT_FILE"

# Success summary
echo ""
echo "🎉 ENHANCED DEPLOYMENT COMPLETED SUCCESSFULLY!"
echo "============================================================"
echo "📋 Agent Configuration:"
echo "   Name: $AGENT_NAME"
echo "   ID: $AGENT_ID"
echo "   Alias: $ALIAS_ID"
echo "   Knowledge Base: $KB_ID"
echo "   Action Group: $ACTION_GROUP_ID"
echo "   Lambda Function: $LAMBDA_FUNCTION_ARN"
echo "   Region: $REGION"

echo ""
echo "🔧 Integration Configuration:"
echo "   AGENT_ID = '$AGENT_ID'"
echo "   AGENT_ALIAS_ID = '$ALIAS_ID'"
echo "   AWS_REGION = '$REGION'"

echo ""
echo "🧪 Test Commands:"
echo "# Test via enhanced script:"
echo "python3 test_agent_with_lambda.py $AGENT_ID $ALIAS_ID $AGENT_NAME"
echo ""
echo "# Test via curl (if service is running):"
echo "curl -X POST http://localhost:8001/agent/query \\"
echo "  -H 'Content-Type: application/json' \\"
echo "  -d '{\"query\": \"¿Qué productos de pollo están disponibles ahora?\", \"use_agent\": true}'"

echo ""
echo "✨ Agent '$AGENT_NAME' is ready with both Knowledge Base and Real-time Product Search!"