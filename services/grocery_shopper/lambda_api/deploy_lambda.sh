#!/bin/bash

# =============================================================================
# Lambda Deployment Script for Grocery Shopper Agent
# Deploys Lambda function connected to Bedrock Agent BEXGDH6ITA in eu-west-3
# =============================================================================

set -e

# Configuration
REGION="eu-west-3"
FUNCTION_NAME="grocery-shopper-agent-api"
ROLE_NAME="grocery-shopper-lambda-role"
AGENT_ID="BEXGDH6ITA"

# Colors for output
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
RED='\033[0;31m'
BLUE='\033[0;34m'
NC='\033[0m'

echo -e "${BLUE}🚀 Deploying Grocery Shopper Agent Lambda API${NC}"
echo "=============================================="
echo "Region: $REGION"
echo "Function: $FUNCTION_NAME"
echo "Agent ID: $AGENT_ID"
echo "=============================================="

# Create deployment package
echo -e "\n${YELLOW}📦 Creating deployment package...${NC}"

# Create temp directory for package
TEMP_DIR=$(mktemp -d)
echo "Using temp directory: $TEMP_DIR"

# Copy Lambda function
cp lambda_function.py "$TEMP_DIR/"

# Install dependencies if requirements.txt exists
if [ -f requirements.txt ]; then
    echo "Installing Python dependencies..."
    pip install -r requirements.txt -t "$TEMP_DIR/" --quiet
fi

# Create ZIP package
cd "$TEMP_DIR"
zip -r lambda-deployment.zip . > /dev/null
cd -

echo "✅ Package created: $TEMP_DIR/lambda-deployment.zip"

# Create IAM role if it doesn't exist
echo -e "\n${YELLOW}🔐 Setting up IAM role...${NC}"

# Check if role exists
if aws iam get-role --role-name "$ROLE_NAME" --region "$REGION" > /dev/null 2>&1; then
    echo "✅ IAM role $ROLE_NAME already exists"
else
    echo "Creating IAM role $ROLE_NAME..."
    
    # Trust policy for Lambda
    cat > "$TEMP_DIR/trust-policy.json" << EOF
{
    "Version": "2012-10-17",
    "Statement": [
        {
            "Effect": "Allow",
            "Principal": {
                "Service": "lambda.amazonaws.com"
            },
            "Action": "sts:AssumeRole"
        }
    ]
}
EOF

    # Create role
    aws iam create-role \
        --role-name "$ROLE_NAME" \
        --assume-role-policy-document "file://$TEMP_DIR/trust-policy.json" \
        --region "$REGION"
    
    # Attach basic Lambda execution policy
    aws iam attach-role-policy \
        --role-name "$ROLE_NAME" \
        --policy-arn "arn:aws:iam::aws:policy/service-role/AWSLambdaBasicExecutionRole" \
        --region "$REGION"
    
    # Create and attach Bedrock policy
    cat > "$TEMP_DIR/bedrock-policy.json" << EOF
{
    "Version": "2012-10-17",
    "Statement": [
        {
            "Effect": "Allow",
            "Action": [
                "bedrock:InvokeAgent",
                "bedrock:InvokeModel",
                "bedrock:GetAgent",
                "bedrock:ListAgents"
            ],
            "Resource": "*"
        }
    ]
}
EOF

    aws iam create-policy \
        --policy-name "grocery-shopper-bedrock-policy" \
        --policy-document "file://$TEMP_DIR/bedrock-policy.json" \
        --region "$REGION" > /dev/null 2>&1 || echo "Policy might already exist"
    
    # Get account ID
    ACCOUNT_ID=$(aws sts get-caller-identity --query 'Account' --output text)
    
    aws iam attach-role-policy \
        --role-name "$ROLE_NAME" \
        --policy-arn "arn:aws:iam::$ACCOUNT_ID:policy/grocery-shopper-bedrock-policy" \
        --region "$REGION"
    
    echo "✅ IAM role created with Bedrock permissions"
    
    # Wait for role to be ready
    echo "⏳ Waiting for IAM role to be ready..."
    sleep 10
fi

# Get role ARN
ROLE_ARN=$(aws iam get-role --role-name "$ROLE_NAME" --query 'Role.Arn' --output text --region "$REGION")
echo "Role ARN: $ROLE_ARN"

# Deploy or update Lambda function
echo -e "\n${YELLOW}🚀 Deploying Lambda function...${NC}"

