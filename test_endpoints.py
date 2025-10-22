#!/usr/bin/env python3
"""
Quick test script to verify our FastAPI endpoints work locally
"""
import sys
import os
sys.path.append('services/exercises_planner')

from fastapi import FastAPI
from fastapi.testclient import TestClient

# Import our main app
from main import app

# Create test client
client = TestClient(app)

def test_endpoints():
    """Test all endpoints"""
    
    # Test basic health check
    print("🏥 Testing health check...")
    response = client.get("/healthz")
    print(f"   /healthz: {response.status_code} - {response.json()}")
    
    # Test exercises recommend
    print("\n🎯 Testing recommend endpoint...")
    response = client.get("/exercises/recommend?free_text=strength&days_count=2")
    print(f"   /exercises/recommend: {response.status_code}")
    if response.status_code == 200:
        data = response.json()
        print(f"   Response: exercises_in_pool={data.get('exercises_in_pool', 0)}")
    else:
        print(f"   Error: {response.text}")
    
    # Test simple recommend
    print("\n🎯 Testing simple recommend endpoint...")
    response = client.get("/exercises/recommend-simple?free_text=strength&days_count=2")
    print(f"   /exercises/recommend-simple: {response.status_code}")
    if response.status_code == 200:
        data = response.json()
        print(f"   Response: exercises_in_pool={data.get('exercises_in_pool', 0)}")
    else:
        print(f"   Error: {response.text}")
    
    # Test agent health
    print("\n🤖 Testing agent health...")
    response = client.get("/agent/health")
    print(f"   /agent/health: {response.status_code} - {response.json()}")

if __name__ == "__main__":
    print("🧪 Testing FastAPI endpoints locally...")
    test_endpoints()
    print("\n✅ Local test complete!")