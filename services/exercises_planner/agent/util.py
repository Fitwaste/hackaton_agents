# services/exercises_planner/agent/util.py
# Bedrock Agent utilities for Exercises Planner

import boto3
import textwrap
import json
from typing import Dict, Any, Optional, List

# Use eu-west-1 region to match the exercises service deployment
region_name = 'eu-west-1'

def invoke_agent(agentId: str, agentAliasId: str, inputText: str, sessionId: str, enableTrace: bool = False,
                 endSession: bool = False, width: int = 70, session=None):
    """
    Invoke a Bedrock agent with the given parameters.
    
    Args:
        agentId: The ID of the Bedrock agent
        agentAliasId: The alias ID for the agent
        inputText: The user's input text/query
        sessionId: Session ID for conversation continuity
        enableTrace: Whether to enable detailed tracing
        endSession: Whether to end the session after this call
        width: Width for text wrapping in console output
        session: Optional boto3 session (if None, creates default)
    
    Returns:
        Tuple of (agent_response, traces)
    """
    # Use provided session or create a new one
    if session is None:
        session = boto3.Session()
    
    bedrock_agent_runtime = session.client(
        service_name='bedrock-agent-runtime', 
        region_name=region_name
    )

    response = bedrock_agent_runtime.invoke_agent(
        agentId=agentId,
        agentAliasId=agentAliasId,
        sessionId=sessionId,
        inputText=inputText,
        endSession=endSession,
        enableTrace=enableTrace
    )

    event_stream = response["completion"]
    agent_response = ""
    traces = []

    print(f"User: {textwrap.fill(inputText, width=width)}\n")
    print("Agent:", end=" ", flush=True)

    for event in event_stream:
        if 'chunk' in event:
            chunk_text = event['chunk'].get('bytes', b'').decode('utf-8')
            if not enableTrace:  # Only print chunks if trace is not enabled
                print(textwrap.fill(chunk_text, width=width, subsequent_indent='       '), end='', flush=True)
            agent_response += chunk_text
        elif 'trace' in event and enableTrace:
            trace = event['trace']
            traces.append(trace)

            if 'trace' in trace:
                trace_details = trace['trace']

                if 'orchestrationTrace' in trace_details:
                    orch_trace = trace_details['orchestrationTrace']

                    if 'invocationInput' in orch_trace:
                        inv_input = orch_trace['invocationInput']
                        print("\nInvocation Input:")
                        print(f"  Type: {inv_input.get('invocationType', 'N/A')}")
                        if 'actionGroupInvocationInput' in inv_input:
                            agi = inv_input['actionGroupInvocationInput']
                            print(f"  Action Group: {agi.get('actionGroupName', 'N/A')}")
                            print(f"  Function: {agi.get('function', 'N/A')}")
                            print(f"  Parameters: {agi.get('parameters', 'N/A')}")

                    if 'rationale' in orch_trace:
                        thought = orch_trace['rationale']['text']
                        print(f"\nAgent's thought process:")
                        print(textwrap.fill(thought, width=width, initial_indent='  ', subsequent_indent='  '))

                    if 'observation' in orch_trace:
                        obs = orch_trace['observation']
                        print("\nObservation:")
                        print(f"  Type: {obs.get('type', 'N/A')}")
                        if 'actionGroupInvocationOutput' in obs:
                            print(f"  Action Group Output: {obs['actionGroupInvocationOutput'].get('text', 'N/A')}")
                        if 'knowledgeBaseLookupOutput' in obs:
                            print("  Knowledge Base Lookup:")
                            for ref in obs['knowledgeBaseLookupOutput'].get('retrievedReferences', []):
                                print(f"    - {ref['content'].get('text', 'N/A')[:50]}...")
                        if 'finalResponse' in obs:
                            final_response = obs['finalResponse']['text']
                            print(f"\nFinal response:")
                            print(
                                textwrap.fill(final_response, width=width, initial_indent='  ', subsequent_indent='  '))

                if 'guardrailTrace' in trace_details:
                    guard_trace = trace_details['guardrailTrace']
                    print("\nGuardrail Trace:")
                    print(f"  Action: {guard_trace.get('action', 'N/A')}")

    print(f"\n\nSession ID: {response.get('sessionId')}")
    return agent_response.strip(), traces


