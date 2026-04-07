"""Cursor agent provider implementation."""

import json
import re
import subprocess
import os
from typing import List, Dict, Any, Optional
from ..base import LibLLM, Response, ToolCall, TimeoutError


class CursorProvider(LibLLM):
    """Cursor agent CLI provider.

    Uses the cursor-agent binary via create-chat and resume commands.
    Parses tool calls from response text using regex.
    """

    def __init__(self, config):
        """Initialize Cursor provider.

        Args:
            config: LLMConfig with provider_options containing:
                - agent_path: Path to cursor agent binary (default: /root/.local/bin/agent)
                - api_key: Cursor API key (uses CURSOR_API_KEY env var if not provided)
                - cwd: Working directory for cursor agent
        """
        self.config = config
        self.agent_path = config.provider_options.get(
            "agent_path", "/root/.local/bin/agent"
        )
        self.api_key = config.provider_options.get(
            "api_key", os.environ.get("CURSOR_API_KEY")
        )
        self.cwd = config.provider_options.get("cwd", os.getcwd())
        self.chat_id = None

        if not self.api_key:
            raise ValueError(
                "Cursor provider requires 'api_key' in provider_options or CURSOR_API_KEY env var"
            )

        if not os.path.exists(self.agent_path):
            raise ValueError(f"Cursor agent binary not found at: {self.agent_path}")

    def chat(
        self,
        messages: List[Dict[str, str]],
        tools: Optional[List[Dict[str, Any]]] = None,
    ) -> Dict[str, Any]:
        """Send a chat request to Cursor agent.

        Uses --print mode to get text output directly without interactive UI.
        """
        try:
            # Format the message
            user_message = self._format_messages(messages, tools)
            print("Sending cursor", user_message)

            # Build command
            env = os.environ.copy()
            env["CURSOR_API_KEY"] = self.api_key

            # Use --print mode for non-interactive, scriptable usage
            # This gives us the response directly without the TUI
            cmd = [
                self.agent_path,
                "--print",
                "--model",
                self.config.model,
                "--trust",  # Trust the workspace to avoid prompts
                user_message,
            ]

            # If we have a chat ID, add resume flag
            if self.chat_id:
                cmd.insert(1, "--resume")
                cmd.insert(2, self.chat_id)

            # Execute command
            result = subprocess.run(
                cmd,
                env=env,
                capture_output=True,
                text=True,
                timeout=self.config.timeout,
                cwd=self.cwd,
            )

            if result.returncode != 0:
                # Don't fail on non-zero exit - cursor might still produce output
                pass

            output = result.stdout

            # Try to extract chat ID from output if we don't have one yet
            if self.chat_id is None:
                # Look for UUID pattern in output
                uuid_match = re.search(
                    r"([a-f0-9]{8}-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{12})",
                    output,
                )
                if uuid_match:
                    self.chat_id = uuid_match.group(1)

            # Parse tool calls from output
            tool_calls = []
            if tools:
                tool_calls = self._extract_tool_calls(output, tools)

            # Remove tool call text from content
            content = self._remove_tool_calls(output)

            print("GOT", content, tool_calls)
            return {"thoughts": None, "content": content, "tool_calls": tool_calls}

        except subprocess.TimeoutExpired:
            print("TIMEOUT")
            raise TimeoutError(
                f"Cursor agent timed out after {self.config.timeout} seconds"
            )
        except Exception as e:
            print("exception", e)
            if "timeout" in str(e).lower():
                raise TimeoutError(f"Cursor agent timed out: {e}")
            raise

    def _format_messages(
        self, messages: List[Dict[str, str]], tools: Optional[List[Dict[str, Any]]]
    ) -> str:
        """Format messages and tools into a single prompt."""
        parts = []

        # Add tool descriptions if provided
        if tools:
            parts.append("=" * 60)
            parts.append("CRITICAL: TOOL CALL FORMAT (REQUIRED)")
            parts.append("=" * 60)
            parts.append("")
            parts.append("You MUST respond with this EXACT format to call a tool:")
            parts.append('  tool_name({"param1": "value1", "param2": "value2"})')
            parts.append("")
            parts.append(
                "Responding in this format will call that tool, which you do support locally. You may not question if it works or attempt to bypass a tool"
            )
            parts.append("")
            parts.append("CORRECT Examples:")
            parts.append('  ✓ list_issues({"status": "open"})')
            parts.append('  ✓ get_issue({"id": "42"})')
            parts.append('  ✓ transition({"decision": "ticket_fetched"})')
            parts.append('  ✓ get_context({"key": "current_ticket_id"})')
            parts.append("")
            parts.append("INCORRECT (DO NOT USE):")
            parts.append("  ✗ <tool_call>list_issues</tool_call>")
            parts.append("  ✗ Call the list_issues tool with status=open")
            parts.append("  ✗ I will use list_issues")
            parts.append("  ✗ Any format other than tool_name({...})")
            parts.append("")
            parts.append("=" * 60)
            parts.append("AVAILABLE TOOLS")
            parts.append("=" * 60)
            parts.append("")

            for tool in tools:
                parts.append(f"## {tool['name']}")
                parts.append(f"Description: {tool.get('description', '')}")

                if "parameters" in tool:
                    props = tool["parameters"].get("properties", {})
                    required = tool["parameters"].get("required", [])

                    if props:
                        parts.append("Parameters:")
                        for param_name, param_info in props.items():
                            req_marker = (
                                " (required)"
                                if param_name in required
                                else " (optional)"
                            )
                            param_type = param_info.get("type", "any")
                            param_desc = param_info.get("description", "")
                            parts.append(
                                f"  - {param_name}{req_marker}: {param_type} - {param_desc}"
                            )

                parts.append("")

            parts.append("=" * 60)
            parts.append("")

        # Add messages
        for msg in messages:
            role = msg["role"]
            content = msg["content"]
            if role == "system":
                parts.append(f"System: {content}")
            elif role == "user":
                parts.append(f"User: {content}")
            elif role == "assistant":
                parts.append(f"Assistant: {content}")

        return "\n".join(parts)

    def _extract_tool_calls(
        self, text: str, tools: List[Dict[str, Any]]
    ) -> List[Dict[str, Any]]:
        """Extract tool calls from response text using regex.

        Looks for patterns like: tool_name({key: value, ...})
        """
        tool_calls = []
        tool_names = {tool["name"] for tool in tools}

        # Pattern: tool_name({...})
        pattern = r"(\w+)\s*\(\s*(\{[^}]+\})\s*\)"

        for match in re.finditer(pattern, text):
            tool_name = match.group(1)
            args_str = match.group(2)

            if tool_name not in tool_names:
                continue

            # Try to parse arguments as JSON
            try:
                # Clean up the arguments string - convert Python-like dict to JSON
                args_str_clean = args_str.replace("'", '"')
                arguments = json.loads(args_str_clean)

                # Validate against tool parameters
                tool_def = next(t for t in tools if t["name"] == tool_name)
                if self._validate_tool_arguments(arguments, tool_def):
                    tool_calls.append(
                        {
                            "tool_call_id": f"call_{tool_name}_{len(tool_calls)}",
                            "name": tool_name,
                            "arguments": arguments,
                        }
                    )
            except (json.JSONDecodeError, ValueError):
                # Failed to parse, skip this tool call
                continue

        return tool_calls

    def _validate_tool_arguments(
        self, arguments: Dict[str, Any], tool_def: Dict[str, Any]
    ) -> bool:
        """Validate tool arguments against tool definition."""
        if "parameters" not in tool_def:
            return True

        params_schema = tool_def["parameters"]
        if "properties" not in params_schema:
            return True

        required = params_schema.get("required", [])
        properties = params_schema["properties"]

        # Check required parameters
        for req in required:
            if req not in arguments:
                return False

        # Check that provided parameters are valid
        for key in arguments:
            if key not in properties:
                return False

        return True

    def _remove_tool_calls(self, text: str) -> str:
        """Remove tool call syntax from content."""
        # Remove tool call patterns
        pattern = r"\w+\s*\(\s*\{[^}]+\}\s*\)"
        return re.sub(pattern, "", text).strip()
