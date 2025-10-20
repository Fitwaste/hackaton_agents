"""
Lambda function que el Bedrock Agent invoca como tool.
Compone el calendario semanal completo.
"""
import json
import logging
from typing import Dict, List, Any, Optional

logger = logging.getLogger()
logger.setLevel(logging.INFO)

DAY_ORDER = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]


def lambda_handler(event, context):
    """
    Tool: compose_weekly_calendar
    
    Recibe:
    - profile: datos del usuario
    - sessions: ejercicios recomendados (del Exercises Planner)
    - food_basket: cesta de compra y plan de comidas (del Food Agent)
    - macros_base: target diario de macros
    - preferences: preferencias de horario y estilo
    
    Devuelve:
    - calendar: 7 días con train blocks + meals
    - warnings: avisos importantes
    - summary: resumen del plan
    """
    logger.info(f"📅 Compose Calendar invoked")
    logger.info(f"Event: {json.dumps(event, indent=2)}")
    
    try:
        # ===== PARSEAR PARÁMETROS =====
        parameters = event.get('parameters', [])
        
        profile = None
        sessions = []
        food_basket = {}
        macros_base = {"kcal": 2000, "protein_g": 150, "carbs_g": 200, "fat_g": 70}
        preferences = {}
        
        for param in parameters:
            name = param['name']
            value = param['value']
            
            # Convertir strings JSON a dicts
            if isinstance(value, str) and value.startswith('{'):
                try:
                    value = json.loads(value)
                except:
                    pass
            
            if name == 'profile':
                profile = value
            elif name == 'sessions':
                sessions = value if isinstance(value, list) else []
            elif name == 'food_basket':
                food_basket = value if isinstance(value, dict) else {}
            elif name == 'macros_base':
                macros_base = value if isinstance(value, dict) else macros_base
            elif name == 'preferences':
                preferences = value if isinstance(value, dict) else {}
        
        if not profile:
            return error_response(event, "profile parameter is required")
        
        logger.info(f"Profile: {profile}")
        logger.info(f"Sessions: {len(sessions)}")
        logger.info(f"Food basket: {bool(food_basket)}")
        
        # ===== EJECUTAR LÓGICA DE COMPOSICIÓN =====
        result = compose_calendar(
            profile=profile,
            sessions=sessions,
            food_basket=food_basket,
            macros_base=macros_base,
            preferences=preferences
        )
        
        logger.info(f"✅ Calendar composed successfully")
        logger.info(f"Summary: {result.get('summary')}")
        
        # ===== RETORNAR EN FORMATO BEDROCK AGENT =====
        return {
            'messageVersion': '1.0',
            'response': {
                'actionGroup': event.get('actionGroup', ''),
                'apiPath': event.get('apiPath', ''),
                'httpMethod': event.get('httpMethod', 'POST'),
                'httpStatusCode': 200,
                'responseBody': {
                    'application/json': {
                        'body': json.dumps(result)
                    }
                }
            }
        }
        
    except Exception as e:
        logger.error(f"❌ Error in lambda_handler: {str(e)}", exc_info=True)
        return error_response(event, str(e))


