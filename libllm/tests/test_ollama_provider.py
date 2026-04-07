"""Unit tests for Ollama provider.

These tests require a running Ollama instance.
Start Ollama with a model or skip these tests.

Environment variables:
- OLLAMA_MODEL: Model to use (default: llama2)
- OLLAMA_HOST: Hostname (default: localhost)
- OLLAMA_PORT: Port number (default: 11434)
"""

import unittest
import os
import sys
from pathlib import Path

# Add parent directory to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent))

from libllm import LibLLM, LLMConfig, TimeoutError


class TestOllamaProvider(unittest.TestCase):
    """Test Ollama provider.
    
    These tests will be skipped if Ollama is not running.
    """
    
    def setUp(self):
        """Set up test fixtures."""
        # Get configuration from environment variables with sensible defaults
        model = os.environ.get('OLLAMA_MODEL', 'llama2')
        host = os.environ.get('OLLAMA_HOST', 'localhost')
        port = int(os.environ.get('OLLAMA_PORT', '11434'))
        
        self.config = LLMConfig(
            provider='ollama',
            model=model,
            timeout=30,
            provider_options={
                'host': host,
                'port': port
            }
        )
        
        # Check if Ollama is running
        try:
            self.llm = LibLLM.create(self.config)
            # Try a quick request to verify it's working
            response = self.llm.chat([{'role': 'user', 'content': 'hi'}])
            self.ollama_available = True
        except Exception:
            self.ollama_available = False
    
    def test_simple_chat(self):
        """Test simple chat completion."""
        if not self.ollama_available:
            self.skipTest("Ollama not available")
        
        messages = [
            {'role': 'user', 'content': 'Say "Hello World" and nothing else.'}
        ]
        response = self.llm.chat(messages)
        
        self.assertIn('content', response)
        self.assertIn('tool_calls', response)
        self.assertIsInstance(response['content'], str)
        self.assertIsInstance(response['tool_calls'], list)
    
    def test_unified_response_format(self):
        """Test that response follows unified format."""
        if not self.ollama_available:
            self.skipTest("Ollama not available")
        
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
