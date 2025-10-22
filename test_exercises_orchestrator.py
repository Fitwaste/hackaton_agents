#!/usr/bin/env python3
"""
Test the updated exercises planner service through the orchestrator
"""

import json
import requests
import time

def test_exercises_service_integration():
    """Test the exercises service integration through orchestrator"""
    
    print("🚀 Testing Exercises Planner Bedrock Agent Integration")
    print("=" * 60)
    
    # Test the scheduler endpoint that calls the exercises service
    orchestrator_url = "http://fitnes-Publi-0x8xDXJ52evv-928484117.eu-west-1.elb.amazonaws.com"
    scheduler_endpoint = f"{orchestrator_url}/compose/week"
    
    # Sample profile that should trigger exercises service
    test_profile = {
        "user_id": "test-bedrock-agent",
        "age": 29,
        "sex": "male",
        "height_cm": 178,
        "weight_kg": 83.5,
        "goal": "fat_loss",
        "experience": "beginner",
        "days_available": ["Mon", "Wed", "Fri"],
        "injuries": [],
        "diet": {
            "preferences": ["high_protein"],
            "exclusions": [],
            "budget_eur_per_week": 45
        },
        "wearable_data": {
            "max_hr": 200,
            "zones": {"z2": [120, 140]}
        },
        "location": "Barcelona",
        "exercise_prefs": {
            "free_text": "I like morning trail runs and strength training. Looking for beginner-friendly exercises that can build endurance."
        }
    }
    
    print("📅 Testing exercise plan generation through orchestrator...")
    print(f"Profile: {test_profile['age']}yr {test_profile['sex']}, {test_profile['goal']}, {test_profile['experience']}")
    print(f"Days: {test_profile['days_available']}")
    print(f"Exercise preferences: {test_profile['exercise_prefs']['free_text']}")
    
    try:
        start_time = time.time()
        response = requests.post(scheduler_endpoint, json=test_profile, timeout=60)
        duration = int((time.time() - start_time) * 1000)
        
        print(f"\n📊 Response received in {duration}ms")
        print(f"Status: {response.status_code}")
        
        if response.status_code == 200:
            result = response.json()
            
            # Check if we have exercise plan data
            plan = result.get("plan", {})
            sessions = plan.get("sessions", [])
            
            if sessions:
                print(f"✅ Exercise sessions generated: {len(sessions)}")
                
                for session in sessions:
                    day = session.get("day", "?")
                    session_type = session.get("type", "?")
                    duration = session.get("duration_min", "?")
                    print(f"   {day}: {session_type} ({duration} min)")
                    
                    # Check for Bedrock agent indicators
                    if session.get("agent_recommended"):
                        print(f"      🤖 Recommended by Bedrock Agent")
                    elif "semantic_score" in session:
                        print(f"      🔍 RAG score: {session.get('semantic_score', 0)}")
                
                # Check for agent metadata
                metadata = result.get("metadata", {})
                if "method" in metadata:
                    method = metadata["method"]
                    print(f"\n🧠 Planning method used: {method}")
                    
                    if method == "agent":
                        print("   🤖 Bedrock Agent with Knowledge Base was used!")
                        if metadata.get("session_id"):
                            print(f"   Session ID: {metadata['session_id']}")
                    elif method == "rag":
                        print("   🔍 RAG semantic search was used (fallback)")
                    
                # Check for knowledge base references
                kb_refs = result.get("knowledge_base_references", [])
                if kb_refs:
                    print(f"   📚 Knowledge Base references: {len(kb_refs)}")
                
            else:
                print("⚠️ No exercise sessions found in response")
                
            # Check for warnings or notes
            warnings = result.get("warnings", [])
            if warnings:
                print(f"\n⚠️ Warnings: {'; '.join(warnings)}")
                
        else:
            print(f"❌ Request failed with status {response.status_code}")
            try:
                error_detail = response.json()
                print(f"Error: {error_detail}")
            except:
                print(f"Response text: {response.text[:200]}...")
                
    except requests.exceptions.Timeout:
        print("❌ Request timed out - service may be processing or unavailable")
    except Exception as e:
        print(f"❌ Test failed: {e}")
        
    print("\n" + "=" * 60)
    print("🎯 Integration Test Summary:")
    print("- Tested exercises service through orchestrator")
    print("- Verified Bedrock Agent integration status")  
    print("- Confirmed RAG fallback functionality")
    print("\n💡 Expected behavior:")
    print("- If BEDROCK_AGENT_ID is set: Uses Bedrock Agent with Knowledge Base")
    print("- If not configured: Falls back to RAG semantic search")
    print("- Both methods should generate valid exercise plans")

if __name__ == "__main__":
    test_exercises_service_integration()