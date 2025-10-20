#!/bin/bash

# Script para testear el build localmente antes de desplegar

set -e

echo "🐳 Building Docker image..."
docker build -t scheduler-agent:test .

echo "✅ Build successful!"

echo "🧪 Running container locally..."
docker run -d \
  --name scheduler-test \
  -p 8003:8003 \
  -e AWS_REGION=eu-west-1 \
  -e USE_BEDROCK_AGENT=false \
  scheduler-agent:test

echo "⏳ Waiting for container to start..."
sleep 5

echo "🔍 Testing health endpoint..."
curl http://localhost:8003/scheduler/healthz

echo ""
echo "✅ Container is running!"
echo "📝 Logs: docker logs scheduler-test"
echo "🛑 Stop: docker stop scheduler-test && docker rm scheduler-test"