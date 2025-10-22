#!/bin/bash

# Cleanup script for exercises planner service
# Removes temporary files, development artifacts, and unused deployment files
# Keeps only production-ready code and essential data

echo "🧹 Cleaning up exercises planner service..."
echo "============================================"

cd /home/acraf/startup/hackaton_agents/services/exercises_planner

# Files to keep (production essentials):
# - main.py (service entry point)
# - bedrock_agent.py (agent integration)  
# - bedrock_rag.py (RAG fallback)
# - settings.py (configuration)
# - requirements.txt (dependencies)
# - Dockerfile (containerization)
# - agent/util.py (agent utilities)
# - data/exercises.json (exercise database - may be needed for RAG)

# 1. Remove __pycache__ directories (regenerated automatically)
echo "🗑️  Removing Python cache directories..."
find . -type d -name "__pycache__" -exec rm -rf {} + 2>/dev/null || true

# 2. Remove deployment folder (agent is already deployed)
if [ -d "deployment" ]; then
    echo "🗑️  Removing deployment artifacts (agent already deployed)..."
    rm -rf deployment/
fi

# 3. Remove development scripts (embeddings already generated, agent setup complete)
if [ -d "scripts" ]; then
    echo "🗑️  Removing development scripts (setup complete)..."
    rm -rf scripts/
fi

# 4. Remove development data files (knowledge base already uploaded to S3)
echo "🗑️  Removing development data files..."
if [ -f "data/exercises_knowledge_base.md" ]; then
    rm -f data/exercises_knowledge_base.md
fi

if [ -f "exercises_bedrock.jsonl" ]; then
    rm -f exercises_bedrock.jsonl
fi

# 5. Remove empty __init__.py files if not needed
if [ -f "agent/__init__.py" ] && [ ! -s "agent/__init__.py" ]; then
    echo "🗑️  Removing empty __init__.py files..."
    rm -f agent/__init__.py
fi

if [ -f "__init__.py" ] && [ ! -s "__init__.py" ]; then
    rm -f __init__.py
fi

echo ""
echo "✅ Cleanup complete!"
echo ""
echo "📁 Remaining production files:"
find . -type f -name "*.py" -o -name "*.json" -o -name "*.txt" -o -name "Dockerfile" | sort
echo ""
echo "🎯 Production structure optimized!"