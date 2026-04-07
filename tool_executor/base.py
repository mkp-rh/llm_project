"""Base tool class."""

from typing import Dict, Any, Optional


class BaseTool:
    """Base class for all tools.
    
    All tools must:
    - Define a 'name' attribute
    - Define a docstring for LLM
    - Implement __call__ method
    - Return {"success": bool, "output": str}
    - Never raise exceptions (except WorkflowTransition)
    """
    
    name: str = "base_tool"  # Override in subclass
    
    def __init__(self, manager, work_queue=None):
        """Initialize tool.
        
        Args:
            manager: ToolManager instance
            work_queue: Work queue (only used by transition tool)
        """
        self.manager = manager
        self.cwd = manager.cwd
        self.node_context = manager.node_context
        self.knowledge_graph = manager.knowledge_graph
        self.work_queue = work_queue
    
    def __call__(self, params: Dict[str, Any]) -> Dict[str, Any]:
        """Execute the tool.
        
        Args:
            params: Tool parameters as dictionary
            
        Returns:
            {"success": bool, "output": str}
            
        Raises:
            NotImplementedError: If not overridden by subclass
        """
        raise NotImplementedError(f"{self.__class__.__name__} must implement __call__")
    
    def validate_path(self, path: str) -> Optional[str]:
        """Validate that path is within working directory.
        
        Args:
            path: Path to validate (can be relative like ".", "..", or "foo/bar")
            
        Returns:
            None if valid, error message if invalid
        """
        from pathlib import Path
        
        try:
            # Resolve both paths to absolute, normalized forms
            cwd_resolved = Path(self.cwd).resolve()
            requested_resolved = (Path(self.cwd) / path).resolve()
            
            # Check if requested path is within cwd by computing relative path
            # This will raise ValueError if requested_resolved is not within cwd_resolved
            requested_resolved.relative_to(cwd_resolved)
            
            return None  # Valid
        except ValueError:
            # Path is outside working directory
            return f"Path must be within working directory: {path}"
        except Exception as e:
            # Other errors (permissions, etc.)
            return f"Invalid path: {path} ({str(e)})"
