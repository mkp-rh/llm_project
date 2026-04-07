"""Unit tests for DummyProvider."""

import unittest
from project.libllm import LibLLM, LLMConfig


class TestDummyProvider(unittest.TestCase):
    """Test DummyProvider functionality."""
    
    def setUp(self):
        """Set up test fixtures."""
        self.script = {
            'hello': {
                'content': 'Hello! How can I help you?',
                'thoughts': 'User greeted me'
            },
            'calculate': {
                'content': 'I will calculate that for you.',
                'tool_calls': [
                    {
                        'name': 'calculator',
                        'arguments': {'operation': 'add', 'a': 2, 'b': 3}
                    }
                ]
            },
            'search': {
                'content': 'Searching for information...',
                'tool_calls': [
                    {
                        'name': 'web_search',
                        'arguments': {'query': 'test query'}
                    }
                ]
            }
        }
        
        self.config = LLMConfig(
            provider='dummy',
            model='test-model',
            provider_options={'script': self.script}
        )
        self.llm = LibLLM.create(self.config)
    
    def test_simple_keyword_match(self):
        """Test simple keyword matching."""
        messages = [
            {'role': 'user', 'content': 'hello there'}
        ]
        response = self.llm.chat(messages)
        
        self.assertEqual(response['content'], 'Hello! How can I help you?')
        self.assertEqual(response['thoughts'], 'User greeted me')
        self.assertEqual(response['tool_calls'], [])
    
    def test_tool_call_response(self):
        """Test response with tool calls."""
        messages = [
            {'role': 'user', 'content': 'please calculate 2 + 3'}
        ]
        response = self.llm.chat(messages)
        
        self.assertEqual(response['content'], 'I will calculate that for you.')
        self.assertEqual(len(response['tool_calls']), 1)
        self.assertEqual(response['tool_calls'][0]['name'], 'calculator')
        self.assertEqual(response['tool_calls'][0]['arguments']['operation'], 'add')
    
    def test_no_keyword_match(self):
        """Test response when no keyword matches."""
        messages = [
            {'role': 'user', 'content': 'random unmatched text'}
        ]
        response = self.llm.chat(messages)
        
        self.assertIn('No keyword matched', response['content'])
        self.assertEqual(response['tool_calls'], [])
    
    def test_case_insensitive_matching(self):
        """Test that keyword matching is case insensitive."""
        messages = [
            {'role': 'user', 'content': 'HELLO WORLD'}
        ]
        response = self.llm.chat(messages)
        
        self.assertEqual(response['content'], 'Hello! How can I help you?')
    
    def test_with_conversation_history(self):
        """Test with multiple messages (should use last user message)."""
        messages = [
            {'role': 'system', 'content': 'You are a helpful assistant'},
            {'role': 'user', 'content': 'random text'},
            {'role': 'assistant', 'content': 'I see'},
            {'role': 'user', 'content': 'hello'}
        ]
        response = self.llm.chat(messages)
        
        self.assertEqual(response['content'], 'Hello! How can I help you?')
    
    def test_unified_response_format(self):
        """Test that response follows unified format."""
        messages = [{'role': 'user', 'content': 'hello'}]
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
