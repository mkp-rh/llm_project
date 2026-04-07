"""Gemini provider implementation."""

import json
from typing import List, Dict, Any, Optional
from ..base import LibLLM, Response, ToolCall, TimeoutError


class GeminiProvider(LibLLM):
    """Google Gemini API provider."""
    
    def __init__(self, config):
        """Initialize Gemini provider.
        
        Args:
            config: LLMConfig with provider_options containing:
                - api_key: Google API key (required)
        """
        self.config = config
        self.api_key = config.provider_options.get('api_key')
        if not self.api_key:
            raise ValueError("Gemini provider requires 'api_key' in provider_options")
        
        try:
            import google.generativeai as genai
            genai.configure(api_key=self.api_key)
            self.genai = genai
            self.model = genai.GenerativeModel(config.model)
        except ImportError:
            raise ImportError("google-generativeai package not installed. Install with: pip install google-generativeai")
    
    def chat(self, messages: List[Dict[str, str]], tools: Optional[List[Dict[str, Any]]] = None) -> Dict[str, Any]:
        """Send a chat request to Gemini.
        
        Streaming is used internally but this method returns the complete response.
        """
        try:
            # Convert messages to Gemini format
            gemini_messages = self._convert_messages(messages)
            
            # Build generation config
            generation_config = {}
            if self.config.temperature is not None:
                generation_config['temperature'] = self.config.temperature
            if self.config.max_tokens:
                generation_config['max_output_tokens'] = self.config.max_tokens
            
            # Convert tools if provided
            gemini_tools = None
            if tools:
                gemini_tools = self._convert_tools(tools)
            
            # Generate response with streaming
            response_content = []
            tool_calls = []
            
            response = self.model.generate_content(
                gemini_messages,
                generation_config=generation_config if generation_config else None,
                tools=gemini_tools,
                stream=True,
                request_options={'timeout': self.config.timeout}
            )
            
            for chunk in response:
                if chunk.text:
                    response_content.append(chunk.text)
                
                # Check for function calls
                if hasattr(chunk, 'candidates') and chunk.candidates:
                    for candidate in chunk.candidates:
                        if hasattr(candidate.content, 'parts'):
                            for part in candidate.content.parts:
                                if hasattr(part, 'function_call'):
                                    fc = part.function_call
                                    tool_calls.append({
                                        'id': f"call_{fc.name}_{len(tool_calls)}",
                                        'name': fc.name,
                                        'arguments': dict(fc.args)
                                    })
            
            return {
                'thoughts': None,
                'content': ''.join(response_content),
                'tool_calls': tool_calls
            }
            
        except Exception as e:
            if 'timeout' in str(e).lower() or 'deadline' in str(e).lower():
                raise TimeoutError(f"Gemini request timed out: {e}")
            raise
    
    def _convert_messages(self, messages: List[Dict[str, str]]) -> List[Dict[str, Any]]:
        """Convert standard messages to Gemini format."""
        gemini_messages = []
        for msg in messages:
            role = msg['role']
            if role == 'system':
                # Gemini doesn't have system role, prepend to first user message
                continue
            elif role == 'assistant':
                role = 'model'
            
            gemini_messages.append({
                'role': role,
                'parts': [msg['content']]
            })
        return gemini_messages
    
    def _convert_tools(self, tools: List[Dict[str, Any]]) -> List[Any]:
        """Convert tool definitions to Gemini format."""
        from google.generativeai import protos
        
        function_declarations = []
        for tool in tools:
            function_declarations.append(
                protos.FunctionDeclaration(
                    name=tool['name'],
                    description=tool.get('description', ''),
                    parameters=tool.get('parameters', {})
                )
            )
        
        return [protos.Tool(function_declarations=function_declarations)]
