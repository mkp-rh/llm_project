"""Configuration classes for LibLLM providers."""

from dataclasses import dataclass, field
from typing import Dict, Any, Optional


@dataclass
class LLMConfig:
    """Configuration for an LLM provider.
    
    Attributes:
        provider: Provider type (anthropic, gemini, grok, openai, ollama, cursor, dummy)
        model: Model identifier
        timeout: Timeout in seconds (default: 600 = 10 minutes)
        temperature: Temperature setting (0.0 - 2.0), if supported
        max_tokens: Maximum tokens in response, if supported
        context_length: Context window size, if supported
        provider_options: Provider-specific options as a dictionary
    """
    provider: str
    model: str
    timeout: int = 600
    temperature: Optional[float] = None
    max_tokens: Optional[int] = None
    context_length: Optional[int] = None
    provider_options: Dict[str, Any] = field(default_factory=dict)
    
    def __post_init__(self):
        """Validate configuration."""
        valid_providers = {'anthropic', 'gemini', 'grok', 'openai', 'ollama', 'cursor', 'dummy'}
        if self.provider not in valid_providers:
            raise ValueError(f"Invalid provider: {self.provider}. Must be one of {valid_providers}")
        
        if self.timeout <= 0:
            raise ValueError("Timeout must be positive")
