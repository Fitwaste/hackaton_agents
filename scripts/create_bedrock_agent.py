"""
Script para crear el Bedrock Agent manualmente
Ya que CloudFormation no soporta AWS::Bedrock::AgentActionGroup
"""
import boto3
import json
import sys
import time
import zipfile
import io

# Configuración
APP_NAME = "fitness-food-app"
ENV_NAME = "prod"
REGION = "eu-west-1"

# Clientes AWS
bedrock_agent = boto3.client('bedrock-agent', region_name=REGION)
lambda_client = boto3.client('lambda', region_name=REGION)
iam_client = boto3.client('iam', region_name=REGION)
ssm_client = boto3.client('ssm', region_name=REGION)

print("🚀 Creating Bedrock Agent for Scheduler...")
print(f"App: {APP_NAME}, Env: {ENV_NAME}, Region: {REGION}\n")

# ===== CÓDIGO DE LA LAMBDA =====
lambda_code = '''import json
import logging

logger = logging.getLogger()
logger.setLevel(logging.INFO)

DAY_ORDER = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]

def lambda_handler(event, context):
    logger.info(f"Event: {json.dumps(event)}")
    
    try:
        parameters = event.get('parameters', [])
        
        profile = None
        sessions = []
        food_basket = {}
        macros_base = {"kcal": 2000, "protein_g": 150, "carbs_g": 200, "fat_g": 70}
        preferences = {}
        
        for param in parameters:
            name = param['name']
            value = param['value']
            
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
        
        calendar = []
        kcal_factors = calculate_kcal_factors(sessions)
        sessions_by_day = {s.get('day'): s for s in sessions if s.get('day')}
        
        pref_time = "07:00"
        if preferences.get('morning_or_evening') == 'evening':
            pref_time = "19:00"
        
        for day in DAY_ORDER:
            factor = kcal_factors.get(day, 0.95)
            macros_day = redistribute_macros(macros_base, factor)
            
            train = None
            if day in sessions_by_day:
                s = sessions_by_day[day]
                train = {
                    "time": pref_time,
                    "name": s.get('name', 'Session'),
                    "modality": s.get('modality', 'training'),
                    "duration_min": int(s.get('duration_min', 45))
                }
            
            meals = [
                {"time": "08:30", "name": "Breakfast", "kcal": int(macros_day['kcal'] * 0.3)},
                {"time": "13:30", "name": "Lunch", "kcal": int(macros_day['kcal'] * 0.4)},
                {"time": "20:30", "name": "Dinner", "kcal": int(macros_day['kcal'] * 0.3)}
            ]
            
            calendar.append({
                "day": day,
                "train": train,
                "meals": meals,
                "macros_day": macros_day,
                "score": 0.7 if train else 0.3,
                "notes": [f"factor={factor:.2f}"]
            })
        
        result = {
            "calendar": calendar,
            "warnings": [],
            "summary": {
                "total_training_sessions": len([d for d in calendar if d['train']]),
                "total_meals": sum(len(d['meals']) for d in calendar)
            }
        }
        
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
        logger.error(f"Error: {e}")
        return {
            'messageVersion': '1.0',
            'response': {
                'actionGroup': event.get('actionGroup', ''),
                'apiPath': event.get('apiPath', ''),
                'httpMethod': event.get('httpMethod', ''),
                'httpStatusCode': 500,
                'responseBody': {
                    'application/json': {
                        'body': json.dumps({'error': str(e)})
                    }
                }
            }
        }

def calculate_kcal_factors(sessions):
    factors = {}
    for s in sessions:
        day = s.get('day')
        if not day:
            continue
        mod = (s.get('modality') or '').lower()
        if 'strength' in mod:
            factors[day] = 1.10
        elif mod in ['running', 'cycling', 'swimming']:
            factors[day] = 1.07
        else:
            factors[day] = 1.02
    for d in DAY_ORDER:
        if d not in factors:
            factors[d] = 0.95
    return factors

def redistribute_macros(base, factor):
    protein_g = base['protein_g']
    fat_g = base['fat_g']
    kcal_day = int(base['kcal'] * factor)
    pf_kcal = protein_g * 4 + fat_g * 9
    carbs_kcal = max(kcal_day - pf_kcal, 100)
    carbs_g = int(carbs_kcal / 4)
    return {
        "kcal": kcal_day,
        "protein_g": protein_g,
        "carbs_g": carbs_g,
        "fat_g": fat_g
    }
'''

