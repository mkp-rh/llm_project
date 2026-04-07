"""Command execution tool for running shell commands."""

import subprocess
import shlex
from typing import Dict, Any
from pathlib import Path

from ..base import BaseTool


class RunCommandTool(BaseTool):
    """Execute shell commands in the working directory."""
    
    def __call__(self, params: Dict[str, Any]) -> Dict[str, Any]:
        """Execute a shell command.
        
        Runs command in configured working directory with timeout.
        Captures both stdout and stderr.
        
        Args:
            params: Dict containing:
                - command (required): Command to execute
                - timeout (optional): Timeout in seconds (default: 30)
        
        Returns:
            {"success": bool, "output": str}
        """
        command = params.get('command')
        if not command:
            return {
                'success': False,
                'output': 'Error: command parameter is required'
            }
        
        timeout = params.get('timeout', 30)
        
        # Basic security check: detect obvious path escapes
        # This is not comprehensive but catches simple cases
        if '..' in command or command.strip().startswith('/'):
            # Allow .. in common safe patterns like pip install or legitimate args
            # But block obvious directory traversal
            tokens = shlex.split(command)
            for token in tokens:
                if token.startswith('..') or (token.startswith('/') and not token.startswith('/dev/') and not token.startswith('/usr/')):
                    # Check if it's a path trying to escape cwd
                    try:
                        test_path = Path(self.cwd) / token
                        resolved = test_path.resolve()
                        cwd_resolved = Path(self.cwd).resolve()
                        resolved.relative_to(cwd_resolved)
                    except (ValueError, Exception):
                        return {
                            'success': False,
                            'output': f'Error: Command appears to reference paths outside working directory: {token}'
                        }
        
        try:
            # Execute command in working directory
            result = subprocess.run(
                command,
                shell=True,
                cwd=self.cwd,
                capture_output=True,
                text=True,
                timeout=timeout
            )
            
            # Combine stdout and stderr
            output = result.stdout
            if result.stderr:
                output += f"\n[stderr]\n{result.stderr}"
            
            return {
                'success': result.returncode == 0,
                'output': output or f"Command completed with exit code {result.returncode}"
            }
            
        except subprocess.TimeoutExpired:
            return {
                'success': False,
                'output': f'Error: Command timed out after {timeout} seconds'
            }
        except Exception as e:
            return {
                'success': False,
                'output': f'Error executing command: {str(e)}'
            }
