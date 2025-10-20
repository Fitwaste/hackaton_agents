#!/usr/bin/env python3
"""
Local Testing Script for Orchestrator → Grocery Shopper Integration
This script starts services locally using Python and tests the connection
"""

import subprocess
import time
import json
import requests
import sys
import os
from pathlib import Path
import signal
import threading

# Add project root to Python path
project_root = Path(__file__).parent.parent.parent  # Go up to hackaton_agents root
sys.path.insert(0, str(project_root))

class ServiceManager:
    def __init__(self):
        self.processes = []
        self.python_cmd = self.find_python_executable()
        
    def find_python_executable(self):
        """Find the correct Python executable"""
        venv_python = project_root / ".venv" / "bin" / "python"
        if venv_python.exists():
            return str(venv_python)
        
        # Fallback to system python
        for cmd in ["python3", "python"]:
            try:
                subprocess.run([cmd, "--version"], check=True, capture_output=True)
                return cmd
            except (subprocess.CalledProcessError, FileNotFoundError):
                continue
        
        raise RuntimeError("No Python executable found")
    
    def start_service(self, name, module, port, env_vars=None):
        """Start a service using uvicorn"""
        print(f"🔧 Starting {name} service on port {port}...")
        
        env = os.environ.copy()
        if env_vars:
            env.update(env_vars)
        
        cmd = [
            self.python_cmd, "-m", "uvicorn", 
            f"{module}:app", 
            "--host", "0.0.0.0", 
            "--port", str(port),
            "--reload"
        ]
        
        try:
            process = subprocess.Popen(
                cmd,
                cwd=project_root,
                env=env,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True
            )
            self.processes.append((name, process))
            return process
        except Exception as e:
            print(f"❌ Failed to start {name}: {e}")
            return None
    
    def wait_for_service(self, port, timeout=30):
        """Wait for a service to become available"""
        start_time = time.time()
        while time.time() - start_time < timeout:
            try:
                response = requests.get(f"http://localhost:{port}/healthz", timeout=2)
                if response.status_code == 200:
                    return True
            except requests.exceptions.RequestException:
                pass
            time.sleep(1)
        return False
    
    def test_service_health(self, port, name):
        """Test if a service is healthy"""
        try:
            response = requests.get(f"http://localhost:{port}/healthz", timeout=5)
            if response.status_code == 200:
                print(f"✅ {name} service is healthy")
                return True
            else:
                print(f"❌ {name} service health check failed: HTTP {response.status_code}")
                return False
        except Exception as e:
            print(f"❌ {name} service health check failed: {e}")
            return False
    
    def cleanup(self):
        """Stop all services"""
        print("\n🛑 Stopping all services...")
        for name, process in self.processes:
            try:
                process.terminate()
                process.wait(timeout=5)
                print(f"✅ Stopped {name}")
            except subprocess.TimeoutExpired:
                process.kill()
                print(f"🔥 Killed {name}")
            except Exception as e:
                print(f"⚠️ Error stopping {name}: {e}")

def test_food_service():
    """Test the food service functionality"""
    print("🧪 Testing Food Service functionality...")
    try:
        # Test product search
        response = requests.post(
            "http://localhost:8001/search_products",
            json={
                "query": "pollo",
                "preferences": ["saludable"],
                "exclusions": [],
                "max_results": 3
            },
            timeout=10
        )
        
        if response.status_code == 200:
            data = response.json()
            print(f"   ✅ Found {data.get('total_found', 0)} products")
            return True
        else:
            print(f"   ❌ Search failed: HTTP {response.status_code}")
            return False
            
    except Exception as e:
        print(f"   ❌ Search test failed: {e}")
        return False

def test_orchestrator_integration():
    """Test orchestrator integration with food service"""
    print("🔗 Testing Orchestrator → Food Service Integration...")
    
    test_profile = {
        "user_id": "test-user",
        "age": 30,
        "sex": "male",
        "height_cm": 175,
        "weight_kg": 75,
        "goal": "fat_loss",
        "experience": "intermediate",
        "days_available": ["Mon", "Wed", "Fri"],
        "equipment": ["dumbbells"],
        "injuries": [],
        "diet": {
            "preferences": ["mediterranean", "protein"],
            "exclusions": ["nuts"],
            "budget_eur_per_week": 50
        },
        "location": "Barcelona",
        "exercise_prefs": "morning workouts, strength training"
    }
    
    try:
        print("📤 Sending test request to orchestrator...")
        response = requests.post(
            "http://localhost:8000/orchestrator/plan",
            json=test_profile,
            timeout=30
        )
        
        if response.status_code == 200:
            data = response.json()
            print("✅ Orchestrator integration successful!")
            print("📊 Response Summary:")
            
            # Extract key information
            basket = data.get('basket', {})
            plan = data.get('plan', {})
            calendar = data.get('calendar', [])
            
            print(f"   🍽️ Basket items: {len(basket.get('basket', []))}")
            print(f"   💰 Weekly cost: {basket.get('weekly_cost_eur', 'N/A')} EUR")
            print(f"   🏋️ Exercise sessions: {len(plan.get('sessions', []))}")
            print(f"   📅 Calendar days: {len(calendar)}")
            print(f"   🎯 Fallback mode: {basket.get('fallback', False)}")
            
            # Save response
            with open('orchestrator_test_response.json', 'w') as f:
                json.dump(data, f, indent=2)
            print("💾 Full response saved to: orchestrator_test_response.json")
            
            return True
        else:
            print(f"❌ Orchestrator integration failed: HTTP {response.status_code}")
            print(f"Response: {response.text[:500]}")
            return False
            
    except Exception as e:
        print(f"❌ Orchestrator test failed: {e}")
        return False

