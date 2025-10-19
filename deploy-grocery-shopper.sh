#!/bin/bash

# Deployment script for Grocery Shopper Service
# This script helps deploy the grocery shopper to AWS using Copilot

set -e  # Exit on any error

echo "🚀 Deploying Grocery Shopper Service to AWS"
echo "============================================="

# Check if Copilot CLI is installed
if ! command -v copilot &> /dev/null; then
    echo "❌ Copilot CLI not found. Please install it first:"
    echo "   https://aws.github.io/copilot-cli/docs/getting-started/install/"
    exit 1
fi

# Check if AWS CLI is configured
if ! aws sts get-caller-identity &> /dev/null; then
    echo "❌ AWS CLI not configured. Please run 'aws configure' first."
    exit 1
fi

echo "✅ Prerequisites checked"
echo ""

# Get current directory and move to project root
SCRIPT_DIR="$( cd "$( dirname "${BASH_SOURCE[0]}" )" &> /dev/null && pwd )"
PROJECT_ROOT="$(dirname "$SCRIPT_DIR")"
cd "$PROJECT_ROOT"

echo "📂 Working from: $PROJECT_ROOT"
echo ""

# Check if this is the first deployment
if [ ! -f "copilot/.workspace" ]; then
    echo "🏗️  First time setup - Initializing Copilot application..."
    echo ""
    echo "Please provide the following information:"
    read -p "Application name (default: hackaton-agents): " APP_NAME
    APP_NAME=${APP_NAME:-hackaton-agents}
    
    copilot app init "$APP_NAME"
    echo "✅ Application '$APP_NAME' initialized"
fi

# Deploy the environment if it doesn't exist
echo "🌍 Checking environment..."
if ! copilot env ls | grep -q "prod"; then
    echo "🏗️  Deploying production environment..."
    copilot env init --name prod
    copilot env deploy --name prod
    echo "✅ Production environment deployed"
else
    echo "✅ Production environment exists"
fi

echo ""
echo "🔧 Building and deploying grocery shopper service..."

# Build and deploy the food service
copilot svc deploy --name food --env prod

echo ""
echo "🎉 Deployment completed successfully!"
echo ""
echo "📊 Service Information:"
copilot svc show --name food --env prod

echo ""
echo "🌐 Your grocery shopper service should be available at the endpoint shown above."
echo "📋 Available endpoints:"
echo "   GET  /healthz              - Health check"
echo "   GET  /products_catalog     - View products catalog"
echo "   GET  /nutrition_data       - View nutrition data"
echo "   POST /search_products      - Search for products"
echo "   POST /optimize_and_plan    - Optimize meal plan"
echo ""
echo "💡 Tips:"
echo "   - View logs: copilot svc logs --name food --env prod"
echo "   - Update service: Re-run this script"
echo "   - Remove service: copilot svc delete --name food --env prod"
echo ""
echo "🎊 Happy grocery shopping! 🛒"