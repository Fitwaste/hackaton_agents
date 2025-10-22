#!/usr/bin/env python3
"""
Test script for the deployed fitness services
Tests: Orchestrator -> Exercises Service -> (Food Service via Lambda)
"""

import requests
import json
import time

# Service URLs
ORCHESTRATOR_URL = "http://fitnes-Publi-0x8xDXJ52evv-928484117.eu-west-1.elb.amazonaws.com"
LAMBDA_API_URL = "https://pqlzqapxo5.execute-api.eu-west-3.amazonaws.com/prod"

def test_orchestrator_health():
    """Test orchestrator health endpoint"""
    print("🏥 Testing Orchestrator Health...")
    try:
        response = requests.get(f"{ORCHESTRATOR_URL}/healthz", timeout=10)
        print(f"✅ Status: {response.status_code}")
        print(f"📄 Response: {response.text}")
        return response.status_code == 200
    except Exception as e:
        print(f"❌ Error: {e}")
        return False

def test_lambda_food_service():
    """Test the Lambda food service directly"""
    print("\n🥗 Testing Lambda Food Service...")
    try:
        # Test health
        health_response = requests.get(f"{LAMBDA_API_URL}/health", timeout=10)
        print(f"✅ Health Status: {health_response.status_code}")
        print(f"📄 Health Response: {health_response.text}")
        
        # Test search
        search_payload = {
            "query": "healthy chicken protein",
            "budget": 50,
            "preferences": ["high_protein"],
            "exclusions": []
        }
        search_response = requests.post(f"{LAMBDA_API_URL}/search", 
                                      json=search_payload, timeout=15)
        print(f"✅ Search Status: {search_response.status_code}")
        if search_response.status_code == 200:
            result = search_response.json()
            print(f"📊 Found {len(result.get('products', []))} products")
        else:
            print(f"❌ Search Error: {search_response.text}")
        
        return health_response.status_code == 200
    except Exception as e:
        print(f"❌ Error: {e}")
        return False

def test_full_orchestrator_pipeline():
    """Test the complete orchestrator pipeline"""
    print("\n🎯 Testing Full Orchestrator Pipeline...")
    
    # Test payload similar to what the frontend sends
    test_payload = {
        "user_id": "test-user-123",
        "age": 29,
        "sex": "male",
        "height_cm": 178,
        "weight_kg": 83.5,
        "goal": "fat_loss",
        "experience": "beginner",
        "days_available": ["Mon", "Wed", "Fri", "Sun"],
        "injuries": ["left_ankle"],
        "diet": {
            "preferences": ["mediterranean", "high_protein"],
            "exclusions": ["nuts"],
            "budget_eur_per_week": 45
        },
        "wearable_data": {
            "max_hr": 200,
            "zones": {"z2": [120, 140]}
        },
        "location": "Barcelona",
        "exercise_prefs": {
            "free_text": "I like trail running on weekdays and 2 strength sessions. Mornings preferred. I also enjoy paddle on weekends."
        }
    }
    
    try:
        print("📤 Sending request to orchestrator...")
        start_time = time.time()
        
        response = requests.post(
            f"{ORCHESTRATOR_URL}/orchestrator/plan",
            json=test_payload,
            timeout=60  # Longer timeout for full pipeline
        )
        
        latency = int((time.time() - start_time) * 1000)
        print(f"⏱️  Response time: {latency}ms")
        print(f"✅ Status: {response.status_code}")
        
        if response.status_code == 200:
            result = response.json()
            
            # Check response structure
            print(f"📊 Plan structure:")
            print(f"   - Has plan: {'plan' in result}")
            print(f"   - Has macros: {'macros' in result}")
            print(f"   - Has basket: {'basket' in result}")
            print(f"   - Has calendar: {'calendar' in result}")
            
            # Check exercise plan
            plan = result.get("plan", {})
            sessions = plan.get("sessions", [])
            print(f"   - Exercise sessions: {len(sessions)}")
            
            # Check RAG sessions (from exercises service)
            rag_sessions = plan.get("rag_sessions", [])
            print(f"   - RAG sessions: {len(rag_sessions)}")
            
            # Check macros
            macros = result.get("macros", {})
            if macros:
                print(f"   - Daily calories: {macros.get('kcal', 'N/A')}")
                print(f"   - Protein: {macros.get('protein_g', 'N/A')}g")
            
            # Check basket
            basket = result.get("basket", {})
            if basket:
                products = basket.get("basket", [])
                cost = basket.get("weekly_cost_eur", 0)
                print(f"   - Basket products: {len(products)}")
                print(f"   - Weekly cost: {cost}€")
            
            # Show warnings if any
            warnings = result.get("warnings", [])
            if warnings:
                print(f"⚠️  Warnings: {warnings}")
            
            # Save full response for inspection
            with open("/tmp/orchestrator_test_response.json", "w") as f:
                json.dump(result, f, indent=2)
            print(f"💾 Full response saved to /tmp/orchestrator_test_response.json")
            
            return True
        else:
            print(f"❌ Error Response: {response.text}")
            return False
            
    except Exception as e:
        print(f"❌ Error: {e}")
        return False

def test_exercises_service_via_port_forward():
    """Test exercises service via port forwarding"""
    print("\n🏋️‍♂️ Testing Exercises Service (via port forward)...")
    print("💡 You can run this manually with:")
    print("   AWS_DEFAULT_REGION=eu-west-1 copilot task run --follow --image public.ecr.aws/aws-copilot/copilot-cli:latest")
    print("   Then in the container: curl exercises.prod.fitness-food-app.local:8002/healthz")

def run_all_tests():
    """Run all tests in sequence"""
    print("🚀 Starting Service Tests...\n")
    
    tests = [
        ("Orchestrator Health", test_orchestrator_health),
        ("Lambda Food Service", test_lambda_food_service), 
        ("Full Pipeline", test_full_orchestrator_pipeline),
    ]
    
    results = {}
    for name, test_func in tests:
        print(f"\n{'='*50}")
        results[name] = test_func()
        time.sleep(1)  # Brief pause between tests
    
    print(f"\n{'='*50}")
    print("📊 TEST SUMMARY:")
    for name, passed in results.items():
        status = "✅ PASS" if passed else "❌ FAIL"
        print(f"   {name}: {status}")
    
    overall = all(results.values())
    print(f"\n🎯 Overall: {'✅ ALL TESTS PASSED' if overall else '❌ SOME TESTS FAILED'}")
    
    return overall

if __name__ == "__main__":
    run_all_tests()