def compose_calendar(
    profile: Dict,
    sessions: List[Dict],
    food_basket: Dict,
    macros_base: Dict,
    preferences: Dict
) -> Dict:
    """Lógica principal de composición del calendario"""
    
    calendar = []
    warnings = []
    
    # 1. Calcular factores de ajuste de kcal por día
    kcal_factors = calculate_kcal_factors(sessions)
    logger.info(f"Kcal factors: {kcal_factors}")
    
    # 2. Indexar sesiones por día
    sessions_by_day = {s.get('day'): s for s in sessions if s.get('day')}
    logger.info(f"Sessions by day: {list(sessions_by_day.keys())}")
    
    # 3. Indexar comidas por día
    daily_meals = food_basket.get('daily_meal_plan', [])
    meals_by_day = {m.get('day'): m.get('meals', []) for m in daily_meals}
    logger.info(f"Meals available for days: {list(meals_by_day.keys())}")
    
    # 4. Determinar horario preferido
    pref_time = get_preferred_time(preferences)
    logger.info(f"Preferred training time: {pref_time}")
    
    # 5. Construir día por día
    for day in DAY_ORDER:
        # Macros ajustados
        factor = kcal_factors.get(day, 0.95)
        macros_day = redistribute_macros(macros_base, factor)
        
        # Train block
        train = None
        if day in sessions_by_day:
            session = sessions_by_day[day]
            train = {
                "time": pref_time,
                "name": session.get('name', 'Training Session'),
                "modality": session.get('modality', 'session'),
                "duration_min": int(session.get('duration_min', 45))
            }
            
            # Check injury safety
            safety_check = check_injury_safety(
                train['modality'],
                profile.get('injuries', [])
            )
            if not safety_check['is_safe']:
                warnings.extend(safety_check['risks'])
        
        # Meals
        if day in meals_by_day and meals_by_day[day]:
            meals = format_meals(meals_by_day[day], train['time'] if train else None)
        else:
            meals = fallback_meals(macros_day)
        
        # Score
        score = calculate_day_score(train, meals, preferences, profile)
        
        # Notes
        notes = [f"kcal_factor={factor:.2f}"]
        if train:
            notes.append(f"training={train['modality']}")
        if profile.get('injuries'):
            notes.append(f"injuries_checked")
        
        calendar.append({
            "day": day,
            "train": train,
            "meals": meals,
            "macros_day": macros_day,
            "score": round(score, 2),
            "notes": notes
        })
    
    # 6. Validaciones finales
    total_sessions = len([d for d in calendar if d['train']])
    total_meals = sum(len(d['meals']) for d in calendar)
    
    if total_sessions == 0:
        warnings.append("⚠️ No training sessions scheduled")
    
    if not food_basket.get('basket'):
        warnings.append("ℹ️ No shopping basket provided, using generic meals")
    
    # Coverage de macros
    total_meals_kcal = sum(
        sum(m.get('kcal', 0) for m in day['meals'])
        for day in calendar
    )
    total_target_kcal = sum(d['macros_day']['kcal'] for d in calendar)
    coverage = (total_meals_kcal / total_target_kcal * 100) if total_target_kcal > 0 else 0
    
    if coverage < 80:
        warnings.append(f"⚠️ Meals cover only {int(coverage)}% of target calories")
    
    return {
        "calendar": calendar,
        "warnings": warnings,
        "summary": {
            "total_training_sessions": total_sessions,
            "total_meals": total_meals,
            "avg_daily_kcal": int(total_target_kcal / 7),
            "meal_coverage_pct": int(coverage),
            "days_with_training": [d['day'] for d in calendar if d['train']]
        }
    }


def calculate_kcal_factors(sessions: List[Dict]) -> Dict[str, float]:
    """Calcula factores de ajuste por tipo de sesión"""
    factors = {}
    
    for s in sessions:
        day = s.get('day')
        if not day:
            continue
        
        modality = (s.get('modality') or '').lower()
        intensity = (s.get('intensity') or '').lower()
        
        if 'strength' in modality or 'weights' in modality:
            factors[day] = 1.10
        elif modality in ['running', 'cycling', 'swimming', 'bike', 'run', 'swim']:
            # Cardio z1/z2 = +5%, high intensity = +8%
            factors[day] = 1.05 if intensity in ['z1', 'z2', 'low', 'easy'] else 1.08
        elif modality in ['football', 'padel', 'basketball', 'soccer']:
            factors[day] = 1.08
        elif modality in ['yoga', 'pilates', 'stretching']:
            factors[day] = 1.0
        else:
            factors[day] = 1.02
    
    # Días sin entreno: -5%
    for day in DAY_ORDER:
        if day not in factors:
            factors[day] = 0.95
    
    return factors


def redistribute_macros(base: Dict, factor: float) -> Dict:
    """Redistribuye macros manteniendo P y F fijas, ajusta Carbs"""
    protein_g = base['protein_g']
    fat_g = base['fat_g']
    kcal_day = int(base['kcal'] * factor)
    
    # Kcal de P y F
    pf_kcal = protein_g * 4 + fat_g * 9
    
    # Carbs completan el resto
    carbs_kcal = max(kcal_day - pf_kcal, 100)
    carbs_g = int(carbs_kcal / 4)
    
    return {
        "kcal": kcal_day,
        "protein_g": protein_g,
        "carbs_g": carbs_g,
        "fat_g": fat_g
    }


