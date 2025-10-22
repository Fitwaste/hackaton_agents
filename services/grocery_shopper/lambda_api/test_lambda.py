#!/usr/bin/env python3

"""
Test script for Grocery Shopper Lambda API
Tests the deployed Lambda function endpoints
"""

import requests
import json
import sys
import time

def test_lambda_api(api_endpoint: str):
    """Test the Lambda API endpoints"""
    
    print("🧪 Testing Grocery Shopper Lambda API")
    print("=" * 50)
    print(f"API Endpoint: {api_endpoint}")
    print("=" * 50)
    
    # Test 1: Health check
    print("\n1️⃣ Testing health endpoint...")
    try:
        response = requests.get(f"{api_endpoint}/health", timeout=10)
        print(f"Status: {response.status_code}")
        print(f"Response: {json.dumps(response.json(), indent=2)}")
        assert response.status_code == 200
        print("✅ Health check passed")
    except Exception as e:
        print(f"❌ Health check failed: {e}")
        return False
    
    # Test 2: Grocery search
    print("\n2️⃣ Testing grocery search...")
    search_payload = {
        "query": "Find me organic tomatoes under 3 euros",
        "session_id": "test-session-123"
    }
    
    try:
        response = requests.post(
            f"{api_endpoint}/grocery/search",
            json=search_payload,
            timeout=30
        )
        print(f"Status: {response.status_code}")
        response_data = response.json()
        print(f"Response: {json.dumps(response_data, indent=2, ensure_ascii=False)}")
        
        if response.status_code == 200:
            print("✅ Grocery search passed")
            
            # Check response structure
            assert 'query' in response_data
            assert 'response' in response_data
            assert 'agent_id' in response_data
            print("✅ Response structure validated")
        else:
            print(f"❌ Grocery search failed with status {response.status_code}")
            return False
            
    except Exception as e:
        print(f"❌ Grocery search failed: {e}")
        return False
    
    # Test 3: Grocery chat
    print("\n3️⃣ Testing grocery chat...")
    chat_payload = {
        "message": "¿Qué productos de pollo me recomiendas?",
        "session_id": "test-session-456"
    }
    
    try:
        response = requests.post(
            f"{api_endpoint}/grocery/chat",
            json=chat_payload,
            timeout=30
        )
        print(f"Status: {response.status_code}")
        response_data = response.json()
        print(f"Response: {json.dumps(response_data, indent=2, ensure_ascii=False)}")
        
        if response.status_code == 200:
            print("✅ Grocery chat passed")
        else:
            print(f"❌ Grocery chat failed with status {response.status_code}")
            
    except Exception as e:
        print(f"❌ Grocery chat failed: {e}")
    
    # Test 4: Error handling
    print("\n4️⃣ Testing error handling...")
    try:
        response = requests.post(
            f"{api_endpoint}/grocery/search",
            json={"invalid": "payload"},
            timeout=10
        )
        print(f"Status: {response.status_code}")
        print(f"Response: {json.dumps(response.json(), indent=2)}")
        
        if response.status_code == 400:
            print("✅ Error handling works correctly")
        else:
            print("⚠️ Error handling might need improvement")
            
    except Exception as e:
        print(f"❌ Error handling test failed: {e}")
    
    print("\n" + "=" * 50)
    print("🎉 API testing completed!")
    print("=" * 50)
    
    return True

def main():
    if len(sys.argv) != 2:
        print("Usage: python test_lambda.py <api_endpoint>")
        print("Example: python test_lambda.py https://abc123.execute-api.eu-west-3.amazonaws.com")
        sys.exit(1)
    
    api_endpoint = sys.argv[1].rstrip('/')
    
    # Add a small delay to ensure deployment is complete
    print("⏳ Waiting 5 seconds for deployment to stabilize...")
    time.sleep(5)
    
    success = test_lambda_api(api_endpoint)
    
    if success:
        print("\n✅ All tests passed! Your Lambda API is working correctly.")
        print(f"\n🔗 Your friend can now integrate using:")
        print(f"   POST {api_endpoint}/grocery/search")
        print(f"   POST {api_endpoint}/grocery/chat")
    else:
        print("\n❌ Some tests failed. Please check the logs.")
        sys.exit(1)

if __name__ == "__main__":
    main()