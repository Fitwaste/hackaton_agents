#!/bin/bash

# Grocery Shopper Test Runner
# Run all tests for the grocery shopper service

echo "🧪 Grocery Shopper Test Suite"
echo "=============================="
echo ""

# Set working directory to project root
PROJECT_ROOT="/home/acraf/startup/hackaton_agents"
cd "$PROJECT_ROOT"

echo "📍 Project Root: $PROJECT_ROOT"
echo "🔧 Tests Location: tests/groceryshopper/"
echo ""

# Check if virtual environment exists
if [ ! -d ".venv" ]; then
    echo "❌ Virtual environment not found!"
    echo "💡 Please create it first: python3 -m venv .venv && source .venv/bin/activate && pip install -r requirements.txt"
    exit 1
fi

echo "✅ Virtual environment found"
echo ""

# Function to run a test and capture result
run_test() {
    local test_name="$1"
    local test_file="$2"
    local description="$3"
    
    echo "🧪 Running: $test_name"
    echo "   Description: $description"
    echo "   File: $test_file"
    
    if [ -f "tests/groceryshopper/$test_file" ]; then
        cd tests/groceryshopper
        if ./"$test_file"; then
            echo "   ✅ PASSED"
        else
            echo "   ❌ FAILED"
        fi
        cd "$PROJECT_ROOT"
    else
        echo "   ⚠️  File not found: $test_file"
    fi
    echo ""
}

# Test Menu
echo "🎯 Available Tests:"
echo "1. Local Python Testing (test-local-python.py)"
echo "2. Working Agent Test (test_working_agent.py)"
echo "3. Agent Integration Test (test_agent_integration.py)"
echo "4. Local Deployment Test (test-local-deployment.sh)"
echo "5. Run All Tests"
echo ""

read -p "Select test to run (1-5): " choice

case $choice in
    1)
        run_test "Local Python Testing" "test-local-python.py" "Comprehensive local service testing"
        ;;
    2)
        run_test "Working Agent Test" "test_working_agent.py" "Bedrock agent functionality validation"
        ;;
    3)
        run_test "Agent Integration Test" "test_agent_integration.py" "Full agent integration testing"
        ;;
    4)
        run_test "Local Deployment Test" "test-local-deployment.sh" "Docker-based deployment testing"
        ;;
    5)
        echo "🚀 Running All Tests..."
        echo ""
        run_test "Local Python Testing" "test-local-python.py" "Comprehensive local service testing"
        run_test "Working Agent Test" "test_working_agent.py" "Bedrock agent functionality validation"
        run_test "Agent Integration Test" "test_agent_integration.py" "Full agent integration testing"
        run_test "Local Deployment Test" "test-local-deployment.sh" "Docker-based deployment testing"
        echo "🏁 All tests completed!"
        ;;
    *)
        echo "❌ Invalid choice"
        echo "💡 Usage: $0"
        echo "   Then select option 1-5"
        exit 1
        ;;
esac

echo ""
echo "📊 Test Results Summary:"
echo "   Check test output above for detailed results"
echo "   📁 Test files location: tests/groceryshopper/"
echo "   📋 Test results: agent_test_results_*.txt"
echo ""
echo "✨ Testing completed!"