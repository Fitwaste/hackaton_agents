#!/bin/bash
# Simplified Bedrock Agent creation with security policies for OpenSearch Serverless

set -e

echo "🚀 Creating Bedrock Agent and Knowledge Base (with security policies)"
echo "====================================================================="

REGION="eu-west-1"
ACCOUNT_ID=$(aws sts get-caller-identity --query Account --output text)
COLLECTION_NAME="exercises-kb-collection"

echo "Account ID: $ACCOUNT_ID"
echo "Region: $REGION"

# Step 1: Create security policies for OpenSearch Serverless
echo ""
echo "🔒 Step 1: Creating security policies..."

# Encryption policy
ENCRYPTION_POLICY='{
  "Rules": [
    {
      "ResourceType": "collection",
      "Resource": ["collection/exercises-kb-collection"]
    }
  ],
  "AWSOwnedKey": true
}'

echo "Creating encryption policy..."
aws opensearchserverless create-security-policy \
    --name "exercises-kb-encryption-policy" \
    --type "encryption" \
    --policy "$ENCRYPTION_POLICY" \
    --region "$REGION" || echo "Policy may already exist"

# Network policy
NETWORK_POLICY='[
  {
    "Rules": [
      {
        "ResourceType": "collection",
        "Resource": ["collection/exercises-kb-collection"]
      },
      {
        "ResourceType": "dashboard",
        "Resource": ["collection/exercises-kb-collection"]
      }
    ],
    "AllowFromPublic": true
  }
]'

echo "Creating network policy..."
aws opensearchserverless create-security-policy \
    --name "exercises-kb-network-policy" \
    --type "network" \
    --policy "$NETWORK_POLICY" \
    --region "$REGION" || echo "Policy may already exist"

# Data access policy  
DATA_ACCESS_POLICY='[
  {
    "Rules": [
      {
        "ResourceType": "index",
        "Resource": ["index/exercises-kb-collection/*"],
        "Permission": [
          "aoss:CreateIndex",
          "aoss:DeleteIndex",
          "aoss:UpdateIndex",
          "aoss:DescribeIndex",
          "aoss:ReadDocument",
          "aoss:WriteDocument"
        ]
      },
      {
        "ResourceType": "collection",
        "Resource": ["collection/exercises-kb-collection"],
        "Permission": ["aoss:CreateCollectionItems"]
      }
    ],
    "Principal": [
      "arn:aws:iam::'$ACCOUNT_ID':role/BedrockExercisesKBRole"
    ]
  }
]'

echo "Creating data access policy..."
aws opensearchserverless create-access-policy \
    --name "exercises-kb-data-policy" \
    --type "data" \
    --policy "$DATA_ACCESS_POLICY" \
    --region "$REGION" || echo "Policy may already exist"

echo "✅ Security policies created/verified"

# Step 2: Create OpenSearch Serverless collection
echo ""
echo "📚 Step 2: Creating OpenSearch Serverless collection..."

if aws opensearchserverless list-collections --region "$REGION" | grep -q "$COLLECTION_NAME"; then
    echo "✅ Collection already exists"
    COLLECTION_ARN=$(aws opensearchserverless list-collections --region "$REGION" --query "collectionSummaries[?name=='$COLLECTION_NAME'].arn" --output text)
else
    COLLECTION_RESULT=$(aws opensearchserverless create-collection \
        --name "$COLLECTION_NAME" \
        --type VECTORSEARCH \
        --region "$REGION")
    
    COLLECTION_ARN=$(echo "$COLLECTION_RESULT" | jq -r '.createCollectionDetail.arn')
    
    echo "⏳ Waiting for collection to be active..."
    sleep 45
fi

echo "Collection ARN: $COLLECTION_ARN"

# Wait for collection to be fully ready
echo "⏳ Ensuring collection is ready..."
sleep 30

# The rest remains the same but let's make it more robust
echo ""
echo "🧠 Step 3: Creating Knowledge Base..."

KB_ROLE_ARN="arn:aws:iam::${ACCOUNT_ID}:role/BedrockExercisesKBRole"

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
    --description "Exercise recommendations knowledge base" \
    --role-arn "$KB_ROLE_ARN" \
    --knowledge-base-configuration "$KB_CONFIG" \
    --storage-configuration "$STORAGE_CONFIG" \
    --region "$REGION")

KB_ID=$(echo "$KB_RESULT" | jq -r '.knowledgeBase.knowledgeBaseId')
echo "✅ Knowledge Base created: $KB_ID"

echo ""
echo "🎉 Knowledge Base Setup Complete!"
echo "================================="
echo ""
echo "Knowledge Base ID: $KB_ID"
echo "Collection ARN: $COLLECTION_ARN"
echo ""
echo "Next: Create Data Source and Agent manually in AWS Console or continue with CLI"
echo ""
echo "To test the Knowledge Base:"
echo "aws bedrock-agent-runtime retrieve \\"
echo "  --knowledge-base-id '$KB_ID' \\"
echo "  --retrieval-query '{\"text\": \"cardio exercises for beginners\"}' \\"
echo "  --region '$REGION'"