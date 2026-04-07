"""Unit tests for Gemini provider.

These tests require a Google API key to run.
Set GOOGLE_API_KEY environment variable or skip these tests.
"""

import unittest
import os
from project.libllm import LibLLM, LLMConfig, TimeoutError


@unittest.skipUnless(os.environ.get('GOOGLE_API_KEY'), "GOOGLE_API_KEY not set")
class TestGeminiProvider(unittest.TestCase):
    """Test Gemini provider with real API."""
    
    def setUp(self):
        """Set up test fixtures."""
        self.config = LLMConfig(
            provider='gemini',
            model='gemini-2.0-flash-exp',
            timeout=30,
            provider_options={
                'api_key': os.environ.get('GOOGLE_API_KEY')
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
