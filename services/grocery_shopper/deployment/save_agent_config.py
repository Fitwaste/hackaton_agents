#!/usr/bin/env python3
"""
Simple script to examine current Bedrock agent and save configuration template
This script only examines and exports - no replication
"""

import boto3
import json
from datetime import datetime
from typing import Optional, Dict, Any

def examine_and_save_agent_config(agent_id: str, region: str = 'eu-west-3', profile: Optional[str] = None):
    """Examine agent configuration and save to template"""
    
    print(f"🔍 Examining Bedrock Agent: {agent_id}")
    print("=" * 60)
    
    # Initialize AWS clients
    if profile:
        session = boto3.Session(profile_name=profile)
    else:
        session = boto3.Session()
    
    bedrock_agent = session.client('bedrock-agent', region_name=region)
    sts = session.client('sts', region_name=region)
    account_id = sts.get_caller_identity()['Account']
    
    try:
        # Get agent details
        agent_response = bedrock_agent.get_agent(agentId=agent_id)
        agent = agent_response['agent']
        
        print(f"📋 Agent Information:")
        print(f"   Name: {agent['agentName']}")
        print(f"   ID: {agent['agentId']}")
        print(f"   Status: {agent['agentStatus']}")
        print(f"   Foundation Model: {agent['foundationModel']}")
        print(f"   Created: {agent['createdAt']}")
        print(f"   Updated: {agent['updatedAt']}")
        
        # Get agent instructions
        instructions = agent.get('instruction', 'No instructions found')
        print(f"   Instructions: {len(instructions)} characters")
        print()
        
        # Get agent aliases
        print(f"🏷️ Agent Aliases:")
        aliases_response = bedrock_agent.list_agent_aliases(agentId=agent_id)
        aliases = aliases_response.get('agentAliasSummaries', [])
        
        for alias in aliases:
            print(f"   • {alias['agentAliasName']} (ID: {alias['agentAliasId']}) - Status: {alias['agentAliasStatus']}")
        print()
        
        # Get knowledge bases (search all KBs in account if agent doesn't have associations)
        print(f"🧠 Knowledge Bases:")
        kb_associations = agent.get('knowledgeBases', [])
        knowledge_bases_info = []
        
        # If agent has KB associations, get those
        if kb_associations:
            for kb_assoc in kb_associations:
                kb_id = kb_assoc['knowledgeBaseId']
                
                # Get knowledge base details
                kb_response = bedrock_agent.get_knowledge_base(knowledgeBaseId=kb_id)
                kb = kb_response['knowledgeBase']
                
                # Get data sources
                data_sources_response = bedrock_agent.list_data_sources(knowledgeBaseId=kb_id)
                data_sources = data_sources_response.get('dataSourceSummaries', [])
                
                detailed_data_sources = []
                for ds in data_sources:
                    try:
                        ds_detail = bedrock_agent.get_data_source(
                            knowledgeBaseId=kb_id,
                            dataSourceId=ds['dataSourceId']
                        )
                        detailed_data_sources.append(ds_detail['dataSource'])
                    except Exception as e:
                        print(f"   Warning: Could not get details for data source {ds['dataSourceId']}: {e}")
                
                kb_info = {
                    'id': kb_id,
                    'name': kb['name'],
                    'status': kb['status'],
                    'description': kb.get('description', ''),
                    'knowledge_base_configuration': kb['knowledgeBaseConfiguration'],
                    'storage_configuration': kb['storageConfiguration'],
                    'role_arn': kb['roleArn'],
                    'data_sources': detailed_data_sources,
                    'created_at': str(kb['createdAt']),
                    'updated_at': str(kb['updatedAt']),
                    'associated_with_agent': True
                }
                
                knowledge_bases_info.append(kb_info)
                
                print(f"   • {kb['name']} (ID: {kb_id}) - ASSOCIATED WITH AGENT")
                print(f"     Status: {kb['status']}")
                print(f"     Description: {kb.get('description', 'No description')}")
                print(f"     Data Sources: {len(detailed_data_sources)}")
                
                # Show data source details
                for ds in detailed_data_sources:
                    print(f"       - {ds['name']} (Type: {ds['dataSourceConfiguration']['type']})")
        else:
            # If no associations, search for KBs that might be related
            print("   No knowledge bases directly associated with agent.")
            print("   Searching for available knowledge bases in account...")
            
            try:
                all_kbs_response = bedrock_agent.list_knowledge_bases()
                all_kbs = all_kbs_response.get('knowledgeBaseSummaries', [])
                
                # Look for KBs that might be related to grocery/food
                related_keywords = ['grocery', 'food', 'nutrition', 'product', agent['agentName'].lower()]
                
                for kb_summary in all_kbs:
                    kb_name_lower = kb_summary['name'].lower()
                    kb_desc_lower = kb_summary.get('description', '').lower()
                    
                    # Check if KB seems related
                    is_related = any(keyword in kb_name_lower or keyword in kb_desc_lower 
                                   for keyword in related_keywords)
                    
                    if is_related:
                        kb_id = kb_summary['knowledgeBaseId']
                        
                        # Get full KB details
                        kb_response = bedrock_agent.get_knowledge_base(knowledgeBaseId=kb_id)
                        kb = kb_response['knowledgeBase']
                        
                        # Get data sources
                        data_sources_response = bedrock_agent.list_data_sources(knowledgeBaseId=kb_id)
                        data_sources = data_sources_response.get('dataSourceSummaries', [])
                        
                        detailed_data_sources = []
                        for ds in data_sources:
                            try:
                                ds_detail = bedrock_agent.get_data_source(
                                    knowledgeBaseId=kb_id,
                                    dataSourceId=ds['dataSourceId']
                                )
                                detailed_data_sources.append(ds_detail['dataSource'])
                            except Exception as e:
                                print(f"   Warning: Could not get details for data source {ds['dataSourceId']}: {e}")
                        
                        kb_info = {
                            'id': kb_id,
                            'name': kb['name'],
                            'status': kb['status'],
                            'description': kb.get('description', ''),
                            'knowledge_base_configuration': kb['knowledgeBaseConfiguration'],
                            'storage_configuration': kb['storageConfiguration'],
                            'role_arn': kb['roleArn'],
                            'data_sources': detailed_data_sources,
                            'created_at': str(kb['createdAt']),
                            'updated_at': str(kb['updatedAt']),
                            'associated_with_agent': False,
                            'suggested_for_replication': True
                        }
                        
                        knowledge_bases_info.append(kb_info)
                        
                        print(f"   • {kb['name']} (ID: {kb_id}) - SUGGESTED (not associated)")
                        print(f"     Status: {kb['status']}")
                        print(f"     Description: {kb.get('description', 'No description')}")
                        print(f"     Data Sources: {len(detailed_data_sources)}")
                        
                        # Show data source details
                        for ds in detailed_data_sources:
                            print(f"       - {ds['name']} (Type: {ds['dataSourceConfiguration']['type']})")
                            if 'S3' in ds['dataSourceConfiguration']['type']:
                                s3_config = ds['dataSourceConfiguration'].get('s3Configuration', {})
                                bucket_arn = s3_config.get('bucketArn', 'N/A')
                                print(f"         S3 Bucket: {bucket_arn}")
                
            except Exception as e:
                print(f"   Could not search for knowledge bases: {e}")
        
        if not knowledge_bases_info:
            print("   No knowledge bases found or accessible.")
        print()
        
        # Get action groups (if any)
        print(f"⚡ Action Groups:")
        try:
            action_groups_response = bedrock_agent.list_agent_action_groups(agentId=agent_id)
            action_groups = action_groups_response.get('actionGroupSummaries', [])
            
            if action_groups:
                for ag in action_groups:
                    print(f"   • {ag['actionGroupName']} (ID: {ag['actionGroupId']}) - Status: {ag['actionGroupState']}")
            else:
                print("   No action groups configured ✅")
        except Exception as e:
            print(f"   Could not retrieve action groups: {e}")
        print()
        
        # Create comprehensive configuration template
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        template = {
            'metadata': {
                'export_timestamp': datetime.now().isoformat(),
                'source_agent_id': agent['agentId'],
                'source_agent_name': agent['agentName'],
                'source_region': region,
                'account_id': account_id,
                'export_purpose': 'Configuration backup and potential replication template',
                'replication_notes': {
                    'knowledge_bases_found': len(knowledge_bases_info),
                    'associated_kbs': len([kb for kb in knowledge_bases_info if kb.get('associated_with_agent', False)]),
                    'suggested_kbs': len([kb for kb in knowledge_bases_info if kb.get('suggested_for_replication', False)]),
                    'aliases_count': len(aliases),
                    'working_alias': 'X7SZ6FAGXS'  # The alias that works in your app
                }
            },
            'agent_config': {
                'name': agent['agentName'],
                'description': agent.get('description', ''),
                'foundation_model': agent['foundationModel'],
                'instructions': instructions,
                'idle_session_ttl_in_seconds': agent.get('idleSessionTTLInSeconds', 1800),
                'role_arn': agent['agentResourceRoleArn'],
                'replication_name_template': '${name}_replica_${timestamp}',
                'recommended_settings': {
                    'foundation_model_alternatives': [
                        'anthropic.claude-3-haiku-20240307-v1:0',
                        'anthropic.claude-3-sonnet-20240229-v1:0',
                        'amazon.nova-lite-v1:0'
                    ],
                    'session_ttl_options': [600, 1800, 3600]
                }
            },
            'knowledge_bases': knowledge_bases_info,
            'action_groups': action_groups if 'action_groups' in locals() else [],
            'aliases': [
                {
                    'name': alias['agentAliasName'],
                    'id': alias['agentAliasId'],
                    'status': alias['agentAliasStatus'],
                    'description': alias.get('description', ''),
                    'is_working_alias': alias['agentAliasId'] == 'X7SZ6FAGXS'
                }
                for alias in aliases
            ],
            'replication_guide': {
                'prerequisites': [
                    'AWS CLI configured with appropriate permissions',
                    'Bedrock service access enabled in target region',
                    'S3 buckets for knowledge base data (if applicable)',
                    'IAM roles for Bedrock agent and knowledge base operations'
                ],
                'steps': [
                    '1. Create IAM roles for agent and knowledge bases',
                    '2. Upload data to S3 if knowledge bases are used',
                    '3. Create knowledge bases and data sources',
                    '4. Create agent with configuration',
                    '5. Associate knowledge bases with agent',
                    '6. Create and test agent alias',
                    '7. Update application configuration with new agent details'
                ],
                'data_requirements': {
                    'knowledge_base_data': 'Check data/ and grocery_shopper/ directories for JSONL files',
                    'sample_queries': [
                        'What protein products are available?',
                        '¿Qué productos saludables tienes?',
                        'Find low-calorie snacks'
                    ]
                }
            }
        }
        
        # Save template to file
        output_file = f"agent_config_template_{agent['agentName']}_{timestamp}.json"
        with open(output_file, 'w') as f:
            json.dump(template, f, indent=2, default=str)
        
        print(f"💾 Configuration Template Saved:")
        print(f"   File: {output_file}")
        print(f"   Size: {len(json.dumps(template, default=str)):,} characters")
        print()
        
        # Create a comprehensive summary report
        summary_file = f"agent_summary_{agent['agentName']}_{timestamp}.md"
        with open(summary_file, 'w') as f:
            f.write(f"# Agent Configuration Summary\n\n")
            f.write(f"**Export Date:** {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n\n")
            
            f.write(f"## Agent Details\n")
            f.write(f"- **Name:** {agent['agentName']}\n")
            f.write(f"- **ID:** {agent['agentId']}\n")
            f.write(f"- **Status:** {agent['agentStatus']}\n")
            f.write(f"- **Foundation Model:** {agent['foundationModel']}\n")
            f.write(f"- **Region:** {region}\n")
            f.write(f"- **Account:** {account_id}\n\n")
            
            f.write(f"## Instructions\n")
            f.write(f"- **Length:** {len(instructions)} characters\n")
            f.write(f"- **Language:** Spanish grocery shopping assistant\n")
            f.write(f"- **Purpose:** Help customers find products using nutritional information\n")
            f.write(f"- **Preview:** {instructions[:200]}...\n\n")
            
            f.write(f"## Knowledge Bases ({len(knowledge_bases_info)})\n")
            if knowledge_bases_info:
                for kb in knowledge_bases_info:
                    status_icon = "✅" if kb.get('associated_with_agent') else "💡"
                    f.write(f"{status_icon} **{kb['name']}** (ID: {kb['id']})\n")
                    f.write(f"  - Status: {kb['status']}\n")
                    f.write(f"  - Associated: {'Yes' if kb.get('associated_with_agent') else 'Suggested'}\n")
                    f.write(f"  - Data Sources: {len(kb['data_sources'])}\n")
                    f.write(f"  - Description: {kb['description']}\n")
                    
                    # List data sources
                    for ds in kb['data_sources']:
                        f.write(f"    - {ds['name']} ({ds['dataSourceConfiguration']['type']})\n")
                        if 'S3' in ds['dataSourceConfiguration']['type']:
                            s3_config = ds['dataSourceConfiguration'].get('s3Configuration', {})
                            bucket_arn = s3_config.get('bucketArn', 'N/A')
                            f.write(f"      - S3 Bucket: {bucket_arn}\n")
                    f.write(f"\n")
            else:
                f.write(f"No knowledge bases found. You may need to:\n")
                f.write(f"1. Create knowledge bases with your grocery data\n")
                f.write(f"2. Associate them with your agent\n\n")
            
            f.write(f"## Aliases ({len(aliases)})\n")
            for alias in aliases:
                status_icon = "🟢" if alias['agentAliasId'] == 'X7SZ6FAGXS' else "⚪"
                f.write(f"{status_icon} **{alias['agentAliasName']}** (ID: {alias['agentAliasId']})\n")
                f.write(f"  - Status: {alias['agentAliasStatus']}\n")
                if alias['agentAliasId'] == 'X7SZ6FAGXS':
                    f.write(f"  - **Currently used in application** ✅\n")
                f.write(f"\n")
            
            f.write(f"## Data Files for Replication\n")
            f.write(f"To replicate this agent, you'll need these data files:\n")
            f.write(f"- `grocery_shopper/data/exports/focused_food_5000.json` - Product data\n")
            f.write(f"- `grocery_shopper/data/exports/sample_food_5000.csv` - Nutrition data\n")
            f.write(f"- Check `grocery_shopper/OpenFoodFacts_simple.ipynb` for data preparation\n\n")
            
            f.write(f"## Replication Steps\n")
            f.write(f"### Prerequisites\n")
            f.write(f"1. AWS CLI configured with Bedrock permissions\n")
            f.write(f"2. Target AWS account with Bedrock enabled\n")
            f.write(f"3. S3 bucket for knowledge base data\n")
            f.write(f"4. This repository cloned in target environment\n\n")
            
            f.write(f"### Step-by-Step Replication\n")
            f.write(f"```bash\n")
            f.write(f"# 1. Upload grocery data to S3\n")
            f.write(f"python3 upload_grocery_data.py --profile your-profile --region {region}\n\n")
            f.write(f"# 2. Deploy Bedrock infrastructure\n")
            f.write(f"python3 deploy_bedrock_agent.py \\\n")
            f.write(f"  --template-file {output_file} \\\n")
            f.write(f"  --profile your-profile \\\n")
            f.write(f"  --region {region}\n\n")
            f.write(f"# 3. Update application configuration\n")
            f.write(f"# Edit services/grocery_shopper/main.py\n")
            f.write(f"# Set AGENT_ID and AGENT_ALIAS_ID to new values\n")
            f.write(f"```\n\n")
            
            f.write(f"## Testing Your Replicated Agent\n")
            f.write(f"```bash\n")
            f.write(f"# Test locally\n")
            f.write(f"./test-local-python.py\n\n")
            f.write(f"# Test specific queries\n")
            f.write(f"curl -X POST http://localhost:8001/agent/query \\\n")
            f.write(f"  -H \"Content-Type: application/json\" \\\n")
            f.write(f"  -d '{{\n")
            f.write(f"    \"query\": \"What protein products are available?\",\n")
            f.write(f"    \"use_agent\": true\n")
            f.write(f"  }}'\n")
            f.write(f"```\n\n")
            
            f.write(f"## Files Generated\n")
            f.write(f"- Configuration Template: `{output_file}`\n")
            f.write(f"- Summary Report: `{summary_file}`\n\n")
            
            f.write(f"## Repository Structure for Replication\n")
            f.write(f"Key files needed for replication:\n")
            f.write(f"```\n")
            f.write(f"hackaton_agents/\n")
            f.write(f"├── {output_file}                    # This configuration\n")
            f.write(f"├── deploy_bedrock_agent.py          # Deployment script\n")
            f.write(f"├── upload_grocery_data.py           # Data upload script\n")
            f.write(f"├── services/grocery_shopper/        # Application service\n")
            f.write(f"├── grocery_shopper/data/exports/    # Sample data files\n")
            f.write(f"├── copilot/                         # Infrastructure as Code\n")
            f.write(f"└── requirements.txt                 # Python dependencies\n")
            f.write(f"```\n\n")
            
            f.write(f"## Support\n")
            f.write(f"- Check `BEDROCK_DEPLOYMENT_GUIDE.md` for detailed instructions\n")
            f.write(f"- Review `AWS_ARCHITECTURE_ANALYSIS.md` for system overview\n")
            f.write(f"- Use `./save_config.sh` to backup configurations\n")
            f.write(f"- Test with `./test-local-python.py` for local development\n")
        
        print(f"📋 Summary Report Saved:")
        print(f"   File: {summary_file}")
        print()
        
        print("✅ Agent configuration examination completed!")
        print()
        print("📁 Generated Files:")
        print(f"   1. {output_file} - Complete configuration template (JSON)")
        print(f"   2. {summary_file} - Human-readable summary (Markdown)")
        print()
        print("🎯 What you can do with these files:")
        print("   • Backup your agent configuration")
        print("   • Version control your agent setup")
        print("   • Replicate to other AWS accounts/regions")
        print("   • Compare with other agent configurations")
        print("   • Share configuration with team members")
        
        return {
            'template_file': output_file,
            'summary_file': summary_file,
            'agent_config': template
        }
        
    except Exception as e:
        print(f"❌ Error examining agent: {e}")
        raise

def main():
    """Main function"""
    import argparse
    
    parser = argparse.ArgumentParser(description='Examine Bedrock agent and save configuration template')
    parser.add_argument('--agent-id', required=True, help='Agent ID to examine')
    parser.add_argument('--region', default='eu-west-3', help='AWS region')
    parser.add_argument('--profile', help='AWS profile name')
    
    args = parser.parse_args()
    
    print("🔍 Bedrock Agent Configuration Examiner")
    print("=" * 50)
    
    try:
        result = examine_and_save_agent_config(
            agent_id=args.agent_id,
            region=args.region,
            profile=args.profile
        )
        
        return 0
        
    except Exception as e:
        print(f"\n❌ Examination failed: {e}")
        return 1

if __name__ == "__main__":
    exit(main())