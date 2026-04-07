"""Unit tests for Anthropic provider.

These tests require an Anthropic API key to run.
Set ANTHROPIC_API_KEY environment variable or skip these tests.
"""

import unittest
import os
from project.libllm import LibLLM, LLMConfig, TimeoutError


@unittest.skipUnless(os.environ.get('ANTHROPIC_API_KEY'), "ANTHROPIC_API_KEY not set")
class TestAnthropicProvider(unittest.TestCase):
    """Test Anthropic provider with real API."""
    
    def setUp(self):
        """Set up test fixtures."""
        self.config = LLMConfig(
            provider='anthropic',
            model='claude-3-5-haiku-20241022',
            timeout=30,
            provider_options={
                'api_key': os.environ.get('ANTHROPIC_API_KEY')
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
        self.assertIn('hello world', response['content'].lower())
    
    def test_chat_with_system_message(self):
        """Test chat with system message."""
        messages = [
            {'role': 'system', 'content': 'You are a helpful assistant.'},
            {'role': 'user', 'content': 'Hi'}
        ]
        response = self.llm.chat(messages)
        
        self.assertIn('content', response)
        self.assertIsInstance(response['content'], str)
    
    def test_chat_with_tools(self):
        """Test chat with tool definitions."""
        tools = [
            {
                'name': 'get_weather',
                'description': 'Get the weather for a location',
                'parameters': {
                    'type': 'object',
                    'properties': {
                        'location': {'type': 'string', 'description': 'City name'}
                    },
                    'required': ['location']
                }
            }
        ]
        
        messages = [
            {'role': 'user', 'content': 'What is the weather in Paris?'}
        ]
        response = self.llm.chat(messages, tools=tools)
        
        # Should either call the tool or respond with text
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
