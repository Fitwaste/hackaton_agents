#!/usr/bin/env python3
"""
Test the Exercises Service RAG System
Tests Bedrock + S3 integration specifically for exercises planning
"""

import requests
import json
import time

# We'll test through the orchestrator since exercises service is internal
ORCHESTRATOR_URL = "http://fitnes-Publi-0x8xDXJ52evv-928484117.eu-west-1.elb.amazonaws.com"

def test_exercises_rag_via_orchestrator():
    """Test the RAG system by sending exercise-focused requests"""
    print("🏋️‍♂️ Testing Exercises RAG System via Orchestrator...")
    
    # Test payload in correct scheduler format to trigger RAG functionality
    test_payload = {
        "profile": {
            "user_id": "rag-test-user",
            "age": 29,
            "sex": "male", 
            "height_cm": 178,
            "weight_kg": 83.5,
            "goal": "fat_loss",
            "days_available": ["Mon", "Wed", "Fri", "Sun"],
            "injuries": ["left_ankle"],
            "diet": {
                "preferences": ["mediterranean"],
                "exclusions": [],
                "budget_eur_per_week": 45
            },
            "location": "Barcelona"
        },
        "preferences": {
            "free_text": "I love trail running in the mornings, especially on technical terrain. I also want to focus on strength training with compound movements like squats and deadlifts. I prefer bodyweight exercises when possible and enjoy swimming for recovery. Avoid high-impact jumping due to ankle issues.",
            "morning_or_evening": "morning",
            "likes": ["mediterranean"],
            "strength_sessions": 2,
            "cardio_sessions": 2,
            "other_sessions": 1
        },
        "macros_base": {
            "kcal": 2200,
            "protein_g": 165,
            "carbs_g": 220,
            "fat_g": 73
        },
        "sessions": [],
        "food": {}
    }
    
    try:
        print("📤 Sending RAG test request...")
        print(f"🎯 Exercise preferences: {test_payload['exercise_prefs']['free_text']}")
        
        start_time = time.time()
        response = requests.post(
            f"{ORCHESTRATOR_URL}/compose/week",
            json=test_payload,
            timeout=60
        )
        latency = int((time.time() - start_time) * 1000)
        
        print(f"⏱️  Response time: {latency}ms")
        print(f"✅ Status: {response.status_code}")
        
        if response.status_code == 200:
            result = response.json()
            
            # Check if RAG sessions were generated
            plan = result.get("plan", {})
            rag_sessions = plan.get("rag_sessions", [])
            
            print(f"\n📊 RAG Analysis Results:")
            print(f"   - RAG sessions found: {len(rag_sessions)}")
            
            if rag_sessions:
                print(f"   ✅ RAG system is working!")
                print(f"\n🎯 RAG Recommendations:")
                for i, session in enumerate(rag_sessions, 1):
                    name = session.get('name', 'Unknown')
                    day = session.get('day', 'Unknown')
                    duration = session.get('duration_min', 'Unknown')
                    modality = session.get('modality', 'Unknown')
                    intensity = session.get('intensity', 'Unknown')
                    
                    print(f"   {i}. {day}: {name}")
                    print(f"      📋 Modality: {modality}")
                    print(f"      ⏱️  Duration: {duration} min")
                    print(f"      🔥 Intensity: {intensity}")
                
                # Check for RAG notes
                rag_notes = plan.get("rag_notes", [])
                if rag_notes:
                    print(f"\n📝 RAG Notes:")
                    for note in rag_notes:
                        print(f"   • {note}")
                
                print(f"\n✅ SUCCESS: RAG system processed preferences and returned {len(rag_sessions)} matched exercises!")
                return True
            else:
                print(f"   ⚠️  No RAG sessions found - check if exercises service is processing RAG requests")
                
                # Check if regular plan exists
                sessions = plan.get("sessions", [])
                print(f"   - Regular sessions found: {len(sessions)}")
                
                if sessions:
                    print(f"   ℹ️  Orchestrator is working but may not be calling exercises RAG service")
                else:
                    print(f"   ❌ No exercise plan generated at all")
                
                return False
        else:
            print(f"❌ Error Response ({response.status_code}): {response.text}")
            return False
            
    except Exception as e:
        print(f"❌ Error: {e}")
        return False