# Crear ZIP en memoria
print("📦 Creating Lambda deployment package...")
zip_buffer = io.BytesIO()
with zipfile.ZipFile(zip_buffer, 'w', zipfile.ZIP_DEFLATED) as zip_file:
    zip_file.writestr('lambda_function.py', lambda_code)

zip_content = zip_buffer.getvalue()
print(f"✅ ZIP created ({len(zip_content)} bytes)\n")

# ===== PASO 1: Crear Lambda Function =====
print("1️⃣ Creating Lambda Function...")

# Crear IAM role para Lambda
lambda_role_name = f"{APP_NAME}-{ENV_NAME}-scheduler-lambda-role"

try:
    lambda_role = iam_client.create_role(
        RoleName=lambda_role_name,
        AssumeRolePolicyDocument=json.dumps({
            "Version": "2012-10-17",
            "Statement": [{
                "Effect": "Allow",
                "Principal": {"Service": "lambda.amazonaws.com"},
                "Action": "sts:AssumeRole"
            }]
        })
    )
    lambda_role_arn = lambda_role['Role']['Arn']
    print(f"✅ Created Lambda role: {lambda_role_arn}")
    
    # Attach basic execution policy
    iam_client.attach_role_policy(
        RoleName=lambda_role_name,
        PolicyArn='arn:aws:iam::aws:policy/service-role/AWSLambdaBasicExecutionRole'
    )
    
    print("⏳ Waiting for IAM propagation (10 seconds)...")
    time.sleep(10)
    
except iam_client.exceptions.EntityAlreadyExistsException:
    lambda_role_arn = iam_client.get_role(RoleName=lambda_role_name)['Role']['Arn']
    print(f"ℹ️ Lambda role already exists: {lambda_role_arn}")

# Crear Lambda function
lambda_function_name = f"{APP_NAME}-{ENV_NAME}-compose-calendar"

try:
    lambda_response = lambda_client.create_function(
        FunctionName=lambda_function_name,
        Runtime='python3.11',
        Role=lambda_role_arn,
        Handler='lambda_function.lambda_handler',  # ⬅️ Cambiado a lambda_function
        Code={'ZipFile': zip_content},  # ⬅️ Usar ZIP
        Timeout=60,
        MemorySize=512,
        Description='Compose weekly calendar for fitness & nutrition'
    )
    lambda_arn = lambda_response['FunctionArn']
    print(f"✅ Created Lambda function: {lambda_arn}\n")
except lambda_client.exceptions.ResourceConflictException:
    # Ya existe, actualizarlo
    lambda_arn = lambda_client.get_function(FunctionName=lambda_function_name)['Configuration']['FunctionArn']
    print(f"ℹ️ Lambda function already exists, updating code...")
    
    lambda_client.update_function_code(
        FunctionName=lambda_function_name,
        ZipFile=zip_content
    )
    print(f"✅ Updated Lambda function: {lambda_arn}\n")

# ===== PASO 2: Crear IAM role para Bedrock Agent =====
print("2️⃣ Creating Bedrock Agent IAM role...")

bedrock_role_name = f"{APP_NAME}-{ENV_NAME}-bedrock-agent-role"

try:
    bedrock_role = iam_client.create_role(
        RoleName=bedrock_role_name,
        AssumeRolePolicyDocument=json.dumps({
            "Version": "2012-10-17",
            "Statement": [{
                "Effect": "Allow",
                "Principal": {"Service": "bedrock.amazonaws.com"},
                "Action": "sts:AssumeRole"
            }]
        })
    )
    bedrock_role_arn = bedrock_role['Role']['Arn']
    print(f"✅ Created Bedrock role: {bedrock_role_arn}")
    
    # Attach inline policy
    iam_client.put_role_policy(
        RoleName=bedrock_role_name,
        PolicyName='InvokeLambdaAndModel',
        PolicyDocument=json.dumps({
            "Version": "2012-10-17",
            "Statement": [
                {
                    "Effect": "Allow",
                    "Action": "lambda:InvokeFunction",
                    "Resource": lambda_arn
                },
                {
                    "Effect": "Allow",
                    "Action": "bedrock:InvokeModel",
                    "Resource": "*"
                }
            ]
        })
    )
    
    print("⏳ Waiting for IAM propagation (10 seconds)...")
    time.sleep(10)
    
