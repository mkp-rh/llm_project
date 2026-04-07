"""Unit tests for Cursor provider.

These tests use the local cursor agent binary.
"""

import unittest
import os
import sys

# Add project root to path
project_root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, project_root)

from libllm import LibLLM, LLMConfig, TimeoutError


@unittest.skipUnless(os.environ.get('CURSOR_API_KEY') and os.path.exists('/root/.local/bin/agent'), 
                     "Cursor agent not available")
class TestCursorProvider(unittest.TestCase):
    """Test Cursor provider with local agent."""
    
    def setUp(self):
        """Set up test fixtures."""
        self.config = LLMConfig(
            provider='cursor',
            model='claude-4.5-sonnet',
            timeout=120,  # Cursor agent with tools can be slow
            provider_options={
                'agent_path': '/root/.local/bin/agent',
                'api_key': os.environ.get('CURSOR_API_KEY')
            }
        )
        self.llm = LibLLM.create(self.config)
    
    def test_simple_chat(self):
        """Test simple chat completion."""
        messages = [
            {'role': 'user', 'content': 'Say "Hello World" and nothing else.'}
        ]
        response = self.llm.chat(messages)
        
        self.assertIn('content', response)
        self.assertIn('tool_calls', response)
        self.assertIsInstance(response['content'], str)
        self.assertIsInstance(response['tool_calls'], list)
    
    def test_tool_call_extraction(self):
        """Test extraction of tool calls from response."""
        tools = [
            {
                'name': 'calculator',
                'description': 'Perform calculations',
                'parameters': {
                    'type': 'object',
                    'properties': {
                        'operation': {'type': 'string'},
                        'a': {'type': 'number'},
                        'b': {'type': 'number'}
                    },
                    'required': ['operation', 'a', 'b']
                }
            }
        ]
        
        messages = [
            {'role': 'user', 'content': 'Calculate 5 + 3 using the calculator tool'}
        ]
        response = self.llm.chat(messages, tools=tools)
        
        self.assertIn('content', response)
        self.assertIn('tool_calls', response)
    
    def test_unified_response_format(self):
        """Test that response follows unified format."""
        messages = [{'role': 'user', 'content': 'Hi'}]
        response = self.llm.chat(messages)
        
        # Check all required keys exist
        self.assertIn('thoughts', response)
        self.assertIn('content', response)
        self.assertIn('tool_calls', response)
        
        # Check types
        self.assertIsInstance(response['content'], str)
        self.assertIsInstance(response['tool_calls'], list)


if __name__ == '__main__':
    unittest.main()