def get_preferred_time(preferences: Dict) -> str:
    """Determina horario preferido de entrenamiento"""
    pref = preferences.get('morning_or_evening', 'none')
    free_text = (preferences.get('free_text') or '').lower()
    
    if pref == 'morning' or 'morning' in free_text or 'mañana' in free_text:
        return "07:00"
    elif pref == 'evening' or 'evening' in free_text or 'tarde' in free_text or 'noche' in free_text:
        return "19:00"
    else:
        return "18:00"


def check_injury_safety(modality: str, injuries: List[str]) -> Dict:
    """Valida si una modalidad es segura dadas las lesiones"""
    risky_combinations = {
        "ankle": ["football", "padel", "plyometrics", "jump", "basketball"],
        "knee": ["running", "football", "squats", "lunges", "basketball"],
        "shoulder": ["overhead", "pullups", "swimming", "tennis"],
        "lower_back": ["deadlift", "squats_heavy", "rowing"],
        "elbow": ["pullups", "tennis", "throwing"],
        "wrist": ["pushups", "handstand", "boxing"]
    }
    
    risks = []
    for injury in injuries:
        injury_lower = injury.lower()
        for body_part, unsafe_mods in risky_combinations.items():
            if body_part in injury_lower:
                if any(unsafe in modality.lower() for unsafe in unsafe_mods):
                    risks.append(f"⚠️ {modality} may aggravate {injury}")
    
    return {
        "is_safe": len(risks) == 0,
        "risks": risks
    }


def format_meals(meals_data: List[Dict], train_time: Optional[str]) -> List[Dict]:
    """Formatea comidas desde food_basket"""
    formatted = []
    
    for meal in meals_data:
        name = meal.get('name', 'Meal')
        
        # Determinar horario según tipo
        if 'breakfast' in name.lower() or 'desayuno' in name.lower():
            time = "08:30"
        elif 'lunch' in name.lower() or 'comida' in name.lower() or 'almuerzo' in name.lower():
            time = "13:30"
        elif 'dinner' in name.lower() or 'cena' in name.lower():
            time = "20:30"
        elif 'snack' in name.lower() or 'merienda' in name.lower():
            time = "17:00"
        else:
            time = "12:00"
        
        formatted.append({
            "time": time,
            "name": name,
            "kcal": meal.get('kcal'),
            "items": meal.get('items', [])
        })
    
    return sorted(formatted, key=lambda x: x['time'])


def fallback_meals(macros_day: Dict) -> List[Dict]:
    """Genera 3 comidas genéricas si no hay food_basket"""
    kcal = macros_day['kcal']
    
    return [
        {
            "time": "08:30",
            "name": "Breakfast",
            "kcal": int(kcal * 0.30),
            "items": []
        },
        {
            "time": "13:30",
            "name": "Lunch",
            "kcal": int(kcal * 0.40),
            "items": []
        },
        {
            "time": "20:30",
            "name": "Dinner",
            "kcal": int(kcal * 0.30),
            "items": []
        }
    ]


def calculate_day_score(
    train: Optional[Dict],
    meals: List[Dict],
    preferences: Dict,
    profile: Dict
) -> float:
    """Calcula score de calidad del día (0-1)"""
    if not train:
        return 0.2  # Día de descanso
    
    score = 0.0
    
    # 1. Alineación temporal (35%)
    pref_time = get_preferred_time(preferences)
    if train['time'] == pref_time:
        score += 0.35
    else:
        score += 0.20
    
    # 2. Seguridad por lesiones (30%)
    safety = check_injury_safety(train['modality'], profile.get('injuries', []))
    score += 0.30 if safety['is_safe'] else 0.10
    
    # 3. Cobertura nutricional (25%)
    score += 0.25 if len(meals) >= 3 else 0.10
    
    # 4. Variedad (10%)
    score += 0.10
    
    return min(score, 1.0)


def error_response(event: Dict, error_msg: str) -> Dict:
    """Formato de error para Bedrock Agent"""
    logger.error(f"Error response: {error_msg}")
    return {
        'messageVersion': '1.0',
        'response': {
            'actionGroup': event.get('actionGroup', ''),
            'apiPath': event.get('apiPath', ''),
            'httpMethod': event.get('httpMethod', ''),
            'httpStatusCode': 400,
            'responseBody': {
                'application/json': {
                    'body': json.dumps({'error': error_msg})
                }
            }
        }
    }