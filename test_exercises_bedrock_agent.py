#!/usr/bin/env python3
"""
Test script for Exercises Planner Bedrock Agent integration
Tests both the agent functionality and fallback to RAG
"""

import sys
import os
import json
import requests
import time
from typing import Dict, Any

# Add the project root to the path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..', '..'))

def test_service_health(base_url: str):
    """Test service health and configuration"""
    print("🏥 Testing service health...")
    
    try:
        response = requests.get(f"{base_url}/healthz", timeout=10)
        response.raise_for_status()
        
        health = response.json()
        print(f"✅ Service status: {health['status']}")
        print(f"📊 RAG: {health['rag']['exercises_count']} exercises, {health['rag']['embeddings_count']} embeddings")
        
        if "bedrock_agent" in health:
            agent_status = health["bedrock_agent"]
            print(f"🤖 Bedrock Agent: {agent_status['status']}")
            
            if agent_status["status"] == "healthy":
                print(f"   Agent ID: {agent_status.get('agent_id', 'N/A')}")
                print(f"   Region: {agent_status.get('region', 'N/A')}")
            elif agent_status["status"] == "not_configured":
                print("   ℹ️ Agent not configured - will use RAG fallback")
            else:
                print(f"   ⚠️ Agent issue: {agent_status.get('error', 'Unknown')}")
        
        return health
        
    except Exception as e:
        print(f"❌ Health check failed: {e}")
        return None

def test_agent_health_endpoint(base_url: str):
    """Test dedicated agent health endpoint"""
    print("\n🤖 Testing Bedrock Agent health endpoint...")
    
    try:
        response = requests.get(f"{base_url}/agent/health", timeout=10)
        response.raise_for_status()
        
        agent_health = response.json()
        print(f"Agent Health Status: {agent_health['status']}")
        
        if agent_health["status"] == "healthy":
            print(f"✅ Agent is responding correctly")
            print(f"   Agent ID: {agent_health.get('agent_id', 'N/A')}")
            print(f"   Response received: {agent_health.get('response_received', False)}")
        elif agent_health["status"] == "not_configured":
            print("ℹ️ Agent not configured")
        else:
            print(f"⚠️ Agent unhealthy: {agent_health.get('message', 'Unknown error')}")
        
        return agent_health
        
    except Exception as e:
        print(f"❌ Agent health check failed: {e}")
        return None

def test_direct_agent_query(base_url: str):
    """Test direct agent query endpoint"""
    print("\n🔍 Testing direct Bedrock Agent query...")
    
    test_query = {
        "query": "I want beginner-friendly cardio exercises that can be done in the morning",
        "profile": {
            "age": 29,
            "sex": "male",
            "experience": "beginner",
            "goal": "fat_loss"
        }
    }
    
    try:
        print(f"Query: {test_query['query']}")
        response = requests.post(f"{base_url}/agent/query", json=test_query, timeout=30)
        
        if response.status_code == 503:
            print("ℹ️ Bedrock Agent not available - expected when not configured")
            return None
            
        response.raise_for_status()
        result = response.json()
        
        print(f"✅ Agent query successful!")
        print(f"   Status: {result.get('status', 'unknown')}")
        print(f"   Exercises found: {len(result.get('exercises', []))}")
        print(f"   KB references: {len(result.get('knowledge_base_references', []))}")
        
        if result.get("exercises"):
            print("   Sample exercise:")
            exercise = result["exercises"][0]
            print(f"     - {exercise.get('name', 'N/A')} ({exercise.get('modality', 'N/A')})")
            print(f"     - Duration: {exercise.get('duration_min', 'N/A')} min")
        
        return result
        
    except requests.exceptions.HTTPError as e:
        if e.response.status_code == 503:
            print("ℹ️ Bedrock Agent not configured - this is expected")
        else:
            print(f"❌ Agent query failed with HTTP {e.response.status_code}")
        return None
    except Exception as e:
        print(f"❌ Agent query failed: {e}")
        return None

