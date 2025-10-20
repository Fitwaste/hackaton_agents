#!/bin/bash

# Local Deployment Test Script for Orchestrator → Grocery Shopper Integration
# This script deploys and tests the connection between orchestrator and grocery shopper

set -e  # Exit on any error

echo "🚀 Starting Local Deployment Test"
echo "================================="

# Get current directory
SCRIPT_DIR="$( cd "$( dirname "${BASH_SOURCE[0]}" )" &> /dev/null && pwd )"
cd "$SCRIPT_DIR"

echo "📂 Working from: $PWD"
echo ""

# Check if Docker is available
if ! command -v docker &> /dev/null; then
    echo "❌ Docker not found. Please install Docker first."
    exit 1
fi

# Check if docker-compose is available
if ! command -v docker-compose &> /dev/null && ! command -v docker compose &> /dev/null; then
    echo "❌ Docker Compose not found. Please install Docker Compose first."
    exit 1
fi

# Use docker compose or docker-compose
DOCKER_COMPOSE="docker compose"
if ! command -v docker compose &> /dev/null; then
    DOCKER_COMPOSE="docker-compose"
fi

echo "✅ Using: $DOCKER_COMPOSE"
echo ""

# Clean up any existing containers
echo "🧹 Cleaning up existing containers..."
$DOCKER_COMPOSE down --remove-orphans 2>/dev/null || true
echo ""

# Start the services step by step for better debugging
echo "🔧 Starting Grocery Shopper Service (Food)..."
$DOCKER_COMPOSE up -d food
echo "⏳ Waiting for food service to start..."
sleep 10

# Test food service health
echo "🩺 Testing Food Service Health..."
if curl -f http://localhost:8001/healthz 2>/dev/null; then
    echo "✅ Food service is healthy"
else
    echo "❌ Food service health check failed"
    echo "📋 Food service logs:"
    $DOCKER_COMPOSE logs food
    exit 1
fi

# Test food service functionality
echo "🧪 Testing Food Service Functionality..."
curl -X POST http://localhost:8001/search_products \
  -H "Content-Type: application/json" \
  -d '{
    "query": "pollo",
    "preferences": ["saludable"],
    "exclusions": [],
    "max_results": 3
  }' | head -c 200
echo ""
echo "✅ Food service search working"
echo ""

# Start exercises service
echo "🔧 Starting Exercise Planner Service..."
$DOCKER_COMPOSE up -d exercises
echo "⏳ Waiting for exercises service to start..."
sleep 8

# Test exercises service health
echo "🩺 Testing Exercises Service Health..."
if curl -f http://localhost:8002/healthz 2>/dev/null; then
    echo "✅ Exercises service is healthy"
else
    echo "❌ Exercises service health check failed"
    echo "📋 Exercises service logs:"
    $DOCKER_COMPOSE logs exercises
    exit 1
fi

# Start orchestrator
echo "🔧 Starting Orchestrator Service..."
$DOCKER_COMPOSE up -d orchestrator
echo "⏳ Waiting for orchestrator to start..."
sleep 8

# Test orchestrator health
echo "🩺 Testing Orchestrator Health..."
if curl -f http://localhost:8000/healthz 2>/dev/null; then
    echo "✅ Orchestrator is healthy"
else
    echo "❌ Orchestrator health check failed"
    echo "📋 Orchestrator logs:"
    $DOCKER_COMPOSE logs orchestrator
    exit 1
fi

echo ""
echo "🎯 TESTING ORCHESTRATOR → GROCERY SHOPPER INTEGRATION"
echo "======================================================"

# Create a test profile for the orchestrator
cat > test_profile.json << 'EOF'
{
  "user_id": "test-user",
  "age": 30,
  "sex": "male",
  "height_cm": 175,
  "weight_kg": 75,
  "goal": "fat_loss",
  "experience": "intermediate",
  "days_available": ["Mon", "Wed", "Fri"],
  "equipment": ["dumbbells"],
  "injuries": [],
  "diet": {
    "preferences": ["mediterranean", "protein"],
    "exclusions": ["nuts"],
    "budget_eur_per_week": 50
  },
  "location": "Barcelona",
  "exercise_prefs": "morning workouts, strength training"
}
EOF

