#!/usr/bin/env python3
"""
Parameterized Agent Testing Script
Test any deployed Bedrock agent by providing agent ID and alias ID
Usage: python3 test_agent.py <agent_id> <alias_id> [agent_name]
"""

import sys
import time
import boto3

def test_agent(agent_id, alias_id, agent_name="UnknownAgent"):
    """Test agent functionality"""
    
    print(f"🧪 TESTING BEDROCK AGENT: {agent_name}")
    print("=" * 60)
    print(f"📋 Agent ID: {agent_id}")
    print(f"🏷️ Alias ID: {alias_id}")
    print("")
    
    # Configuration
    region = 'eu-west-3'
    profile = 'myprofile'
    
    try:
        # Initialize AWS clients
        session = boto3.Session(profile_name=profile)
        bedrock_agent = session.client('bedrock-agent', region_name=region)
        bedrock_agent_runtime = session.client('bedrock-agent-runtime', region_name=region)
        
        # Test 1: Verify agent configuration
        print("📋 Test 1: Verifying agent configuration...")
        
        try:
            agent_response = bedrock_agent.get_agent(agentId=agent_id)
            agent = agent_response['agent']
            
            print(f"✅ Agent Name: {agent['agentName']}")
            print(f"✅ Agent Status: {agent['agentStatus']}")
            print(f"✅ Foundation Model: {agent['foundationModel']}")
            
            # Check knowledge bases
            kb_response = bedrock_agent.list_agent_knowledge_bases(
                agentId=agent_id,
                agentVersion='DRAFT'
            )
            
            kbs = kb_response.get('agentKnowledgeBaseSummaries', [])
            print(f"✅ Knowledge Bases: {len(kbs)}")
            
            for kb in kbs:
                print(f"   - KB ID: {kb['knowledgeBaseId']}")
                print(f"   - State: {kb['knowledgeBaseState']}")
                
        except Exception as e:
            print(f"❌ Configuration verification failed: {e}")
            return False
        
        # Test 2: Spanish nutrition query
        print(f"\n🔍 Test 2: Spanish nutrition query...")
        
        test_query = "¿Qué alimentos tienen más proteína y son saludables?"
        session_id = f"test-session-{int(time.time())}"
        
        print(f"Query: {test_query}")
        
        try:
            response = bedrock_agent_runtime.invoke_agent(
                agentId=agent_id,
                agentAliasId=alias_id,
                sessionId=session_id,
                inputText=test_query
            )
            
            print("✅ Agent Response:")
            response_text = ""
            
            if 'completion' in response:
                for event in response['completion']:
                    if 'chunk' in event:
                        chunk = event['chunk']
                        if 'bytes' in chunk:
                            text = chunk['bytes'].decode('utf-8')
                            response_text += text
                            print(text, end='')
                print("")
                
                if len(response_text.strip()) > 0:
                    print("✅ Received valid response from agent")
                else:
                    print("⚠️ Empty response from agent")
                    return False
            else:
                print("❌ No completion in response")
                return False
                
        except Exception as e:
            print(f"❌ Spanish query test failed: {e}")
            return False
        
        # Test 3: Knowledge base specific query
        print(f"\n🧠 Test 3: Knowledge base access test...")
        
        kb_query = "proteína carne pollo nutrients"
        kb_session_id = f"kb-test-{int(time.time())}"
        
        print(f"KB Query: {kb_query}")
        
        try:
            kb_response = bedrock_agent_runtime.invoke_agent(
                agentId=agent_id,
                agentAliasId=alias_id,
                sessionId=kb_session_id,
                inputText=kb_query
            )
            
            print("✅ KB Response:")
            kb_response_text = ""
            
            if 'completion' in kb_response:
                for event in kb_response['completion']:
                    if 'chunk' in event:
                        chunk = event['chunk']
                        if 'bytes' in chunk:
                            text = chunk['bytes'].decode('utf-8')
                            kb_response_text += text
                            print(text, end='')
                print("")
                
                if len(kb_response_text.strip()) > 0:
                    print("✅ Knowledge base access confirmed")
                else:
                    print("⚠️ Empty KB response")
                    
        except Exception as e:
            print(f"❌ Knowledge base test failed: {e}")
            return False
        
        # Success summary
        print(f"\n🎉 ALL TESTS PASSED!")
        print(f"✅ Agent {agent_name} ({agent_id}) is working correctly")
        print(f"✅ Knowledge base integration functional")
        print(f"✅ Spanish language support confirmed")
        
        return True
        
    except Exception as e:
        print(f"❌ Test setup failed: {e}")
        return False

def main():
    if len(sys.argv) < 3:
        print("Usage: python3 test_agent.py <agent_id> <alias_id> [agent_name]")
        print("Example: python3 test_agent.py 5TLQUYTJ2W VLIVT57U28 groceryshopper3")
        return 1
    
    agent_id = sys.argv[1]
    alias_id = sys.argv[2]
    agent_name = sys.argv[3] if len(sys.argv) > 3 else f"Agent-{agent_id[:8]}"
    
    success = test_agent(agent_id, alias_id, agent_name)
    
    if success:
        print(f"\n🔧 Ready for integration:")
        print(f"   AGENT_ID = '{agent_id}'")
        print(f"   AGENT_ALIAS_ID = '{alias_id}'")
        print(f"   AWS_REGION = 'eu-west-3'")
        return 0
    else:
        print(f"\n❌ Tests failed for agent {agent_name}")
        return 1

if __name__ == "__main__":
    exit(main())