def test_specific_rag_queries():
    """Test with different specific exercise preferences to verify RAG matching"""
    print(f"\n🧪 Testing Specific RAG Queries...")
    
    test_cases = [
        {
            "name": "Swimming Focus",
            "prefs": "I love swimming and want to focus on pool workouts. I prefer technique sessions and some endurance swimming.",
            "expected_keywords": ["swim", "pool", "technique", "endurance"]
        },
        {
            "name": "Strength Focus", 
            "prefs": "I want to build strength with powerlifting movements - squats, deadlifts, bench press. I prefer heavy compound lifts.",
            "expected_keywords": ["strength", "squat", "deadlift", "powerlifting"]
        },
        {
            "name": "Outdoor Activities",
            "prefs": "I love outdoor activities like hiking, trail running, and climbing. I prefer nature-based workouts.",
            "expected_keywords": ["trail", "hiking", "climbing", "outdoor"]
        }
    ]
    
    for test_case in test_cases:
        print(f"\n🔍 Testing: {test_case['name']}")
        print(f"📋 Preferences: {test_case['prefs']}")
        
        payload = {
            "profile": {
                "user_id": f"rag-test-{test_case['name'].lower().replace(' ', '-')}",
                "age": 30,
                "sex": "female",
                "height_cm": 165,
                "weight_kg": 60,
                "goal": "maintain", 
                "days_available": ["Mon", "Wed", "Fri"],
                "injuries": [],
                "diet": {"preferences": [], "exclusions": [], "budget_eur_per_week": 40},
                "location": "Barcelona"
            },
            "preferences": {
                "free_text": test_case['prefs'],
                "morning_or_evening": "none",
                "likes": [],
                "strength_sessions": 2,
                "cardio_sessions": 2,
                "other_sessions": 1
            },
            "macros_base": {
                "kcal": 1800,
                "protein_g": 120,
                "carbs_g": 180,
                "fat_g": 60
            },
            "sessions": [],
            "food": {}
        }
        
        try:
            response = requests.post(f"{ORCHESTRATOR_URL}/compose/week", json=payload, timeout=60)
            
            if response.status_code == 200:
                result = response.json()
                rag_sessions = result.get("plan", {}).get("rag_sessions", [])
                
                if rag_sessions:
                    print(f"   ✅ Found {len(rag_sessions)} RAG sessions")
                    
                    # Check if expected keywords appear in recommendations
                    found_keywords = []
                    for session in rag_sessions:
                        session_text = f"{session.get('name', '')} {session.get('modality', '')}".lower()
                        for keyword in test_case['expected_keywords']:
                            if keyword.lower() in session_text:
                                found_keywords.append(keyword)
                    
                    if found_keywords:
                        print(f"   🎯 Matched keywords: {found_keywords}")
                        print(f"   ✅ RAG system correctly matched preferences!")
                    else:
                        print(f"   ⚠️  Expected keywords not found in results")
                        print(f"   📋 Got sessions: {[s.get('name') for s in rag_sessions]}")
                else:
                    print(f"   ❌ No RAG sessions returned")
            else:
                print(f"   ❌ Request failed: {response.status_code}")
                
        except Exception as e:
            print(f"   ❌ Error: {e}")
        
        time.sleep(1)  # Brief pause between tests

def check_service_logs():
    """Show how to check the actual service logs for debugging"""
    print(f"\n📋 To check exercises service logs for debugging:")
    print(f"   AWS_DEFAULT_REGION=eu-west-1 copilot svc logs --name exercises --env prod --since 10m")
    print(f"\n🔍 Look for these log patterns:")
    print(f"   ✅ 'RAG ready: X exercises, Y embeddings' - RAG system initialized")
    print(f"   🔍 'Semantic search query:' - RAG queries being processed")
    print(f"   📊 'Found X similar exercises' - RAG search results")
    print(f"   ⚠️  'Error' messages - Any issues with S3 or Bedrock")

if __name__ == "__main__":
    print("🚀 Testing Exercises RAG System...")
    print("🎯 This will verify Bedrock + S3 integration through exercise preferences")
    print("="*60)
    
    # Run main RAG test
    success = test_exercises_rag_via_orchestrator()
    
    if success:
        print(f"\n🎉 PRIMARY TEST PASSED - RAG system is working!")
        
        # Run additional specific tests
        test_specific_rag_queries()
    else:
        print(f"\n❌ PRIMARY TEST FAILED")
        print(f"💡 Troubleshooting steps:")
        print(f"   1. Check if exercises service is running")
        print(f"   2. Verify S3 bucket access permissions")
        print(f"   3. Check Bedrock embedding model access")
        print(f"   4. Review service logs for errors")
    
    # Always show how to check logs
    check_service_logs()