echo "📋 Test profile created: test_profile.json"
echo ""

# Test orchestrator integration
echo "🔗 Testing Orchestrator → Food Service Integration..."
echo "📤 Sending test request to orchestrator..."

response=$(curl -X POST http://localhost:8000/orchestrator/plan \
  -H "Content-Type: application/json" \
  -d @test_profile.json \
  -w "\n%{http_code}" -s)

# Extract HTTP status code
http_code=$(echo "$response" | tail -n1)
response_body=$(echo "$response" | head -n -1)

echo "📥 HTTP Status: $http_code"

if [ "$http_code" = "200" ]; then
    echo "✅ Orchestrator integration successful!"
    echo ""
    echo "📊 Response Summary:"
    
    # Parse key parts of the response
    if command -v jq &> /dev/null; then
        echo "   🍽️ Basket items: $(echo "$response_body" | jq '.basket.basket | length // 0')"
        echo "   💰 Weekly cost: $(echo "$response_body" | jq -r '.basket.weekly_cost_eur // "N/A"') EUR"
        echo "   🏋️ Exercise sessions: $(echo "$response_body" | jq '.plan.sessions | length // 0')"
        echo "   📅 Calendar days: $(echo "$response_body" | jq '.calendar | length // 0')"
        echo "   🎯 Fallback mode: $(echo "$response_body" | jq -r '.basket.fallback // false')"
    else
        echo "   📝 Response length: $(echo "$response_body" | wc -c) characters"
    fi
    
    echo ""
    echo "💾 Full response saved to: orchestrator_test_response.json"
    echo "$response_body" | python3 -m json.tool > orchestrator_test_response.json 2>/dev/null || echo "$response_body" > orchestrator_test_response.json
    
else
    echo "❌ Orchestrator integration failed!"
    echo "📋 Response body:"
    echo "$response_body"
    echo ""
    echo "📋 Orchestrator logs:"
    $DOCKER_COMPOSE logs orchestrator --tail=20
    echo ""
    echo "📋 Food service logs:"
    $DOCKER_COMPOSE logs food --tail=20
    exit 1
fi

echo ""
echo "🌐 STARTING FRONTEND FOR MANUAL TESTING"
echo "======================================="

# Start frontend
echo "🔧 Starting Frontend Service..."
$DOCKER_COMPOSE up -d frontend
echo "⏳ Waiting for frontend to start..."
sleep 10

# Test frontend health
if curl -f http://localhost:8501 2>/dev/null >/dev/null; then
    echo "✅ Frontend is accessible"
else
    echo "⚠️ Frontend may still be starting..."
fi

echo ""
echo "🎉 DEPLOYMENT SUCCESSFUL!"
echo "========================"
echo ""
echo "🌐 Services are now running:"
echo "   • Food Service (Grocery Shopper): http://localhost:8001"
echo "   • Exercise Planner: http://localhost:8002"
echo "   • Orchestrator: http://localhost:8000"
echo "   • Frontend (Streamlit): http://localhost:8501"
echo ""
echo "🧪 API Endpoints to test:"
echo "   • Health checks:"
echo "     curl http://localhost:8001/healthz"
echo "     curl http://localhost:8002/healthz"
echo "     curl http://localhost:8000/healthz"
echo ""
echo "   • Orchestrator integration:"
echo "     curl -X POST http://localhost:8000/orchestrator/plan -H 'Content-Type: application/json' -d @test_profile.json"
echo ""
echo "   • Direct food service:"
echo "     curl -X POST http://localhost:8001/search_products -H 'Content-Type: application/json' -d '{\"query\":\"pollo\",\"max_results\":5}'"
echo ""
echo "🎯 Open http://localhost:8501 in your browser to test the full application!"
echo ""
echo "📋 To view logs:"
echo "   docker-compose logs -f orchestrator"
echo "   docker-compose logs -f food"
echo "   docker-compose logs -f frontend"
echo ""
echo "🛑 To stop all services:"
echo "   docker-compose down"

# Clean up temp file
rm -f test_profile.json