"""Dummy provider for testing."""

import json
from typing import List, Dict, Any, Optional
from ..base import LibLLM, Response, ToolCall, TimeoutError


class DummyProvider(LibLLM):
    """Dummy provider for testing.
    
    Returns predefined responses based on keywords in the user's last message.
    """
    
    def __init__(self, config):
        """Initialize Dummy provider.
        
        Args:
            config: LLMConfig with provider_options containing:
                - script: Dict mapping keywords to response dicts
                  Format: {
                      "keyword": {
                          "content": "response text",
                          "tool_calls": [{"name": "tool", "arguments": {...}}],  # optional
                          "thoughts": "thinking text"  # optional
                      }
                  }
        """
        self.config = config
        self.script = config.provider_options.get('script', {})
        
        if not isinstance(self.script, dict):
            raise ValueError("Dummy provider requires 'script' dict in provider_options")
    
    def chat(self, messages: List[Dict[str, str]], tools: Optional[List[Dict[str, Any]]] = None) -> Dict[str, Any]:
        """Return a predefined response based on keyword matching.
        
        Searches for keywords in the last user message and returns the matching response.
        """
        # Get the last user message
        last_user_msg = None
        for msg in reversed(messages):
            if msg['role'] == 'user':
                last_user_msg = msg['content']
                break
        
        if not last_user_msg:
            return {
                'thoughts': None,
                'content': 'No user message found',
                'tool_calls': []
            }
        
        # Find matching keyword
        matched_response = None
        for keyword, response_def in self.script.items():
            if keyword.lower() in last_user_msg.lower():
                matched_response = response_def
                break
        
        if matched_response is None:
            # No keyword matched, return default
            return {
                'thoughts': None,
                'content': f'[Dummy] No keyword matched in: {last_user_msg[:100]}',
                'tool_calls': []
            }
        
        # Build response from script
        tool_calls = []
        if 'tool_calls' in matched_response:
            for idx, tc in enumerate(matched_response['tool_calls']):
                tool_calls.append({
                    'id': tc.get('id', f"dummy_call_{idx}"),
                    'name': tc['name'],
                    'arguments': tc.get('arguments', {})
                })
        
        return {
            'thoughts': matched_response.get('thoughts'),
            'content': matched_response.get('content', ''),
            'tool_calls': tool_calls
        }