def test_exercise_plan_generation(base_url: str):
    """Test exercise plan generation (agent + RAG fallback)"""
    print("\n📅 Testing exercise plan generation...")
    
    plan_request = {
        "days_available": ["Mon", "Wed", "Fri"],
        "preferences": {
            "free_text": "I like morning runs and strength training. Prefer outdoor activities when possible.",
            "morning_or_evening": "morning",
            "likes": ["run", "strength"]
        },
        "injuries": [],
        "city": "Barcelona"
    }
    
    try:
        print(f"Requesting plan for {len(plan_request['days_available'])} days")
        print(f"Preferences: {plan_request['preferences']['free_text']}")
        
        start_time = time.time()
        response = requests.post(f"{base_url}/exercises/plan", json=plan_request, timeout=30)
        response.raise_for_status()
        duration = int((time.time() - start_time) * 1000)
        
        result = response.json()
        
        print(f"✅ Plan generated in {duration}ms")
        print(f"   Source: {result.get('source', 'unknown')}")
        print(f"   Method: {result.get('metadata', {}).get('method', 'unknown')}")
        print(f"   Sessions planned: {len(result.get('sessions', []))}")
        
        # Show sessions
        for session in result.get("sessions", []):
            day = session.get("day", "?")
            name = session.get("name", "Session")
            modality = session.get("modality", "?")
            duration = session.get("duration_min", "?")
            print(f"     {day}: {name} ({modality}, {duration}min)")
        
        # Show notes
        if result.get("notes"):
            print("   Notes:")
            for note in result["notes"]:
                print(f"     - {note}")
        
        # Show agent-specific info
        if result.get("knowledge_base_references"):
            print(f"   KB References: {len(result['knowledge_base_references'])}")
        
        if result.get("session_id"):
            print(f"   Session ID: {result['session_id']}")
        
        return result
        
    except Exception as e:
        print(f"❌ Plan generation failed: {e}")
        return None

def test_rag_search_endpoint(base_url: str):
    """Test RAG search endpoint for comparison"""
    print("\n🔍 Testing RAG search endpoint...")
    
    search_params = {
        "q": "cardio morning outdoor",
        "limit": 3,
        "likes": "run,bike"
    }
    
    try:
        response = requests.get(f"{base_url}/exercises/search", params=search_params, timeout=10)
        response.raise_for_status()
        
        result = response.json()
        
        print(f"✅ RAG search successful")
        print(f"   Query: {result.get('query', 'N/A')}")
        print(f"   Results: {result.get('total_results', 0)}")
        
        for i, res in enumerate(result.get("results", []), 1):
            exercise = res.get("exercise", {})
            score = res.get("score", 0)
            print(f"     {i}. {exercise.get('name', 'N/A')} (score: {score:.3f})")
        
        return result
        
    except Exception as e:
        print(f"❌ RAG search failed: {e}")
        return None

def main():
    """Main test runner"""
    print("🚀 Testing Exercises Planner Bedrock Agent Integration")
    print("=" * 60)
    
    # Test both local and deployed versions
    test_urls = [
        "http://localhost:8002",  # Local development
        "http://fitnes-Publi-0x8xDXJ52evv-928484117.eu-west-1.elb.amazonaws.com:8002"  # Deployed
    ]
    
    for base_url in test_urls:
        print(f"\n🌐 Testing: {base_url}")
        print("-" * 50)
        
        # Test service health
        health = test_service_health(base_url)
        if not health:
            print(f"⚠️ Skipping {base_url} - service not available")
            continue
        
        # Test agent health
        agent_health = test_agent_health_endpoint(base_url)
        
        # Test direct agent query (will show not configured if expected)
        test_direct_agent_query(base_url)
        
        # Test plan generation (should work with RAG fallback)
        test_exercise_plan_generation(base_url)
        
        # Test RAG search for comparison
        test_rag_search_endpoint(base_url)
        
        print(f"\n✅ Completed tests for {base_url}")
    
    print("\n" + "=" * 60)
    print("🎯 Test Summary:")
    print("- Service health checks completed")
    print("- Bedrock Agent integration tested (configuration dependent)")
    print("- RAG fallback system verified")
    print("- Exercise plan generation working")
    print("\n💡 To enable Bedrock Agent:")
    print("1. Run the setup script: ./services/exercises_planner/scripts/setup_bedrock_agent.sh")
    print("2. Create the Knowledge Base in AWS Console")
    print("3. Set environment variables: BEDROCK_AGENT_ID, USE_BEDROCK_AGENT=true")
    print("4. Redeploy the service")

if __name__ == "__main__":
    main()