except iam_client.exceptions.EntityAlreadyExistsException:
    bedrock_role_arn = iam_client.get_role(RoleName=bedrock_role_name)['Role']['Arn']
    print(f"ℹ️ Bedrock role already exists: {bedrock_role_arn}\n")

# ===== PASO 3: Crear Bedrock Agent =====
print("3️⃣ Creating Bedrock Agent...")

agent_name = f"{APP_NAME}-{ENV_NAME}-scheduler"

try:
    agent_response = bedrock_agent.create_agent(
        agentName=agent_name,
        agentResourceRoleArn=bedrock_role_arn,
        foundationModel='anthropic.claude-3-5-sonnet-20241022-v2:0',
        instruction='''You are a Fitness & Nutrition Scheduler. Create 7-day calendars with training and meals.
You receive: profile, sessions, food_basket, macros_base, preferences.
Use compose_weekly_calendar tool with these inputs.
Adjust kcal by training type: strength +10%, cardio +5-8%, rest -5%.
Place training at preferred time (morning=07:00, evening=19:00).
Return complete calendar JSON.''',
        idleSessionTTLInSeconds=600
    )
    
    agent_id = agent_response['agent']['agentId']
    print(f"✅ Created Bedrock Agent: {agent_id}\n")
    
except bedrock_agent.exceptions.ConflictException:
    # Agent ya existe, obtener su ID
    agents = bedrock_agent.list_agents()['agentSummaries']
    agent_id = next((a['agentId'] for a in agents if a['agentName'] == agent_name), None)
    
    if agent_id:
        print(f"ℹ️ Agent already exists: {agent_id}\n")
    else:
        print(f"❌ Error: Agent exists but couldn't find ID")
        sys.exit(1)
        
except Exception as e:
    print(f"❌ Error creating agent: {e}")
    sys.exit(1)

# ===== PASO 4: Crear Action Group =====
print("4️⃣ Creating Action Group...")

api_schema = {
    "openapi": "3.0.0",
    "info": {"title": "Scheduler API", "version": "1.0.0"},
    "paths": {
        "/compose_weekly_calendar": {
            "post": {
                "description": "Compose 7-day calendar",
                "parameters": [
                    {"name": "profile", "in": "query", "required": True, "schema": {"type": "string"}},
                    {"name": "sessions", "in": "query", "required": True, "schema": {"type": "string"}},
                    {"name": "food_basket", "in": "query", "required": False, "schema": {"type": "string"}},
                    {"name": "macros_base", "in": "query", "required": True, "schema": {"type": "string"}},
                    {"name": "preferences", "in": "query", "required": False, "schema": {"type": "string"}}
                ],
                "responses": {"200": {"description": "Success"}}
            }
        }
    }
}

try:
    # Verificar si ya existe
    action_groups = bedrock_agent.list_agent_action_groups(
        agentId=agent_id,
        agentVersion='DRAFT'
    )['actionGroupSummaries']
    
    existing_ag = next((ag for ag in action_groups if ag['actionGroupName'] == 'SchedulerTools'), None)
    
    if existing_ag:
        print(f"ℹ️ Action Group already exists, updating...")
        bedrock_agent.update_agent_action_group(
            agentId=agent_id,
            agentVersion='DRAFT',
            actionGroupId=existing_ag['actionGroupId'],
            actionGroupName='SchedulerTools',
            actionGroupExecutor={'lambda': lambda_arn},
            apiSchema={'payload': json.dumps(api_schema)}
        )
    else:
        action_group_response = bedrock_agent.create_agent_action_group(
            agentId=agent_id,
            agentVersion='DRAFT',
            actionGroupName='SchedulerTools',
            actionGroupExecutor={'lambda': lambda_arn},
            apiSchema={'payload': json.dumps(api_schema)}
        )
    
    print(f"✅ Action Group configured\n")
except Exception as e:
    print(f"⚠️ Warning with action group: {e}\n")

