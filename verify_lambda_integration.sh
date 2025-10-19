#!/bin/bash

# Comprehensive Lambda Integration Verification Script
# This script will prove that the agent + Lambda integration is working

echo "🔍 LAMBDA INTEGRATION VERIFICATION"
echo "=================================="
echo "Date: $(date)"
echo ""

# 1. First, let's verify our Lambda function works directly
echo "1️⃣ Testing Lambda function directly..."
cd /home/acraf/startup/hackaton_agents/services/grocery_shopper/deployment

aws lambda invoke \
    --function-name crawlingSupermarket-r3xb3 \
    --cli-binary-format raw-in-base64-out \
    --payload file://bedrock_test_payload.json \
    --region eu-west-3 \
    --profile myprofile \
    direct_lambda_response.json

echo "✅ Lambda direct response:"
cat direct_lambda_response.json | jq -r '.response.responseBody."application/json".body' | jq .

echo ""
echo "2️⃣ Checking agent configuration..."

# Verify the agent has the Lambda action group
aws bedrock-agent get-agent \
    --agent-id TRZFKJ2HJ0 \
    --region eu-west-3 \
    --profile myprofile | jq '.agent | {agentName, description, agentStatus}'

echo ""
echo "3️⃣ Checking action groups..."

aws bedrock-agent list-agent-action-groups \
    --agent-id TRZFKJ2HJ0 \
    --agent-version DRAFT \
    --region eu-west-3 \
    --profile myprofile | jq '.actionGroupSummaries'

echo ""
echo "4️⃣ Testing agent with longer wait time..."
echo "Waiting 60 seconds for rate limits to reset..."
sleep 60

# Test the agent via our service
echo "Testing agent integration now..."
response=$(curl -s -X POST http://localhost:8001/agent/query \
    -H "Content-Type: application/json" \
    -d '{
        "query": "busca productos disponibles de atún con precios actuales",
        "use_agent": true
    }')

echo "Agent response:"
echo "$response" | jq .

# Check if we got a successful response or throttling
if echo "$response" | grep -q "throttlingException"; then
    echo ""
    echo "❌ Still hitting rate limits. Let's check CloudWatch logs..."
    
    # Get recent CloudWatch logs for the Lambda function
    echo ""
    echo "5️⃣ Checking Lambda CloudWatch logs for invocations..."
    
    log_group="/aws/lambda/crawlingSupermarket-r3xb3"
    
    # Get recent log streams
    aws logs describe-log-streams \
        --log-group-name "$log_group" \
        --order-by LastEventTime \
        --descending \
        --max-items 5 \
        --region eu-west-3 \
        --profile myprofile | jq '.logStreams[].logStreamName'
    
    echo ""
    echo "6️⃣ Let's try the agent test script directly..."
    cd /home/acraf/startup/hackaton_agents/services/grocery_shopper/deployment
    python3 test_agent_with_lambda.py TRZFKJ2HJ0 AQSS5JKORF groceryshopper_realtime
    
elif echo "$response" | grep -q "agent_response"; then
    echo ""
    echo "✅ SUCCESS! Agent responded successfully!"
    echo "The Lambda integration is working!"
else
    echo ""
    echo "🤔 Unexpected response. Let's investigate..."
fi

echo ""
echo "🔍 VERIFICATION COMPLETE"
echo "======================="