def invoke_agent_for_api(agentId: str, agentAliasId: str, inputText: str, sessionId: str, 
                        enableTrace: bool = True, session=None) -> Dict[str, Any]:
    """
    Invoke Bedrock agent and return structured response for API use.
    
    Args:
        agentId: The ID of the Bedrock agent
        agentAliasId: The alias ID for the agent
        inputText: The user's input text/query
        sessionId: Session ID for conversation continuity
        enableTrace: Whether to enable detailed tracing
        session: Optional boto3 session
    
    Returns:
        Dict containing response, session_id, traces, and status
    """
    if session is None:
        session = boto3.Session()
    
    bedrock_agent_runtime = session.client(
        service_name='bedrock-agent-runtime', 
        region_name=region_name
    )

    response = bedrock_agent_runtime.invoke_agent(
        agentId=agentId,
        agentAliasId=agentAliasId,
        sessionId=sessionId,
        inputText=inputText,
        endSession=False,
        enableTrace=enableTrace
    )

    event_stream = response["completion"]
    agent_response = ""
    traces = []
    knowledge_base_refs = []

    for event in event_stream:
        if 'chunk' in event:
            chunk_text = event['chunk'].get('bytes', b'').decode('utf-8')
            agent_response += chunk_text
        elif 'trace' in event:
            trace = event['trace']
            traces.append(trace)
            
            # Extract knowledge base references if available
            if 'trace' in trace:
                trace_details = trace['trace']
                if 'orchestrationTrace' in trace_details:
                    orch_trace = trace_details['orchestrationTrace']
                    if 'observation' in orch_trace:
                        obs = orch_trace['observation']
                        if 'knowledgeBaseLookupOutput' in obs:
                            for ref in obs['knowledgeBaseLookupOutput'].get('retrievedReferences', []):
                                knowledge_base_refs.append({
                                    'content': ref['content'].get('text', ''),
                                    'location': ref.get('location', {}),
                                    'metadata': ref.get('metadata', {})
                                })

    return {
        "response": agent_response.strip(),
        "session_id": sessionId,
        "traces": traces,
        "knowledge_base_references": knowledge_base_refs,
        "status": "success"
    }


def parse_exercise_recommendations(agent_response: str) -> List[Dict[str, Any]]:
    """
    Parse the agent's response to extract structured exercise recommendations.
    
    Args:
        agent_response: The raw response text from the Bedrock agent
    
    Returns:
        List of exercise recommendations with structured data
    """
    exercises = []
    
    try:
        # Try to parse JSON if the response contains it
        if '{' in agent_response and '}' in agent_response:
            # Extract JSON portions
            import re
            json_matches = re.findall(r'\{[^{}]*\}', agent_response)
            for match in json_matches:
                try:
                    exercise_data = json.loads(match)
                    exercises.append(exercise_data)
                except json.JSONDecodeError:
                    continue
        
        # If no JSON found, parse text format
        if not exercises:
            lines = agent_response.split('\n')
            current_exercise = {}
            
            for line in lines:
                line = line.strip()
                if line.startswith('Exercise:') or line.startswith('Name:'):
                    if current_exercise:
                        exercises.append(current_exercise)
                    current_exercise = {'name': line.split(':', 1)[1].strip()}
                elif line.startswith('Duration:'):
                    current_exercise['duration_min'] = line.split(':', 1)[1].strip()
                elif line.startswith('Intensity:'):
                    current_exercise['intensity'] = line.split(':', 1)[1].strip()
                elif line.startswith('Modality:'):
                    current_exercise['modality'] = line.split(':', 1)[1].strip()
                elif line.startswith('Description:'):
                    current_exercise['description'] = line.split(':', 1)[1].strip()
            
            if current_exercise:
                exercises.append(current_exercise)
    
    except Exception as e:
        # Fallback: return raw response as single exercise
        exercises = [{
            'name': 'Exercise Recommendation',
            'description': agent_response,
            'modality': 'mixed',
            'duration_min': 45
        }]
    
    return exercises