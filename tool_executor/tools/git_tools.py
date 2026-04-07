"""Git operation tools."""

import os
import subprocess
from typing import Dict, Any
from ..base import BaseTool


class GitAdd(BaseTool):
    """Stage files for commit.
    
    Parameters:
    - files (string, required): File paths space-separated or "." for all
    
    Returns: Success status
    """
    
    name = "git_add"
    
    def __call__(self, params: Dict[str, Any]) -> Dict[str, Any]:
        try:
            files = params.get("files")
            
            if not files:
                return {"success": False, "output": "Missing required parameter: files"}
            
            # Run git add
            result = subprocess.run(
                ['git', 'add'] + files.split(),
                cwd=self.cwd,
                capture_output=True,
                text=True
            )
            
            if result.returncode == 0:
                return {"success": True, "output": f"Staged: {files}"}
            else:
                return {"success": False, "output": result.stderr or "git add failed"}
            
        except FileNotFoundError:
            return {"success": False, "output": "git command not found"}
        except Exception as e:
            return {"success": False, "output": f"Error staging files: {str(e)}"}


class GitCommit(BaseTool):
    """Create git commit.
    
    Parameters:
    - message (string, required): Commit message
    
    Returns: Commit hash
    """
    
    name = "git_commit"
    
    def __call__(self, params: Dict[str, Any]) -> Dict[str, Any]:
        try:
            message = params.get("message")
            
            if not message:
                return {"success": False, "output": "Missing required parameter: message"}
            
            # Check git config
            result = subprocess.run(
                ['git', 'config', 'user.name'],
                cwd=self.cwd,
                capture_output=True,
                text=True
            )
            
            if not result.stdout.strip():
                return {
                    "success": False,
                    "output": "Git user.name not configured. Run: git config user.name 'Your Name'"
                }
            
            # Create commit
            result = subprocess.run(
                ['git', 'commit', '-m', message],
                cwd=self.cwd,
                capture_output=True,
                text=True
            )
            
            if result.returncode == 0:
                # Get commit hash
                hash_result = subprocess.run(
                    ['git', 'rev-parse', 'HEAD'],
                    cwd=self.cwd,
                    capture_output=True,
                    text=True
                )
                commit_hash = hash_result.stdout.strip()[:8]
                return {"success": True, "output": f"Created commit {commit_hash}: {message}"}
            else:
                return {"success": False, "output": result.stderr or result.stdout}
            
        except FileNotFoundError:
            return {"success": False, "output": "git command not found"}
        except Exception as e:
            return {"success": False, "output": f"Error creating commit: {str(e)}"}


class GitLog(BaseTool):
    """View git commit history.
    
    Parameters:
    - max_count (integer, optional): Number of commits (default: 10)
    - grep (string, optional): Search in commit messages
    
    Returns: List of commits
    """
    
    name = "git_log"
    
    def __call__(self, params: Dict[str, Any]) -> Dict[str, Any]:
        try:
            max_count = params.get("max_count", 10)
            grep_pattern = params.get("grep")
            
            # Build command
            cmd = ['git', 'log', f'--max-count={max_count}', '--oneline']
            
            if grep_pattern:
                cmd.extend(['--grep', grep_pattern])
            
            result = subprocess.run(
                cmd,
                cwd=self.cwd,
                capture_output=True,
                text=True
            )
            
            if result.returncode == 0:
                output = result.stdout.strip() or "(no commits)"
                return {"success": True, "output": output}
            else:
                return {"success": False, "output": result.stderr or "git log failed"}
            
        except FileNotFoundError:
            return {"success": False, "output": "git command not found"}
        except Exception as e:
            return {"success": False, "output": f"Error reading git log: {str(e)}"}


class GitShow(BaseTool):
    """Show git commit details.
    
    Parameters:
    - commit (string, optional): Commit hash (default: HEAD)
    
    Returns: Commit details and diff
    """
    
    name = "git_show"
    
    def __call__(self, params: Dict[str, Any]) -> Dict[str, Any]:
        try:
            commit = params.get("commit", "HEAD")
            
            result = subprocess.run(
                ['git', 'show', commit],
                cwd=self.cwd,
                capture_output=True,
                text=True
            )
            
            if result.returncode == 0:
                return {"success": True, "output": result.stdout}
            else:
                return {"success": False, "output": result.stderr or "git show failed"}
            
        except FileNotFoundError:
            return {"success": False, "output": "git command not found"}
        except Exception as e:
            return {"success": False, "output": f"Error showing commit: {str(e)}"}


class GitDiff(BaseTool):
    """Show git differences.
    
    Parameters:
    - staged (boolean, optional): Show staged changes (default: false)
    - commit (string, optional): Compare with specific commit
    
    Returns: Diff output
    """
    
    name = "git_diff"
    
    def __call__(self, params: Dict[str, Any]) -> Dict[str, Any]:
        try:
            staged = params.get("staged", False)
            commit = params.get("commit")
            
            # Build command
            cmd = ['git', 'diff']
            
            if staged:
                cmd.append('--staged')
            
            if commit:
                cmd.append(commit)
            
            result = subprocess.run(
                cmd,
                cwd=self.cwd,
                capture_output=True,
                text=True
            )
            
            if result.returncode == 0:
                output = result.stdout.strip() or "(no changes)"
                return {"success": True, "output": output}
            else:
                return {"success": False, "output": result.stderr or "git diff failed"}
            
        except FileNotFoundError:
            return {"success": False, "output": "git command not found"}
        except Exception as e:
            return {"success": False, "output": f"Error getting diff: {str(e)}"}
