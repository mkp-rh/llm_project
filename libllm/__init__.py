"""
LibLLM - Unified LLM API Abstraction

Provides a consistent interface across multiple LLM providers:
- Anthropic
- Gemini
- Grok
- OpenAI
- Ollama
- Cursor (via cursor-agent binary)
- Dummy (for testing)
"""

from .base import LibLLM, TimeoutError, Response
from .config import LLMConfig

__all__ = ['LibLLM', 'TimeoutError', 'Response', 'LLMConfig']