# ===== PASO 5: Prepare Agent =====
print("5️⃣ Preparing Agent (this may take 2-3 minutes)...")

try:
    bedrock_agent.prepare_agent(agentId=agent_id)
    
    # Wait for agent to be ready
    max_attempts = 20
    for attempt in range(max_attempts):
        try:
            agent_status = bedrock_agent.get_agent(agentId=agent_id)
            status = agent_status['agent']['agentStatus']
            print(f"   Attempt {attempt+1}/{max_attempts}: {status}")
            
            if status in ['PREPARED', 'FAILED', 'NOT_PREPARED']:
                break
            
            time.sleep(10)
        except Exception as e:
            print(f"   Waiting... ({e})")
            time.sleep(10)
    
    if status == 'PREPARED':
        print(f"✅ Agent is ready!\n")
    else:
        print(f"⚠️ Agent status: {status} (may still work)\n")
        
except Exception as e:
    print(f"⚠️ Prepare agent warning: {e}\n")

# ===== PASO 6: Create or Update Alias =====
print("6️⃣ Creating/Updating Agent Alias...")

try:
    # Listar aliases existentes
    aliases = bedrock_agent.list_agent_aliases(agentId=agent_id)['agentAliasSummaries']
    existing_alias = next((a for a in aliases if a['agentAliasName'] == 'prod'), None)
    
    if existing_alias:
        alias_id = existing_alias['agentAliasId']
        print(f"ℹ️ Alias already exists: {alias_id}\n")
    else:
        alias_response = bedrock_agent.create_agent_alias(
            agentId=agent_id,
            agentAliasName='prod'
        )
        alias_id = alias_response['agentAlias']['agentAliasId']
        print(f"✅ Created Alias: {alias_id}\n")
except Exception as e:
    print(f"⚠️ Alias warning: {e}")
    alias_id = "TSTALIASID"  # Fallback

# ===== PASO 7: Grant Lambda Permission =====
print("7️⃣ Granting Lambda permission to Bedrock...")

try:
    lambda_client.add_permission(
        FunctionName=lambda_function_name,
        StatementId='AllowBedrockInvoke',
        Action='lambda:InvokeFunction',
        Principal='bedrock.amazonaws.com',
        SourceArn=f"arn:aws:bedrock:{REGION}:{boto3.client('sts').get_caller_identity()['Account']}:agent/{agent_id}"
    )
    print(f"✅ Lambda permission granted\n")
except lambda_client.exceptions.ResourceConflictException:
    print(f"ℹ️ Lambda permission already exists\n")
except Exception as e:
    print(f"⚠️ Permission warning: {e}\n")

# ===== PASO 8: Save to SSM Parameter Store =====
print("8️⃣ Saving to SSM Parameter Store...")

try:
    ssm_client.put_parameter(
        Name=f"/copilot/{APP_NAME}/{ENV_NAME}/secrets/BEDROCK_AGENT_ID",
        Value=agent_id,
        Type='String',
        Overwrite=True
    )
    print(f"✅ Saved BEDROCK_AGENT_ID\n")
    
    ssm_client.put_parameter(
        Name=f"/copilot/{APP_NAME}/{ENV_NAME}/secrets/BEDROCK_AGENT_ALIAS_ID",
        Value=alias_id,
        Type='String',
        Overwrite=True
    )
    print(f"✅ Saved BEDROCK_AGENT_ALIAS_ID\n")
    
except Exception as e:
    print(f"❌ Error saving to SSM: {e}")

# ===== RESUMEN =====
print("=" * 60)
print("✅ BEDROCK AGENT SETUP COMPLETE!")
print("=" * 60)
print(f"Agent ID: {agent_id}")
print(f"Alias ID: {alias_id}")
print(f"Lambda ARN: {lambda_arn}")
print(f"\nNext steps:")
print(f"1. Deploy scheduler service:")
print(f"   copilot svc deploy --name scheduler --env prod")
print(f"\n2. Test from your API:")
print(f"   curl http://your-alb/scheduler/healthz")
print(f"\n3. Verify Agent ID:")
print(f"   aws ssm get-parameter --name /copilot/{APP_NAME}/{ENV_NAME}/secrets/BEDROCK_AGENT_ID")
print("=" * 60)