if aws lambda get-function --function-name "$FUNCTION_NAME" --region "$REGION" > /dev/null 2>&1; then
    echo "Updating existing Lambda function..."
    aws lambda update-function-code \
        --function-name "$FUNCTION_NAME" \
        --zip-file "fileb://$TEMP_DIR/lambda-deployment.zip" \
        --region "$REGION" > /dev/null
    
    aws lambda update-function-configuration \
        --function-name "$FUNCTION_NAME" \
        --timeout 30 \
        --memory-size 256 \
        --region "$REGION" > /dev/null
        
    echo "✅ Lambda function updated"
else
    echo "Creating new Lambda function..."
    aws lambda create-function \
        --function-name "$FUNCTION_NAME" \
        --runtime python3.11 \
        --role "$ROLE_ARN" \
        --handler lambda_function.lambda_handler \
        --zip-file "fileb://$TEMP_DIR/lambda-deployment.zip" \
        --timeout 30 \
        --memory-size 256 \
        --region "$REGION" > /dev/null
        
    echo "✅ Lambda function created"
fi

# Create API Gateway (HTTP API)
echo -e "\n${YELLOW}🌐 Setting up API Gateway...${NC}"

API_NAME="grocery-shopper-api"

# Check if API exists
API_ID=$(aws apigatewayv2 get-apis --region "$REGION" --query "Items[?Name=='$API_NAME'].ApiId" --output text)

if [ "$API_ID" = "None" ] || [ -z "$API_ID" ]; then
    echo "Creating HTTP API..."
    API_ID=$(aws apigatewayv2 create-api \
        --name "$API_NAME" \
        --protocol-type HTTP \
        --target "arn:aws:lambda:$REGION:$(aws sts get-caller-identity --query 'Account' --output text):function:$FUNCTION_NAME" \
        --region "$REGION" \
        --query 'ApiId' \
        --output text)
    echo "✅ HTTP API created: $API_ID"
else
    echo "✅ HTTP API already exists: $API_ID"
fi

# Add Lambda permission for API Gateway
aws lambda add-permission \
    --function-name "$FUNCTION_NAME" \
    --statement-id "apigateway-invoke" \
    --action "lambda:InvokeFunction" \
    --principal "apigateway.amazonaws.com" \
    --source-arn "arn:aws:execute-api:$REGION:$(aws sts get-caller-identity --query 'Account' --output text):$API_ID/*/*" \
    --region "$REGION" > /dev/null 2>&1 || echo "Permission might already exist"

# Create routes
echo "Setting up API routes..."

# Health check route
aws apigatewayv2 create-route \
    --api-id "$API_ID" \
    --route-key "GET /health" \
    --target "integrations/$(aws apigatewayv2 get-integrations --api-id "$API_ID" --region "$REGION" --query 'Items[0].IntegrationId' --output text)" \
    --region "$REGION" > /dev/null 2>&1 || echo "Health route might already exist"

# Grocery search route
aws apigatewayv2 create-route \
    --api-id "$API_ID" \
    --route-key "POST /grocery/search" \
    --target "integrations/$(aws apigatewayv2 get-integrations --api-id "$API_ID" --region "$REGION" --query 'Items[0].IntegrationId' --output text)" \
    --region "$REGION" > /dev/null 2>&1 || echo "Search route might already exist"

# Chat route
aws apigatewayv2 create-route \
    --api-id "$API_ID" \
    --route-key "POST /grocery/chat" \
    --target "integrations/$(aws apigatewayv2 get-integrations --api-id "$API_ID" --region "$REGION" --query 'Items[0].IntegrationId' --output text)" \
    --region "$REGION" > /dev/null 2>&1 || echo "Chat route might already exist"

# Get API endpoint
API_ENDPOINT=$(aws apigatewayv2 get-api --api-id "$API_ID" --region "$REGION" --query 'ApiEndpoint' --output text)

# Cleanup
rm -rf "$TEMP_DIR"

echo -e "\n${GREEN}🎉 Deployment completed successfully!${NC}"
echo "=============================================="
echo "📍 API Endpoint: $API_ENDPOINT"
echo "🔗 Agent ID: $AGENT_ID"
echo "🌍 Region: $REGION"
echo ""
echo "📋 Available endpoints:"
echo "  GET  $API_ENDPOINT/health"
echo "  POST $API_ENDPOINT/grocery/search"
echo "  POST $API_ENDPOINT/grocery/chat"
echo ""
echo "🧪 Test command:"
echo "curl -X POST $API_ENDPOINT/grocery/search \\"
echo "  -H 'Content-Type: application/json' \\"
echo "  -d '{\"query\": \"Find organic tomatoes under 3 euros\"}'"
echo "=============================================="