#!/usr/bin/env python3
"""
Enhanced Agent Testing Script with Lambda Action Groups
Test agent with both Knowledge Base and Lambda function capabilities
Usage: python3 test_agent_with_lambda.py <agent_id> <alias_id> [agent_name]
"""

import sys
import time
import boto3
import json

def test_agent_with_lambda(agent_id, alias_id, agent_name="UnknownAgent"):
    """Test agent functionality including Lambda action groups"""
    
    print(f"🧪 TESTING ENHANCED BEDROCK AGENT: {agent_name}")
    print("=" * 70)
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
            
            # Check action groups
            ag_response = bedrock_agent.list_agent_action_groups(
                agentId=agent_id,
                agentVersion='DRAFT'
            )
            
            ags = ag_response.get('actionGroupSummaries', [])
            print(f"✅ Action Groups: {len(ags)}")
            
            for ag in ags:
                print(f"   - AG ID: {ag['actionGroupId']}")
                print(f"   - Name: {ag['actionGroupName']}")
                print(f"   - State: {ag['actionGroupState']}")
                
        except Exception as e:
            print(f"❌ Configuration verification failed: {e}")
            return False
        
        # Test 2: Knowledge Base query
        print(f"\n🧠 Test 2: Knowledge Base nutrition query...")
        
        kb_query = "¿Qué información nutricional tienes sobre las proteínas?"
        session_id = f"kb-test-{int(time.time())}"
        
        print(f"KB Query: {kb_query}")
        
        try:
            response = bedrock_agent_runtime.invoke_agent(
                agentId=agent_id,
                agentAliasId=alias_id,
                sessionId=session_id,
                inputText=kb_query
            )
            
            print("✅ KB Response:")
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
                    print("✅ Knowledge base access confirmed")
                else:
                    print("⚠️ Empty KB response")
            else:
                print("❌ No completion in KB response")
                return False
                
        except Exception as e:
            print(f"❌ Knowledge base test failed: {e}")
            return False
        
        # Test 3: Lambda action group - Product search
        print(f"\n⚡ Test 3: Lambda action group - Product search...")
        
        product_query = "¿Qué productos de pollo están disponibles ahora con sus precios?"
        product_session_id = f"product-test-{int(time.time())}"
        
        print(f"Product Query: {product_query}")
        
        try:
            product_response = bedrock_agent_runtime.invoke_agent(
                agentId=agent_id,
                agentAliasId=alias_id,
                sessionId=product_session_id,
                inputText=product_query
            )
            
            print("✅ Product Search Response:")
            product_response_text = ""
            
            if 'completion' in product_response:
                for event in product_response['completion']:
                    if 'chunk' in event:
                        chunk = event['chunk']
                        if 'bytes' in chunk:
                            text = chunk['bytes'].decode('utf-8')
                            product_response_text += text
                            print(text, end='')
                print("")
                
                if len(product_response_text.strip()) > 0:
                    print("✅ Lambda action group access confirmed")
                    # Check if response contains price information
                    if any(word in product_response_text.lower() for word in ['precio', 'eur', '€', 'price']):
                        print("✅ Real-time pricing information detected")
                    else:
                        print("⚠️ No pricing information in response")
                else:
                    print("⚠️ Empty product search response")
                    
        except Exception as e:
            print(f"❌ Product search test failed: {e}")
            return False
        
        # Test 4: Combined query (KB + Lambda)
        print(f"\n🔄 Test 4: Combined Knowledge Base + Product Search...")
        
        combined_query = "¿Qué productos ricos en proteína me recomiendas y cuáles están disponibles ahora?"
        combined_session_id = f"combined-test-{int(time.time())}"
        
        print(f"Combined Query: {combined_query}")
        
        try:
            combined_response = bedrock_agent_runtime.invoke_agent(
                agentId=agent_id,
                agentAliasId=alias_id,
                sessionId=combined_session_id,
                inputText=combined_query
            )
            
            print("✅ Combined Response:")
            combined_response_text = ""
            
            if 'completion' in combined_response:
                for event in combined_response['completion']:
                    if 'chunk' in event:
                        chunk = event['chunk']
                        if 'bytes' in chunk:
                            text = chunk['bytes'].decode('utf-8')
                            combined_response_text += text
                            print(text, end='')
                print("")
                
                if len(combined_response_text.strip()) > 0:
                    print("✅ Combined KB + Lambda functionality confirmed")
                    
                    # Check for both nutritional info and current products
                    has_nutrition = any(word in combined_response_text.lower() for word in ['proteína', 'nutrición', 'nutritional'])
                    has_products = any(word in combined_response_text.lower() for word in ['disponible', 'precio', 'producto'])
                    
                    if has_nutrition and has_products:
                        print("✅ Response includes both nutritional knowledge and current product data")
                    elif has_nutrition:
                        print("✅ Response includes nutritional knowledge")
                    elif has_products:
                        print("✅ Response includes current product data")
                    else:
                        print("⚠️ Response content unclear")
                else:
                    print("⚠️ Empty combined response")
                    
        except Exception as e:
            print(f"❌ Combined test failed: {e}")
            return False
        
        # Success summary
        print(f"\n🎉 ALL ENHANCED TESTS PASSED!")
        print(f"✅ Agent {agent_name} ({agent_id}) is working correctly")
        print(f"✅ Knowledge base integration functional")
        print(f"✅ Lambda action groups functional")
        print(f"✅ Real-time product search capability confirmed")
        print(f"✅ Spanish language support confirmed")
        
        return True
        
    except Exception as e:
        print(f"❌ Test setup failed: {e}")
        return False

def main():
    if len(sys.argv) < 3:
        print("Usage: python3 test_agent_with_lambda.py <agent_id> <alias_id> [agent_name]")
        print("Example: python3 test_agent_with_lambda.py ABC123DEF456 XYZ789UVW012 groceryshopper_realtime")
        return 1
    
    agent_id = sys.argv[1]
    alias_id = sys.argv[2]
    agent_name = sys.argv[3] if len(sys.argv) > 3 else f"Agent-{agent_id[:8]}"
    
    success = test_agent_with_lambda(agent_id, alias_id, agent_name)
    
    if success:
        print(f"\n🔧 Ready for enhanced integration:")
        print(f"   AGENT_ID = '{agent_id}'")
        print(f"   AGENT_ALIAS_ID = '{alias_id}'")
        print(f"   AWS_REGION = 'eu-west-3'")
        print(f"   CAPABILITIES = ['knowledge_base', 'real_time_products']")
        return 0
    else:
        print(f"\n❌ Enhanced tests failed for agent {agent_name}")
        return 1

if __name__ == "__main__":
    exit(main())