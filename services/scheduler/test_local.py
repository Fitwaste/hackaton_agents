"""
Script para testear el scheduler localmente sin AWS
"""
import requests
import json

# Payload de prueba
payload = {
    "profile": {
        "user_id": "test-user",
        "age": 30,
        "sex": "male",
        "height_cm": 180,
        "weight_kg": 80,
        "goal": "fat_loss",
        "days_available": ["Mon", "Wed", "Fri"],
        "injuries": ["ankle"],
        "diet": {
            "preferences": ["high_protein"],
            "exclusions": [],
            "budget_eur_per_week": 50
        },
        "location": "Barcelona"
    },
    "preferences": {
        "free_text": "I like morning runs",
        "morning_or_evening": "morning"
    },
    "macros_base": {
        "kcal": 2000,
        "protein_g": 150,
        "carbs_g": 200,
        "fat_g": 70
    },
    "sessions": [
        {"day": "Mon", "name": "Upper Body", "modality": "strength", "duration_min": 45},
        {"day": "Wed", "name": "Running", "modality": "running", "duration_min": 30, "intensity": "z2"},
        {"day": "Fri", "name": "Full Body", "modality": "strength", "duration_min": 50}
    ],
    "food": {
        "basket": [],
        "daily_meal_plan": []
    }
}

# Test healthcheck
print("🔍 Testing healthcheck...")
resp = requests.get("http://localhost:8003/scheduler/healthz")
print(f"Status: {resp.status_code}")
print(f"Response: {resp.json()}\n")

# Test compose
print("📅 Testing compose/week...")
resp = requests.post(
    "http://localhost:8003/scheduler/compose/week",
    json=payload,
    headers={"Content-Type": "application/json"}
)
print(f"Status: {resp.status_code}")

if resp.ok:
    result = resp.json()
    print(f"✅ Calendar created!")
    print(f"Training sessions: {len([d for d in result['calendar'] if d['train']])}")
    print(f"Total meals: {sum(len(d['meals']) for d in result['calendar'])}")
    print(f"\nFirst day:")
    print(json.dumps(result['calendar'][0], indent=2))
else:
    print(f"❌ Error: {resp.text}")