def main():
    print("🚀 Starting Local Deployment Test (Python)")
    print("==========================================")
    
    manager = ServiceManager()
    
    try:
        # Setup signal handler for clean shutdown
        def signal_handler(sig, frame):
            print("\n⚠️ Received interrupt signal")
            manager.cleanup()
            sys.exit(0)
        
        signal.signal(signal.SIGINT, signal_handler)
        signal.signal(signal.SIGTERM, signal_handler)
        
        # Check Python environment
        print(f"🐍 Using Python: {manager.python_cmd}")
        
        # Install dependencies
        print("📦 Installing dependencies...")
        subprocess.run([
            manager.python_cmd, "-m", "pip", "install", 
            "fastapi", "uvicorn", "pydantic", "pandas", "numpy", "requests"
        ], check=True, capture_output=True)
        
        # Start Food Service
        food_env = {
            "AWS_REGION": "eu-west-1",
            "DEFAULT_BUDGET_EUR_PER_WEEK": "45",
            "DEFAULT_CITY": "Barcelona"
        }
        
        food_process = manager.start_service(
            "Food", "services.grocery_shopper.main", 8001, food_env
        )
        
        if not food_process:
            print("❌ Failed to start food service")
            return 1
        
        print("⏳ Waiting for food service to start...")
        if not manager.wait_for_service(8001):
            print("❌ Food service failed to start within timeout")
            manager.cleanup()
            return 1
        
        if not manager.test_service_health(8001, "Food"):
            manager.cleanup()
            return 1
        
        if not test_food_service():
            manager.cleanup()
            return 1
        
        # Start Exercise Service
        exercise_env = {
            "AWS_REGION": "eu-west-1"
        }
        
        exercise_process = manager.start_service(
            "Exercise", "services.exercises_planner.main", 8002, exercise_env
        )
        
        if exercise_process:
            print("⏳ Waiting for exercise service to start...")
            if manager.wait_for_service(8002):
                manager.test_service_health(8002, "Exercise")
        
        # Start Orchestrator
        orchestrator_env = {
            "FOOD_AGENT_URL": "http://localhost:8001",
            "EXER_PLANNER_URL": "http://localhost:8002/exercises",
            "FOOD_TIMEOUT_SEC": "10",
            "EXER_TIMEOUT_SEC": "8",
            "ENVIRONMENT": "local-test"
        }
        
        orchestrator_process = manager.start_service(
            "Orchestrator", "services.orchestrator.main", 8000, orchestrator_env
        )
        
        if not orchestrator_process:
            print("❌ Failed to start orchestrator service")
            manager.cleanup()
            return 1
        
        print("⏳ Waiting for orchestrator to start...")
        if not manager.wait_for_service(8000):
            print("❌ Orchestrator failed to start within timeout")
            manager.cleanup()
            return 1
        
        if not manager.test_service_health(8000, "Orchestrator"):
            manager.cleanup()
            return 1
        
        # Test integration
        if not test_orchestrator_integration():
            manager.cleanup()
            return 1
        
        print("\n🎉 DEPLOYMENT SUCCESSFUL!")
        print("========================")
        print("\n🌐 Services are now running:")
        print("   • Food Service (Grocery Shopper): http://localhost:8001")
        print("   • Exercise Planner: http://localhost:8002")
        print("   • Orchestrator: http://localhost:8000")
        print("\n🧪 API Endpoints to test:")
        print("   • Health checks:")
        print("     curl http://localhost:8001/healthz")
        print("     curl http://localhost:8002/healthz")
        print("     curl http://localhost:8000/healthz")
        print("\n🎯 Integration test completed successfully!")
        print("\n⌨️ Press Ctrl+C to stop all services...")
        
        # Keep services running
        try:
            while True:
                time.sleep(1)
        except KeyboardInterrupt:
            pass
        
    except Exception as e:
        print(f"❌ Error during deployment: {e}")
        return 1
    finally:
        manager.cleanup()
    
    return 0

if __name__ == "__main__":
    sys.exit(main())