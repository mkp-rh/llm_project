"""Base classes and exceptions for LibLLM."""

from typing import Dict, List, Any, Optional
from dataclasses import dataclass, field


class TimeoutError(Exception):
    """Raised when an LLM request times out."""
    pass


@dataclass
class ToolCall:
    """Represents a tool call from the LLM."""
    id: str
    name: str
    arguments: Dict[str, Any]


@dataclass
class Response:
    """Unified response format across all providers.
    
    Attributes:
        content: Text response from the LLM
        tool_calls: List of tool calls requested by the LLM
        thoughts: Reasoning/thinking text, if available
        finish_reason: Why the model stopped (stop, tool_calls, length, etc)
        usage: Token usage information
    """
    content: str
    tool_calls: List[ToolCall] = field(default_factory=list)
    thoughts: Optional[str] = None
    finish_reason: Optional[str] = None
    usage: Dict[str, int] = field(default_factory=dict)


class LibLLM:
    """Base class for LLM providers.
    
    This is a factory that returns the appropriate provider implementation.
    """
    
    @staticmethod
    def create(config):
        """Create an LLM instance based on configuration.
        
        Args:
            config: LLMConfig object
            
        Returns:
            Provider-specific LibLLM implementation
        """
        from .config import LLMConfig
        
        if not isinstance(config, LLMConfig):
            raise TypeError("config must be an LLMConfig instance")
        
        if config.provider == 'anthropic':
            from .providers.anthropic_provider import AnthropicProvider
            return AnthropicProvider(config)
        elif config.provider == 'gemini':
            from .providers.gemini_provider import GeminiProvider
            return GeminiProvider(config)
        elif config.provider == 'grok':
            from .providers.grok_provider import GrokProvider
            return GrokProvider(config)
        elif config.provider == 'openai':
            from .providers.openai_provider import OpenAIProvider
            return OpenAIProvider(config)
        elif config.provider == 'ollama':
            from .providers.ollama_provider import OllamaProvider
            return OllamaProvider(config)
        elif config.provider == 'cursor':
            from .providers.cursor_provider import CursorProvider
            return CursorProvider(config)
        elif config.provider == 'dummy':
            from .providers.dummy_provider import DummyProvider
            return DummyProvider(config)
        else:
            raise ValueError(f"Unknown provider: {config.provider}")
    
    def chat(self, messages: List[Dict[str, str]], tools: Optional[List[Dict[str, Any]]] = None) -> Dict[str, Any]:
        """Send a chat request to the LLM.
        
        Args:
            messages: List of message dicts with 'role' and 'content' keys
            tools: Optional list of tool definitions
            
        Returns:
            Dictionary with:
                - thoughts: Optional reasoning text
                - content: Response text
                - tool_calls: List of tool calls (if any)
                
        Raises:
            TimeoutError: If the request times out
        """
        raise NotImplementedError("Subclasses must implement chat()")
