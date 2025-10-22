import json
import boto3
import uuid
import logging
from typing import Dict, Any

# Configure logging
logger = logging.getLogger()
logger.setLevel(logging.INFO)

# Initialize Bedrock client for eu-west-3
bedrock_client = boto3.client('bedrock-agent-runtime', region_name='eu-west-3')

# Your grocery shopper agent configuration
AGENT_ID = 'BEXGDH6ITA'
AGENT_ALIAS_ID = 'TSTALIASID'

def lambda_handler(event: Dict[str, Any], context: Any) -> Dict[str, Any]:
    """
    Lambda handler for grocery shopper agent API
    Handles HTTP requests and forwards them to Bedrock Agent BEXGDH6ITA
    """
    
    try:
        # Log the incoming event
        logger.info(f"Received event: {json.dumps(event)}")
        
        # Parse HTTP method and path (API Gateway v2 format)
        http_method = event.get('requestContext', {}).get('http', {}).get('method', 'POST')
        path = event.get('rawPath', '/')
        
        # Handle different endpoints
        if path == '/health' and http_method == 'GET':
            return create_response(200, {'status': 'healthy', 'agent_id': AGENT_ID})
        
        elif path == '/grocery/search' and http_method == 'POST':
            return handle_grocery_search(event)
        
        elif path == '/grocery/chat' and http_method == 'POST':
            return handle_grocery_chat(event)
            
        else:
            return create_response(404, {'error': 'Endpoint not found'})
            
    except Exception as e:
        logger.error(f"Error processing request: {str(e)}")
        return create_response(500, {'error': 'Internal server error', 'details': str(e)})

def handle_grocery_search(event: Dict[str, Any]) -> Dict[str, Any]:
    """Handle grocery search requests"""
    try:
        # Parse request body
        body = json.loads(event.get('body', '{}'))
        query = body.get('query', '')
        session_id = body.get('session_id', str(uuid.uuid4()))
        
        if not query:
            return create_response(400, {'error': 'Query parameter is required'})
        
        # Call Bedrock Agent
        logger.info(f"Calling agent {AGENT_ID} with query: {query}")
        
        response = bedrock_client.invoke_agent(
            agentId=AGENT_ID,
            agentAliasId=AGENT_ALIAS_ID,
            sessionId=session_id,
            inputText=query
        )
        
        # Process the response
        agent_response = process_agent_response(response)
        
        return create_response(200, {
            'query': query,
            'session_id': session_id,
            'response': agent_response,
            'agent_id': AGENT_ID
        })
        
    except Exception as e:
        logger.error(f"Error in grocery search: {str(e)}")
        return create_response(500, {'error': 'Failed to process grocery search', 'details': str(e)})

def handle_grocery_chat(event: Dict[str, Any]) -> Dict[str, Any]:
    """Handle conversational grocery chat"""
    try:
        # Parse request body
        body = json.loads(event.get('body', '{}'))
        message = body.get('message', '')
        session_id = body.get('session_id', str(uuid.uuid4()))
        
        if not message:
            return create_response(400, {'error': 'Message parameter is required'})
        
        # Call Bedrock Agent
        logger.info(f"Chat with agent {AGENT_ID}: {message}")
        
        response = bedrock_client.invoke_agent(
            agentId=AGENT_ID,
            agentAliasId=AGENT_ALIAS_ID,
            sessionId=session_id,
            inputText=message
        )
        
        # Process the response
        agent_response = process_agent_response(response)
        
        return create_response(200, {
            'message': message,
            'session_id': session_id,
            'response': agent_response,
            'agent_id': AGENT_ID
        })
        
    except Exception as e:
        logger.error(f"Error in grocery chat: {str(e)}")
        return create_response(500, {'error': 'Failed to process grocery chat', 'details': str(e)})

def process_agent_response(response: Dict[str, Any]) -> str:
    """Process Bedrock Agent response and extract text"""
    try:
        # Get the completion from the response
        completion = response.get('completion', '')
        
        if isinstance(completion, str):
            return completion
        
        # If completion is a stream, read it
        if hasattr(completion, 'read'):
            return completion.read().decode('utf-8')
        
        # Handle response body if it's an event stream
        response_text = ""
        event_stream = response.get('completion')
        
        if event_stream:
            for event in event_stream:
                if 'chunk' in event:
                    chunk = event['chunk']
                    if 'bytes' in chunk:
                        response_text += chunk['bytes'].decode('utf-8')
        
        return response_text if response_text else "No response from agent"
        
    except Exception as e:
        logger.error(f"Error processing agent response: {str(e)}")
        return f"Error processing response: {str(e)}"

def create_response(status_code: int, body: Dict[str, Any]) -> Dict[str, Any]:
    """Create standardized HTTP response"""
    return {
        'statusCode': status_code,
        'headers': {
            'Content-Type': 'application/json',
            'Access-Control-Allow-Origin': '*',
            'Access-Control-Allow-Methods': 'GET, POST, OPTIONS',
            'Access-Control-Allow-Headers': 'Content-Type, Authorization'
        },
        'body': json.dumps(body, ensure_ascii=False)
    }

# For local testing
if __name__ == "__main__":
    # Test event
    test_event = {
        'httpMethod': 'POST',
        'path': '/grocery/search',
        'body': json.dumps({
            'query': 'Find me organic tomatoes under 3 euros',
            'session_id': 'test-session-123'
        })
    }
    
    result = lambda_handler(test_event, None)
    print(json.dumps(result, indent=2, ensure_ascii=False))