"""Anthropic (Claude) provider implementation."""

import json
from typing import List, Dict, Any, Optional
from ..base import LibLLM, Response, ToolCall, TimeoutError


class AnthropicProvider(LibLLM):
    """Anthropic Claude API provider."""
    
    def __init__(self, config):
        """Initialize Anthropic provider.
        
        Args:
            config: LLMConfig with provider_options containing:
                - api_key: Anthropic API key (required)
        """
        self.config = config
        self.api_key = config.provider_options.get('api_key')
        if not self.api_key:
            raise ValueError("Anthropic provider requires 'api_key' in provider_options")
        
        try:
            import anthropic
            self.client = anthropic.Anthropic(api_key=self.api_key)
        except ImportError:
            raise ImportError("anthropic package not installed. Install with: pip install anthropic")
    
    def chat(self, messages: List[Dict[str, str]], tools: Optional[List[Dict[str, Any]]] = None) -> Dict[str, Any]:
        """Send a chat request to Anthropic.
        
        Streaming is used internally but this method returns the complete response.
        """
        try:
            # Extract system message if present
            system_message = None
            filtered_messages = []
            for msg in messages:
                if msg['role'] == 'system':
                    system_message = msg['content']
                else:
                    filtered_messages.append({
                        'role': msg['role'],
                        'content': msg['content']
                    })
            
            # Build request parameters
            request_params = {
                'model': self.config.model,
                'messages': filtered_messages,
                'max_tokens': self.config.max_tokens or 4096,
            }
            
            if system_message:
                request_params['system'] = system_message
            
            if self.config.temperature is not None:
                request_params['temperature'] = self.config.temperature
            
            if tools:
                request_params['tools'] = self._convert_tools(tools)
            
            # Use streaming to avoid early timeouts
            response_content = []
            tool_calls = []
            thoughts = None
            finish_reason = None
            usage = {}
            
            with self.client.messages.stream(**request_params, timeout=self.config.timeout) as stream:
                for event in stream:
                    if hasattr(event, 'type'):
                        if event.type == 'content_block_delta':
                            if hasattr(event.delta, 'text'):
                                response_content.append(event.delta.text)
                        elif event.type == 'message_stop':
                            pass
                
                # Get final message
                final_message = stream.get_final_message()
                
                # Extract content and tool calls
                for block in final_message.content:
                    if block.type == 'text':
                        response_content.append(block.text)
                    elif block.type == 'tool_use':
                        tool_calls.append(ToolCall(
                            id=block.id,
                            name=block.name,
                            arguments=block.input
                        ))
                
                finish_reason = final_message.stop_reason
                usage = {
                    'input_tokens': final_message.usage.input_tokens,
                    'output_tokens': final_message.usage.output_tokens,
                }
            
            return {
                'thoughts': thoughts,
                'content': ''.join(response_content),
                'tool_calls': [{'id': tc.id, 'name': tc.name, 'arguments': tc.arguments} for tc in tool_calls]
            }
            
        except Exception as e:
            if 'timeout' in str(e).lower():
                raise TimeoutError(f"Anthropic request timed out: {e}")
            raise
    
    def _convert_tools(self, tools: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Convert tool definitions to Anthropic format."""
        converted = []
        for tool in tools:
            converted.append({
                'name': tool['name'],
                'description': tool.get('description', ''),
                'input_schema': tool.get('parameters', {})
            })
        return converted
