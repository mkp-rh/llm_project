"""Ollama provider implementation."""

import json
import time
import re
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

    def do_compress(self, messages: List[Dict], response_content: str) -> List[Dict]:
        """Compress chat history using LLM summarization.

        Keeps:
        - System prompt (always first)
        - User's initial node prompt (always second)
        - Last N messages for immediate context

        Compresses:
        - Everything in between into a single summary message

        Args:
            messages: Full message history including system prompt
            response_content: The response content that triggered compression

        Returns:
            Compressed messages list, or original if compression fails
        """
        KEEP_RECENT_MESSAGES = 6  # Keep last 3 exchanges (user+assistant+tool pairs)

        # Structure: [system, user_node_prompt, ...history..., recent_messages]
        if len(messages) <= (2 + KEEP_RECENT_MESSAGES):
            return messages  # Too short to compress

        system_msg = messages[0]  # System prompt
        node_prompt = messages[1]  # Initial user node prompt
        history_to_compress = messages[2:-KEEP_RECENT_MESSAGES]
        recent_messages = messages[-KEEP_RECENT_MESSAGES:]
        compression_prompt = "You are a chat history compressor. Summarize the conversation below into a concise summary that preserves: 1) All important facts and context, 2) Tool calls made and their results, 3) Key decisions and findings. Be extremely concise but do not lose critical information. Summarize all of these messages in at least 1000 tokens."
        # Build compression prompt
        compression_request = {
            "model": self.config.model,
            "messages": (
                [
                    {
                        "role": "system",
                        "content": compression_prompt,
                    },
                    # {
                    #    "role": "user",
                    #    "content": f"Summarize this conversation history:\n\n{self._format_history_for_compression(history_to_compress)}",
                    # },
                    {"role": "user", "content": json.dumps(history_to_compress[:-1])},
                ]
            ),
            "stream": False,
            "options": {"temperature": 0.3, "num_ctx": 262144},
        }

        while True:
            time.sleep(1)
            # Call Ollama for compression
            try:
                with open("./.last_compress", "w") as f:
                    json.dump(compression_request, f)
                response = self.requests.post(
                    f"{self.base_url}/api/chat",
                    json=compression_request,
                    timeout=self.config.timeout,
                )
                response.raise_for_status()

                # Extract compressed summary
                result = response.json()
                compressed_summary = result.get("message", {}).get("content", "")

                if not compressed_summary:
                    compression_request["options"]["temperature"] = min(
                        compression_request["options"]["temperature"] + 0.1, 0.9
                    )
                    continue

                # Build new message history
                compressed_messages = [
                    system_msg,
                    node_prompt,
                    {
                        "role": "system",
                        "content": f"[Previous conversation summary]:\n{compressed_summary}",
                    },
                ]
                compressed_messages.extend(recent_messages)

                return compressed_messages

            except Exception as e:
                continue

    def _format_history_for_compression(self, history: List[Dict]) -> str:
        """Format chat history into readable text for compression."""
        formatted = []
        for msg in history:
            role = msg.get("role", "unknown")
            content = msg.get("content", "")

            if role == "assistant":
                formatted.append(f"Assistant: {content}")
            elif role == "user":
                formatted.append(f"User: {content}")
            elif role == "tool":
                tool_name = msg.get("name", "unknown_tool")
                # Truncate long tool results
                truncated = content
                formatted.append(f"Tool ({tool_name}): {truncated}")

        return "\n\n".join(formatted)

    def chat(
        self,
        messages: List[Dict[str, str]],
        tools: Optional[List[Dict[str, Any]]] = None,
    ) -> Dict[str, Any]:
        """Send a chat request to Ollama.

        Streaming is used internally but this method returns the complete response.
        """
        restart_count = 0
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
                    admonishment = ""
                    if warning:
                        admonishment += "You said ```%s``` But " % warning
                    else:
                        admonishment += "You didn't say anything."
                    admonishment += "Have you found an issue? Then you must call create_issue. If not and you are still gathering information, you must call other tools to collect the needed information with <tool_call>...</tool_call>. If you have all information you need, call the transition tool, make sure to add the needed details in the metadata of the transition tool call. "
                    admonishment += "Explain the next step and then include a tool call starting with <tool_call> and containing a tool call before </tool_call>"

                    payload["messages"] = messages + [
                        {"role": "user", "content": admonishment}
                    ]
                    warning = None

                options = {}  # {"num_predict": 4096, "temperature": 0.7}
                if self.config.temperature is not None:
                    options["temperature"] = self.config.temperature
                if self.config.context_length:
                    options["num_ctx"] = self.config.context_length
                options["num_ctx"] = 262144
                options["repeat_penalty"] = 1.0
                options["temperature"] = 0.7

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
                            with open("./.last_query", "w") as f:
                                json.dump(payload, f)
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
                compress = False
                for line in response.iter_lines():
                    if line:
                        chunk = json.loads(line)
                        r.append(chunk)
                        if chunk.get("done") is True:
                            ctx_usage = (
                                chunk["prompt_eval_count"] + chunk["eval_count"]
                            ) / options["num_ctx"]
                            if ctx_usage > 0.12:
                                compress = True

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
                response = "".join(response_content)

                matches = re.findall(
                    r"<tool_call>\s*(.*?)\s*</tool_call>", response, re.DOTALL
                )
                for i, match in enumerate(matches):
                    try:
                        call_data = json.loads(match)
                        tool_calls.append(
                            {
                                "tool_call_id": "call_%i" % i,
                                "name": call_data.get("name"),
                                "arguments": call_data.get("arguments", {}),
                            }
                        )
                    except json.JSONDecodeError:
                        continue

                for line in response.split("\n"):
                    line = line.strip()
                    try:
                        jsn = json.loads(line)
                        if isinstance(jsn, dict):
                            jsn = [jsn]
                        if isinstance(jsn, list):
                            for cll in jsn:
                                if (
                                    "tool_call_id" in cll
                                    and "name" in cll
                                    and "arguments" in cll
                                ):
                                    tool_calls.append(cll)
                    except json.JSONDecodeError:
                        pass

                if len(tool_calls) == 0:
                    restart_count += 1
                    warning = "".join(thoughts + response_content)
                    continue

                compressed_messages = None
                if compress or restart_count > 8:
                    compressed_messages = self.do_compress(
                        payload["messages"], "".join(response_content)
                    )

                # response_content += ["\n", json.dumps(tool_calls)]
                return {
                    "thoughts": None,
                    "content": "".join(response_content)
                    or "".join(thoughts)
                    or "calling tool",
                    "tool_calls": tool_calls,
                    "compressed_history": compressed_messages,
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
