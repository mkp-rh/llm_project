"""Tool manager - orchestrates tool execution."""

from typing import Dict, List, Any, Optional
from .exceptions import WorkflowTransition
from .tools import *
from .hitl_tools import AskHumanTool


class ToolManager:
    """Manages and executes tools for LLM workflows.

    Initializes all tools and provides interface for:
    - Getting tool definitions for LLM
    - Executing single or multiple tools
    - Handling workflow transitions
    """

    # Universal output limits - applied to ALL tools
    DEFAULT_MAX_LINES = 400
    DEFAULT_MAX_BYTES = 200000  # Safety net for binary/malformed output

    # Tool-specific overrides
    TOOL_LIMITS = {
        "read_file": {"max_lines": 500},
        "git_diff": {"max_lines": 600},
        "git_show": {"max_lines": 600},
        "grep_files": {"max_lines": 200},
        "git_log": {"max_lines": 100},
        "list_files": {"max_lines": 300},
        "web_get": {"max_lines": 300},
    }

    def __init__(
        self,
        cwd: str,
        node_context: Dict[str, Any],
        knowledge_graph,
        work_queue: List,
        node_id: str = None,
        ask_human_tool: AskHumanTool = None,
    ):
        """Initialize tool manager.

        Args:
            cwd: Current working directory
            node_context: Current node info from WorkflowParser
            knowledge_graph: Current KnowledgeGraph instance
            work_queue: Work queue for transition tool
            node_id: Current node ID (for ask_human tool)
            ask_human_tool: Pre-initialized AskHumanTool (optional)
        """
        self.cwd = cwd
        self.node_context = node_context
        self.knowledge_graph = knowledge_graph
        self.work_queue = work_queue
        self.node_id = node_id or node_context.get("node_id", "unknown")

        # Initialize all tools
        self.tools = {
            # File operations
            "read_file": ReadFile(self),
            "write_file": WriteFile(self),
            "replace_in_file": ReplaceInFile(self),
            "regex_replace_in_file": RegexReplaceInFile(self),
            "list_files": ListFiles(self),
            "copy_file": CopyFile(self),
            "move_file": MoveFile(self),
            "delete_file": DeleteFile(self),
            "make_directory": MakeDirectory(self),
            # Search operations
            "grep_files": GrepFiles(self),
            "find_files": FindFiles(self),
            # Git operations
            "git_add": GitAdd(self),
            "git_commit": GitCommit(self),
            "git_log": GitLog(self),
            "git_show": GitShow(self),
            "git_diff": GitDiff(self),
            # Issue tracker
            "create_issue": CreateIssue(self),
            "list_issues": ListIssues(self),
            "get_issue": GetIssue(self),
            "update_issue_status": UpdateIssueStatus(self),
            "comment_issue": CommentIssue(self),
            "search_issues": SearchIssues(self),
            # Web
            "web_search": WebSearch(self),
            "web_get": WebGet(self),
            # Command execution
            "run_command": RunCommandTool(self),
            # Workflow (special)
            "transition": Transition(self, work_queue),
        }

        # Add ask_human tool if provided or create new one
        if ask_human_tool:
            self.ask_human_tool = ask_human_tool
        else:
            self.ask_human_tool = AskHumanTool(self, self.node_id, node_context)

        self.tools["ask_human"] = self.ask_human_tool

    def get_tool_definitions(self) -> List[Dict[str, Any]]:
        """Get tool definitions for LLM in structured format.

        Returns:
            List of tool definitions in OpenAI function schema format
        """
        # Define proper parameter schemas for each tool
        tool_schemas = {
            "read_file": {
                "type": "object",
                "properties": {
                    "path": {"type": "string", "description": "File path to read"},
                    "start_line": {
                        "type": "integer",
                        "description": "Starting line number (1-indexed)",
                    },
                    "end_line": {
                        "type": "integer",
                        "description": "Ending line number (inclusive)",
                    },
                },
                "required": ["path"],
            },
            "write_file": {
                "type": "object",
                "properties": {
                    "path": {"type": "string", "description": "File path to write"},
                    "content": {
                        "type": "string",
                        "description": "Content to write to file",
                    },
                },
                "required": ["path", "content"],
            },
            "replace_in_file": {
                "type": "object",
                "properties": {
                    "path": {"type": "string", "description": "File path"},
                    "search": {"type": "string", "description": "Text to find"},
                    "replace": {"type": "string", "description": "Replacement text"},
                    "all": {
                        "type": "boolean",
                        "description": "Replace all occurrences (default: true)",
                    },
                },
                "required": ["path", "search", "replace"],
            },
            "regex_replace_in_file": {
                "type": "object",
                "properties": {
                    "path": {"type": "string", "description": "File path"},
                    "pattern": {
                        "type": "string",
                        "description": "Regex pattern to match",
                    },
                    "replacement": {
                        "type": "string",
                        "description": "Replacement text (supports \\1, \\2 groups)",
                    },
                },
                "required": ["path", "pattern", "replacement"],
            },
            "list_files": {
                "type": "object",
                "properties": {
                    "path": {
                        "type": "string",
                        "description": "Directory path (default: current)",
                    },
                    "pattern": {
                        "type": "string",
                        "description": "Glob pattern like '*.py'",
                    },
                },
                "required": [],
            },
            "copy_file": {
                "type": "object",
                "properties": {
                    "source": {"type": "string", "description": "Source file path"},
                    "dest": {"type": "string", "description": "Destination file path"},
                },
                "required": ["source", "dest"],
            },
            "move_file": {
                "type": "object",
                "properties": {
                    "source": {"type": "string", "description": "Source file path"},
                    "dest": {"type": "string", "description": "Destination file path"},
                },
                "required": ["source", "dest"],
            },
            "delete_file": {
                "type": "object",
                "properties": {
                    "path": {"type": "string", "description": "File path to delete"}
                },
                "required": ["path"],
            },
            "make_directory": {
                "type": "object",
                "properties": {
                    "path": {
                        "type": "string",
                        "description": "Directory path to create",
                    }
                },
                "required": ["path"],
            },
            "grep_files": {
                "type": "object",
                "properties": {
                    "query": {"type": "string", "description": "Text to search for"},
                    "path": {
                        "type": "string",
                        "description": "Directory to search in (default: current)",
                    },
                    "pattern": {
                        "type": "string",
                        "description": "File pattern like '*.py' (default: all)",
                    },
                },
                "required": ["query"],
            },
            "find_files": {
                "type": "object",
                "properties": {
                    "name": {
                        "type": "string",
                        "description": "Filename pattern (supports wildcards)",
                    },
                    "path": {
                        "type": "string",
                        "description": "Directory to search in (default: current)",
                    },
                },
                "required": ["name"],
            },
            "git_add": {
                "type": "object",
                "properties": {
                    "files": {
                        "type": "string",
                        "description": "File paths space-separated or '.' for all",
                    }
                },
                "required": ["files"],
            },
            "git_commit": {
                "type": "object",
                "properties": {
                    "message": {"type": "string", "description": "Commit message"}
                },
                "required": ["message"],
            },
            "git_log": {
                "type": "object",
                "properties": {
                    "max_count": {
                        "type": "integer",
                        "description": "Number of commits (default: 10)",
                    },
                    "grep": {
                        "type": "string",
                        "description": "Search in commit messages",
                    },
                },
                "required": [],
            },
            "git_show": {
                "type": "object",
                "properties": {
                    "commit": {
                        "type": "string",
                        "description": "Commit hash (default: HEAD)",
                    }
                },
                "required": [],
            },
            "git_diff": {
                "type": "object",
                "properties": {
                    "staged": {
                        "type": "boolean",
                        "description": "Show staged changes (default: false)",
                    },
                    "commit": {
                        "type": "string",
                        "description": "Compare with specific commit",
                    },
                },
                "required": [],
            },
            "create_issue": {
                "type": "object",
                "properties": {
                    "subject": {"type": "string", "description": "Issue title"},
                    "description": {
                        "type": "string",
                        "description": "Issue description",
                    },
                    "priority": {
                        "type": "string",
                        "description": "Priority: high/med/low (default: med)",
                    },
                },
                "required": ["subject", "description"],
            },
            "list_issues": {
                "type": "object",
                "properties": {
                    "status": {
                        "type": "string",
                        "description": "Filter by status: open/in_progress/closed/blocked",
                    },
                    "priority": {
                        "type": "string",
                        "description": "Filter by priority: high/med/low",
                    },
                },
                "required": [],
            },
            "get_issue": {
                "type": "object",
                "properties": {
                    "id": {"type": "integer", "description": "Issue ticket ID"}
                },
                "required": ["id"],
            },
            "update_issue_status": {
                "type": "object",
                "properties": {
                    "id": {"type": "integer", "description": "Issue ticket ID"},
                    "status": {
                        "type": "string",
                        "description": "New status: open/in_progress/closed/blocked",
                    },
                },
                "required": ["id", "status"],
            },
            "comment_issue": {
                "type": "object",
                "properties": {
                    "id": {"type": "integer", "description": "Issue ticket ID"},
                    "comment": {"type": "string", "description": "Comment text"},
                },
                "required": ["id", "comment"],
            },
            "search_issues": {
                "type": "object",
                "properties": {
                    "query": {"type": "string", "description": "Search text"},
                    "status": {"type": "string", "description": "Filter by status"},
                },
                "required": ["query"],
            },
            "web_search": {
                "type": "object",
                "properties": {
                    "query": {"type": "string", "description": "Search query"}
                },
                "required": ["query"],
            },
            "web_get": {
                "type": "object",
                "properties": {
                    "url": {"type": "string", "description": "URL to fetch"},
                    "output_path": {
                        "type": "string",
                        "description": "Save location (default: auto-generated)",
                    },
                },
                "required": ["url"],
            },
            "run_command": {
                "type": "object",
                "properties": {
                    "command": {
                        "type": "string",
                        "description": "Shell command to execute",
                    },
                    "timeout": {
                        "type": "integer",
                        "description": "Timeout in seconds (default: 30)",
                    },
                },
                "required": ["command"],
            },
            "transition": {
                "type": "object",
                "properties": {
                    "decision": {
                        "type": "string",
                        "description": "Edge label to follow",
                    },
                    "metadata": {
                        "type": "object",
                        "description": "Data to store in knowledge graph",
                    },
                },
                "required": ["decision", "metadata"],
            },
            "ask_human": {
                "type": "object",
                "properties": {
                    "question": {
                        "type": "string",
                        "description": "Question to ask the human",
                    },
                    "context": {
                        "type": "string",
                        "description": "Context for the question",
                    },
                },
                "required": ["question"],
            },
        }

        definitions = []
        for tool_name, tool_instance in self.tools.items():
            schema = tool_schemas.get(
                tool_name, {"type": "object", "properties": {}, "required": []}
            )

            definitions.append(
                {
                    "type": "function",
                    "name": tool_name,
                    "description": tool_instance.__doc__ or f"Tool: {tool_name}",
                    "parameters": schema,
                }
            )
        return definitions

    def execute_tool(self, name: str, params: Dict[str, Any]) -> Dict[str, Any]:
        """Execute a single tool with universal output limiting.

        Args:
            name: Tool name
            params: Tool parameters

        Returns:
            {"success": bool, "output": str}
        """
        if name == "":
            if "name" in params and "arguments" in params:
                name = params["name"]
                params = params["arguments"]
            else:
                for k, v in params.items():
                    if k in self.tools:
                        name = k
                        params = v
                        break

        if name not in self.tools:
            return {
                "success": False,
                "output": f"Unknown tool: {name}. Available: {list(self.tools.keys())}",
            }

        tool = self.tools[name]
        ret = tool(params)

        # Apply universal output limiting to ALL tools
        ret = self._apply_output_limits(ret, name, params)

        return ret

    def _apply_output_limits(
        self, result: Dict[str, Any], tool_name: str, params: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Apply smart output truncation to all tool results.

        Always truncates when limits exceeded, showing head + tail with helpful
        message to LLM about how to access specific parts.
        """

        # Never truncate error messages
        # if not result.get("success"):
        #    return result

        output = result.get("output", "")
        if not output:
            return result

        # Get limits for this tool
        tool_limits = self.TOOL_LIMITS.get(tool_name, {})
        max_lines = tool_limits.get("max_lines", self.DEFAULT_MAX_LINES)
        max_bytes = tool_limits.get("max_bytes", self.DEFAULT_MAX_BYTES)

        # First check byte limit (safety net for binary/malformed data)
        if len(output) > max_bytes:
            result = self._truncate_by_bytes(
                result, output, max_bytes, tool_name, params
            )
            return result

        # Then check line limit (primary mechanism)
        lines = output.split("\n")
        total_lines = len(lines)

        if total_lines > max_lines:
            result = self._truncate_by_lines(
                result, lines, max_lines, total_lines, tool_name, params
            )

        return result

    def _truncate_by_lines(
        self,
        result: Dict[str, Any],
        lines: List[str],
        max_lines: int,
        total_lines: int,
        tool_name: str,
        params: Dict[str, Any],
    ) -> Dict[str, Any]:
        """Truncate output by lines using smart head+tail strategy."""

        omitted_lines = total_lines - max_lines

        # Smart truncation: show head and tail
        head_lines = max_lines // 2
        tail_lines = max_lines - head_lines

        head = "\n".join(lines[:head_lines])
        tail = "\n".join(lines[-tail_lines:])

        # Build helpful message based on tool type
        guidance = self._build_truncation_guidance(
            tool_name, params, total_lines, omitted_lines
        )

        truncated_output = f"{head}\n\n{guidance}\n\n{tail}"

        result["output"] = truncated_output
        result["truncated"] = True
        result["truncated_lines"] = omitted_lines
        result["total_lines"] = total_lines

        return result

    def _truncate_by_bytes(
        self,
        result: Dict[str, Any],
        output: str,
        max_bytes: int,
        tool_name: str,
        params: Dict[str, Any],
    ) -> Dict[str, Any]:
        """Truncate by bytes (safety net for huge outputs)."""

        total_bytes = len(output)
        omitted_bytes = total_bytes - max_bytes

        # Smart truncation: head + tail
        head_bytes = max_bytes // 2
        tail_bytes = max_bytes // 2

        middle_msg = f"""
[OUTPUT TRUNCATED: {omitted_bytes:,} bytes omitted]
Total size: {total_bytes:,} bytes (limit: {max_bytes:,})
This output was too large. Showing first and last portions.

"""

        head = output[:head_bytes]
        tail = output[-tail_bytes:]

        result["output"] = head + middle_msg + tail
        result["truncated"] = True
        result["truncated_bytes"] = omitted_bytes
        result["total_bytes"] = total_bytes

        return result

    def _build_truncation_guidance(
        self,
        tool_name: str,
        params: Dict[str, Any],
        total_lines: int,
        omitted_lines: int,
    ) -> str:
        """Build helpful guidance message based on tool type."""

        guidance_header = f"""[OUTPUT TRUNCATED: {omitted_lines:,} lines omitted]
Total lines: {total_lines:,}
Showing: First ~{total_lines // 2} and last ~{total_lines // 2} lines"""

        # Tool-specific guidance on how to access omitted content
        if tool_name == "read_file":
            path = params.get("path", "")
            guidance = f"""{guidance_header}

To read specific line ranges from this file:
  - read_file(path="{path}", start_line=1, end_line=500)
  - read_file(path="{path}", start_line=5000, end_line=5500)

To search for specific content:
  - grep_files(query="function_name", path="{path}")
  
Example workflow for large files:
  1. Use grep_files to find the function/class you need
  2. Use read_file with start_line/end_line to read that section"""

        elif tool_name == "git_diff":
            guidance = f"""{guidance_header}

To see diff for specific files:
  - Use git_show with specific commit and examine files individually
  - Use grep_files to search within the diff output"""

        elif tool_name == "git_show":
            commit = params.get("commit", "HEAD")
            guidance = f"""{guidance_header}

To examine this commit's changes:
  - Use git_list_changed_files(commit="{commit}") to see affected files
  - Use git_show_file(commit="{commit}", filepath="path/to/file") for individual files"""

        elif tool_name == "grep_files":
            query = params.get("query", "")
            guidance = f"""{guidance_header}

Too many matches for "{query}":
  - Narrow your search with more specific terms
  - Search in a specific subdirectory
  - Use read_file with line numbers from these results"""

        elif tool_name == "list_files":
            guidance = f"""{guidance_header}

Directory has many files:
  - Use find_files with specific patterns: find_files(name="*.py")
  - List subdirectories individually"""

        else:
            # Generic guidance for other tools
            guidance = f"""{guidance_header}

Output was too large. Consider:
  - Breaking down your request into smaller queries
  - Using more specific parameters
  - Processing results in chunks"""

        return guidance

    def execute_tools(self, tool_calls: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Execute multiple tool calls.

        Continues executing all tools even if transition is requested.
        Raises WorkflowTransition after all tools complete.
        After all tools execute, checks if HITL was requested and raises
        HITLTransition if needed.

        Args:
            tool_calls: List of tool calls with 'name' and 'arguments'
                [{"name": "tool_name", "arguments": {...}}, ...]

        Returns:
            List of results: [{"success": bool, "output": str}, ...]

        Raises:
            WorkflowTransition: If transition tool was called
            HITLTransition: If ask_human tool was called
        """
        results = []
        transition_exception = None

        for tool_call in tool_calls:
            try:
                name = tool_call.get("name")
                params = tool_call.get("arguments", {})
                tool_call_id = tool_call.get("tool_call_id", "")

                # For ask_human, pass the tool_call_id so it can be stored
                if name == "ask_human":
                    params["_tool_call_id"] = tool_call_id

                result = self.execute_tool(name, params)
                results.append(result)

            except WorkflowTransition as e:
                # Save transition but continue executing other tools
                transition_exception = e
                results.append(
                    {
                        "success": True,
                        "output": f"Transition scheduled to: {e.next_node}",
                    }
                )

        # Check if HITL was requested (takes precedence over workflow transition)
        hitl_transition = self.ask_human_tool.finalize()
        if hitl_transition:
            raise hitl_transition

        # Raise transition after all tools complete (if no HITL)
        if transition_exception:
            raise transition_exception

        return results
