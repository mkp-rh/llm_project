"""Unit tests for LibLLM base functionality."""

import unittest
from project.libllm import LibLLM, LLMConfig, TimeoutError


class TestLLMConfig(unittest.TestCase):
    """Test LLMConfig class."""
    
    def test_valid_config(self):
        """Test creating a valid config."""
        config = LLMConfig(
            provider='openai',
            model='gpt-4',
            timeout=300
        )
        self.assertEqual(config.provider, 'openai')
        self.assertEqual(config.model, 'gpt-4')
        self.assertEqual(config.timeout, 300)
    
    def test_invalid_provider(self):
        """Test that invalid provider raises error."""
        with self.assertRaises(ValueError):
            LLMConfig(provider='invalid', model='test')
    
    def test_invalid_timeout(self):
        """Test that invalid timeout raises error."""
        with self.assertRaises(ValueError):
            LLMConfig(provider='openai', model='gpt-4', timeout=-1)
    
    def test_default_timeout(self):
        """Test default timeout is 600 seconds."""
        config = LLMConfig(provider='openai', model='gpt-4')
        self.assertEqual(config.timeout, 600)


class TestLibLLMFactory(unittest.TestCase):
    """Test LibLLM factory method."""
    
    def test_create_dummy_provider(self):
        """Test creating a dummy provider."""
        config = LLMConfig(
            provider='dummy',
            model='test-model',
            provider_options={'script': {}}
        )
        llm = LibLLM.create(config)
        self.assertIsNotNone(llm)
    
    def test_create_with_invalid_config_type(self):
        """Test that non-LLMConfig raises error."""
        with self.assertRaises(TypeError):
            LibLLM.create({'provider': 'dummy'})


if __name__ == '__main__':
    unittest.main()
