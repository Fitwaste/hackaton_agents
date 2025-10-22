# services/exercises_planner/bedrock_agent.py
"""
Bedrock Agent integration for Exercises Planner
This module provides a Bedrock agent that uses a knowledge base with S3 storage
for intelligent exercise recommendations based on user preferences and context.
"""

import boto3
import uuid
import json
from typing import Dict, Any, Optional, List
import settings
from agent.util import invoke_agent_for_api, parse_exercise_recommendations


class ExercisesBedrockAgent:
    """
    Bedrock Agent wrapper for exercise recommendations using knowledge base.
    """
    
    def __init__(self):
        self.agent_id = settings.BEDROCK_AGENT_ID
        self.agent_alias_id = settings.BEDROCK_AGENT_ALIAS_ID
        self.region = settings.AWS_REGION
        self.profile = settings.AWS_PROFILE
        self.session = self._get_session()
        
        # Validate configuration
        if not self.agent_id:
            raise ValueError("BEDROCK_AGENT_ID must be set in environment variables")
    
    def _get_session(self) -> boto3.Session:
        """Get boto3 session with optional profile"""
        if self.profile:
            try:
                return boto3.Session(profile_name=self.profile)
            except Exception:
                pass
        return boto3.Session()
    
    def generate_session_id(self) -> str:
        """Generate a unique session ID for conversation tracking"""
        return str(uuid.uuid4())
    
    def build_exercise_prompt(self, profile: Dict[str, Any], preferences: Optional[str] = None) -> str:
        """
        Build a comprehensive prompt for exercise recommendations based on user profile.
        
        Args:
            profile: User profile with demographics, goals, experience, etc.
            preferences: Optional free-text preferences from user
        
        Returns:
            Formatted prompt string for the Bedrock agent
        """
        # Extract key information from profile
        age = profile.get('age', 30)
        sex = profile.get('sex', 'unknown')
        goal = profile.get('goal', 'maintain')
        experience = profile.get('experience', 'beginner')
        days_available = profile.get('days_available', [])
        injuries = profile.get('injuries', [])
        
        # Build the prompt
        prompt_parts = [
            f"I need exercise recommendations for a {age}-year-old {sex}.",
            f"Fitness goal: {goal}",
            f"Experience level: {experience}",
            f"Available training days: {', '.join(days_available) if days_available else 'flexible'}",
        ]
        
        if injuries:
            injury_text = ', '.join([inj for inj in injuries if inj.strip()])
            if injury_text:
                prompt_parts.append(f"Injuries/limitations to consider: {injury_text}")
        
        if preferences:
            prompt_parts.append(f"Additional preferences: {preferences}")
        
        prompt_parts.extend([
            "",
            "Please provide specific exercise recommendations including:",
            "- Exercise names and descriptions",
            "- Recommended duration and intensity",
            "- Exercise modality (strength, cardio, flexibility, etc.)",
            "- Any specific considerations for the user's profile",
            "",
            "Focus on exercises that match the user's experience level and goals."
        ])
        
        return "\n".join(prompt_parts)
    
    def get_exercise_recommendations(
        self, 
        profile: Dict[str, Any], 
        preferences: Optional[str] = None,
        session_id: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Get exercise recommendations using the Bedrock agent and knowledge base.
        
        Args:
            profile: User profile dictionary
            preferences: Optional free-text exercise preferences
            session_id: Optional session ID for conversation continuity
        
        Returns:
            Dictionary containing recommendations, metadata, and references
        """
        if not session_id:
            session_id = self.generate_session_id()
        
        # Build the prompt
        prompt = self.build_exercise_prompt(profile, preferences)
        
        try:
            # Invoke the Bedrock agent
            result = invoke_agent_for_api(
                agentId=self.agent_id,
                agentAliasId=self.agent_alias_id,
                inputText=prompt,
                sessionId=session_id,
                enableTrace=True,
                session=self.session
            )
            
            # Parse the response to extract structured exercise data
            exercises = parse_exercise_recommendations(result["response"])
            
            return {
                "exercises": exercises,
                "raw_response": result["response"],
                "session_id": result["session_id"],
                "knowledge_base_references": result.get("knowledge_base_references", []),
                "status": "success",
                "agent_used": True,
                "metadata": {
                    "agent_id": self.agent_id,
                    "prompt_length": len(prompt),
                    "response_length": len(result["response"]),
                    "num_kb_references": len(result.get("knowledge_base_references", []))
                }
            }
            
        except Exception as e:
            return {
                "exercises": [],
                "error": str(e),
                "status": "error",
                "agent_used": False,
                "session_id": session_id
            }
    
    def search_exercises(
        self, 
        query: str, 
        session_id: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Search for specific exercises using natural language query.
        
        Args:
            query: Natural language search query
            session_id: Optional session ID
        
        Returns:
            Search results from the knowledge base
        """
        if not session_id:
            session_id = self.generate_session_id()
        
        search_prompt = f"""
        Search for exercises related to: {query}
        
        Please provide specific exercise information including names, descriptions, 
        equipment needed, difficulty level, and any relevant details from the knowledge base.
        """
        
        try:
            result = invoke_agent_for_api(
                agentId=self.agent_id,
                agentAliasId=self.agent_alias_id,
                inputText=search_prompt,
                sessionId=session_id,
                enableTrace=True,
                session=self.session
            )
            
            exercises = parse_exercise_recommendations(result["response"])
            
            return {
                "exercises": exercises,
                "query": query,
                "response": result["response"],
                "session_id": result["session_id"],
                "knowledge_base_references": result.get("knowledge_base_references", []),
                "status": "success"
            }
            
        except Exception as e:
            return {
                "exercises": [],
                "query": query,
                "error": str(e),
                "status": "error",
                "session_id": session_id
            }
    
    def health_check(self) -> Dict[str, Any]:
        """
        Check if the Bedrock agent is available and responding.
        
        Returns:
            Health check status and basic information
        """
        try:
            # Simple test query
            result = invoke_agent_for_api(
                agentId=self.agent_id,
                agentAliasId=self.agent_alias_id,
                inputText="Hello, are you ready to help with exercise recommendations?",
                sessionId=self.generate_session_id(),
                enableTrace=False,
                session=self.session
            )
            
            return {
                "status": "healthy",
                "agent_id": self.agent_id,
                "agent_alias_id": self.agent_alias_id,
                "region": self.region,
                "response_received": bool(result.get("response")),
                "message": "Bedrock agent is responding correctly"
            }
            
        except Exception as e:
            return {
                "status": "unhealthy",
                "agent_id": self.agent_id,
                "agent_alias_id": self.agent_alias_id,
                "region": self.region,
                "error": str(e),
                "message": "Bedrock agent is not responding"
            }


# Global instance (initialized when USE_BEDROCK_AGENT is True)
_bedrock_agent_instance = None

def get_bedrock_agent() -> Optional[ExercisesBedrockAgent]:
    """
    Get the global Bedrock agent instance.
    
    Returns:
        ExercisesBedrockAgent instance if configured, None otherwise
    """
    global _bedrock_agent_instance
    
    if not settings.USE_BEDROCK_AGENT:
        return None
    
    if _bedrock_agent_instance is None:
        try:
            _bedrock_agent_instance = ExercisesBedrockAgent()
        except Exception as e:
            print(f"Failed to initialize Bedrock agent: {e}")
            return None
    
    return _bedrock_agent_instance


def is_bedrock_agent_available() -> bool:
    """
    Check if Bedrock agent is available and configured.
    
    Returns:
        True if agent is available, False otherwise
    """
    return settings.USE_BEDROCK_AGENT and bool(settings.BEDROCK_AGENT_ID)