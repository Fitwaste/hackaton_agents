#!/usr/bin/env python3

"""
Integration example for your friend's services in eu-west-1
Shows how to call your grocery shopper agent API in eu-west-3
"""

import requests
import json
import time

# Your API endpoint
GROCERY_API_URL = "https://r0dhhm6a07.execute-api.eu-west-3.amazonaws.com"

def search_products(query: str, session_id: str = None) -> dict:
    """
    Search for grocery products using the agent
    
    Args:
        query: Natural language query (e.g., "Find organic tomatoes under 3 euros")
        session_id: Optional session ID for conversation continuity
    
    Returns:
        Dictionary with agent response
    """
    url = f"{GROCERY_API_URL}/grocery/search"
    payload = {"query": query}
    
    if session_id:
        payload["session_id"] = session_id
    
    try:
        response = requests.post(url, json=payload, timeout=30)
        response.raise_for_status()
        return response.json()
    except requests.exceptions.RequestException as e:
        return {"error": f"API request failed: {e}"}

def chat_with_agent(message: str, session_id: str = None) -> dict:
    """
    Chat with the grocery agent
    
    Args:
        message: Natural language message
        session_id: Optional session ID for conversation continuity
    
    Returns:
        Dictionary with agent response
    """
    url = f"{GROCERY_API_URL}/grocery/chat"
    payload = {"message": message}
    
    if session_id:
        payload["session_id"] = session_id
    
    try:
        response = requests.post(url, json=payload, timeout=30)
        response.raise_for_status()
        return response.json()
    except requests.exceptions.RequestException as e:
        return {"error": f"API request failed: {e}"}

def check_api_health() -> bool:
    """Check if the grocery API is healthy"""
    try:
        response = requests.get(f"{GROCERY_API_URL}/health", timeout=10)
        return response.status_code == 200
    except:
        return False

# Example usage
if __name__ == "__main__":
    print("🛒 Grocery Shopper API Integration Example")
    print("=" * 50)
    
    # Check API health
    if not check_api_health():
        print("❌ API is not healthy")
        exit(1)
    
    print("✅ API is healthy")
    
    # Example 1: Product search
    print("\n🔍 Example 1: Product Search")
    result = search_products("Find me protein-rich foods under 5 euros")
    print(f"Query: {result.get('query', 'N/A')}")
    print(f"Response: {result.get('response', result.get('error', 'No response'))}")
    
    # Wait to avoid throttling
    time.sleep(2)
    
    # Example 2: Conversational chat
    print("\n💬 Example 2: Chat")
    session_id = "user-123-session"
    result = chat_with_agent("¿Qué productos de pollo me recomiendas?", session_id)
    print(f"Message: {result.get('message', 'N/A')}")
    print(f"Response: {result.get('response', result.get('error', 'No response'))}")
    
    print("\n" + "=" * 50)
    print("🎉 Integration examples completed!")
    print(f"📍 API Endpoint: {GROCERY_API_URL}")
    print("📋 Available endpoints:")
    print(f"   GET  {GROCERY_API_URL}/health")
    print(f"   POST {GROCERY_API_URL}/grocery/search")
    print(f"   POST {GROCERY_API_URL}/grocery/chat")