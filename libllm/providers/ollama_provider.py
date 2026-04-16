"""Ollama provider implementation."""

import json
import time
from typing import List, Dict, Any, Optional
from ..base import LibLLM, Response, ToolCall, TimeoutError


class OllamaProvider(LibLLM):
    """Ollama local LLM provider."""

    def __init__(self, config):
        """Initialize Ollama provider.

        Args:
            config: LLMConfig with provider_options containing:
                - host: Ollama host (default: localhost)
                - port: Ollama port (default: 11434)
        """
        self.config = config
        self.host = config.provider_options.get("host", "localhost")
        self.port = config.provider_options.get("port", 11434)
        self.base_url = f"http://{self.host}:{self.port}"

        try:
            import requests

            self.requests = requests
        except ImportError:
            raise ImportError(
                "requests package not installed. Install with: pip install requests"
            )

    def chat(
        self,
        messages: List[Dict[str, str]],
        tools: Optional[List[Dict[str, Any]]] = None,
    ) -> Dict[str, Any]:
        """Send a chat request to Ollama.

        Streaming is used internally but this method returns the complete response.
        """
        warning = None
        while True:
            try:
                # Build request payload
                payload = {
                    "model": self.config.model,
                    "messages": messages,
                    "stream": False,
                }
                if warning is not None:
                    payload["messages"] = messages + [
                        {
                            "role": "system",
                            "content": "You MUST respond with both a message and a tool call, if your task is complete you MUST use the transition tool call, if you don't know how to proceed you MUST use the ask_human tool."
                            + "This is a high priority requirement. You said ```%s``` But you didn't call a tool, call a tool for this response. Execute the tool call now. Do not talk, just use the tool call format."
                            % warning,
                        }
                    ]
                    warning = None

                print("\n\n======")
                for m in payload["messages"]:
                    print(m["role"], m["content"])
                print("======\n\n")

                options = {}  # {"num_predict": 4096, "temperature": 0.7}
                if self.config.temperature is not None:
                    options["temperature"] = self.config.temperature
                if self.config.context_length:
                    options["num_ctx"] = self.config.context_length
                options["num_ctx"] = 1048576

                if options:
                    payload["options"] = options

                if tools:
                    payload["tools"] = self._convert_tools(tools)

                # Send request with streaming
                response_content = []
                tool_calls = []

                try:
                    while True:
                        try:
                            response = self.requests.post(
                                f"{self.base_url}/api/chat",
                                json=payload,
                                stream=True,
                                timeout=self.config.timeout,
                            )
                            response.raise_for_status()
                        except KeyboardInterrupt:
                            raise
                        except Exception as e:
                            print("error", repr(e))
                            time.sleep(10)
                            continue
                        break

                except self.requests.exceptions.HTTPError as e:
                    # Print full request details for debugging
                    print("\n" + "=" * 60)
                    print("OLLAMA REQUEST FAILED")
                    print("=" * 60)
                    print(f"URL: {self.base_url}/api/chat")
                    print(f"Status Code: {e.response.status_code}")
                    print(f"Response: {e.response.text}")
                    print()
                    print("Request Payload:")
                    print("-" * 60)
                    print(json.dumps(payload, indent=2, default=str))
                    print("=" * 60 + "\n")
                    raise

                r = []
                thoughts = []
                error = []
                for line in response.iter_lines():
                    if line:
                        chunk = json.loads(line)
                        r.append(chunk)

                        if "message" in chunk:
                            msg = chunk["message"]
                            if "content" in msg and msg["content"]:
                                response_content.append(msg["content"])

                            # Check for tool calls
                            if "tool_calls" in msg and msg["tool_calls"]:
                                for tc in msg["tool_calls"]:
                                    tool_calls.append(
                                        {
                                            "tool_call_id": tc.get(
                                                "tool_call_id",
                                                f"call_{len(tool_calls)}",
                                            ),
                                            "name": tc["function"]["name"],
                                            "arguments": tc["function"].get(
                                                "arguments", {}
                                            ),
                                        }
                                    )
                            if msg.get("thinking"):
                                thoughts.append(msg["thinking"])
                            if msg.get("error"):
                                error.append(msg["error"])

                print("--------------")
                print("thoughts", "".join(thoughts))
                print("response", "".join(response_content))
                print("tool", json.dumps(tool_calls))
                if error:
                    print("error", "".join(error))
                print("--------------")
                print("\n\n\n\n\n")

                if len(tool_calls) == 0:
                    warning = "".join(thoughts + response_content)
                    print("Restarting")
                    continue

                return {
                    "thoughts": None,
                    "content": "".join(response_content)
                    or "".join(thoughts)
                    or "calling tool",
                    "tool_calls": tool_calls,
                }

            except self.requests.exceptions.Timeout:
                print("timout")
                raise TimeoutError(
                    f"Ollama request timed out after {self.config.timeout} seconds"
                )
            except Exception as e:
                print("error", e)
                if "timeout" in str(e).lower():
                    raise TimeoutError(f"Ollama request timed out: {e}")
                raise

    def _convert_tools(self, tools: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Convert tool definitions to Ollama format."""
        converted = []
        for tool in tools:
            converted.append(
                {
                    "type": "function",
                    "function": {
                        "name": tool["name"],
                        "description": tool.get("description", ""),
                        "parameters": tool.get("parameters", {}),
                    },
                }
            )
        return converted
