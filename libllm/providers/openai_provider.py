"""OpenAI provider implementation."""

import json
from typing import List, Dict, Any, Optional
from ..base import LibLLM, Response, ToolCall, TimeoutError


class OpenAIProvider(LibLLM):
    """OpenAI API provider."""
    
    def __init__(self, config):
        """Initialize OpenAI provider.
        
        Args:
            config: LLMConfig with provider_options containing:
                - api_key: OpenAI API key (required)
                - organization: Organization ID (optional)
        """
        self.config = config
        self.api_key = config.provider_options.get('api_key')
        if not self.api_key:
            raise ValueError("OpenAI provider requires 'api_key' in provider_options")
        
        try:
            import openai
            self.client = openai.OpenAI(
                api_key=self.api_key,
                organization=config.provider_options.get('organization'),
                timeout=config.timeout
            )
        except ImportError:
            raise ImportError("openai package not installed. Install with: pip install openai")
    
    def chat(self, messages: List[Dict[str, str]], tools: Optional[List[Dict[str, Any]]] = None) -> Dict[str, Any]:
        """Send a chat request to OpenAI.
        
        Streaming is used internally but this method returns the complete response.
        """
        try:
            # Build request parameters
            request_params = {
                'model': self.config.model,
                'messages': messages,
            }
            
            if self.config.temperature is not None:
                request_params['temperature'] = self.config.temperature
            
            if self.config.max_tokens:
                request_params['max_tokens'] = self.config.max_tokens
            
            if tools:
                request_params['tools'] = self._convert_tools(tools)
                request_params['tool_choice'] = 'auto'
            
            # Use streaming to avoid early timeouts
            response_content = []
            tool_calls_dict = {}
            finish_reason = None
            usage = {}
            
            stream = self.client.chat.completions.create(**request_params, stream=True)
            
            for chunk in stream:
                if chunk.choices:
                    choice = chunk.choices[0]
                    
                    if choice.delta.content:
                        response_content.append(choice.delta.content)
                    
                    if choice.delta.tool_calls:
                        for tc in choice.delta.tool_calls:
                            if tc.id:
                                tool_calls_dict[tc.id] = {
                                    'id': tc.id,
                                    'name': tc.function.name if tc.function.name else '',
                                    'arguments': ''
                                }
                            if tc.function.arguments:
                                tool_calls_dict[tc.id]['arguments'] += tc.function.arguments
                    
                    if choice.finish_reason:
                        finish_reason = choice.finish_reason
                
                if hasattr(chunk, 'usage') and chunk.usage:
                    usage = {
                        'prompt_tokens': chunk.usage.prompt_tokens,
                        'completion_tokens': chunk.usage.completion_tokens,
                        'total_tokens': chunk.usage.total_tokens,
                    }
            
            # Parse tool call arguments
            tool_calls = []
            for tc_data in tool_calls_dict.values():
                try:
                    arguments = json.loads(tc_data['arguments']) if tc_data['arguments'] else {}
                except json.JSONDecodeError:
                    arguments = {}
                
                tool_calls.append({
                    'id': tc_data['id'],
                    'name': tc_data['name'],
                    'arguments': arguments
                })
            
            return {
                'thoughts': None,  # OpenAI doesn't expose reasoning in standard API
                'content': ''.join(response_content),
                'tool_calls': tool_calls
            }
            
        except Exception as e:
            if 'timeout' in str(e).lower() or 'timed out' in str(e).lower():
                raise TimeoutError(f"OpenAI request timed out: {e}")
            raise
    
    def _convert_tools(self, tools: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Convert tool definitions to OpenAI format."""
        converted = []
        for tool in tools:
            converted.append({
                'type': 'function',
                'function': {
                    'name': tool['name'],
                    'description': tool.get('description', ''),
                    'parameters': tool.get('parameters', {})
                }
            })
        return converted
