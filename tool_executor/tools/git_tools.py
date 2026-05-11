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
            
            # Check git config (both name and email are required)
            for config in ['user.name', 'user.email']:
                result = subprocess.run(
                    ['git', 'config', config],
                    cwd=self.cwd,
                    capture_output=True,
                    text=True
                )
                
                if not result.stdout.strip():
                    example = "'Your Name'" if config == 'user.name' else "'you@example.com'"
                    return {
                        "success": False,
                        "output": f"Git {config} not configured. Run: git config {config} {example}"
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
    - max_count (integer, optional): Number of commits (default: 20)
    - grep (string, optional): Search in commit messages
    
    Returns: List of commits
    """
    
    name = "git_log"
    MAX_COMMITS_ABSOLUTE = 500  # Never return more than this
    
    def __call__(self, params: Dict[str, Any]) -> Dict[str, Any]:
        try:
            max_count = params.get("max_count", 20)
            grep_pattern = params.get("grep")
            
            # Cap at absolute maximum
            if max_count > self.MAX_COMMITS_ABSOLUTE:
                max_count = self.MAX_COMMITS_ABSOLUTE
            
            # Build command
            cmd = ['git', 'log', f'--max-count={max_count}', '--oneline']
            
            if grep_pattern:
                cmd.extend(['--grep', grep_pattern])
            
            result = subprocess.run(
                cmd,
                cwd=self.cwd,
                capture_output=True,
                text=True,
                timeout=10
            )
            
            if result.returncode == 0:
                output = result.stdout.strip() or "(no commits)"
                
                # Add helpful header
                if output != "(no commits)":
                    lines = output.split('\n')
                    header = f"Git log (showing {len(lines)} commits)\n\n"
                    return {"success": True, "output": header + output}
                else:
                    return {"success": True, "output": output}
            else:
                return {"success": False, "output": result.stderr or "git log failed"}
            
        except subprocess.TimeoutExpired:
            return {"success": False, "output": "git log timed out"}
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
            commit = params.get("commit") or "HEAD"
            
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


class GitAm(BaseTool):
    """Apply patch file using git am.
    
    Parameters:
    - patch_path (string, required): Path to patch file (.patch or .mbox)
    
    Returns: Success status and error message if failed
    """
    
    name = "git_am"
    
    def __call__(self, params: Dict[str, Any]) -> Dict[str, Any]:
        try:
            patch_path = params.get("patch_path")
            
            if not patch_path:
                return {"success": False, "output": "Missing required parameter: patch_path"}
            
            # Apply patch
            result = subprocess.run(
                ['git', 'am', patch_path],
                cwd=self.cwd,
                capture_output=True,
                text=True
            )
            
            if result.returncode == 0:
                return {"success": True, "output": f"Successfully applied patch: {patch_path}"}
            else:
                error_msg = result.stderr or result.stdout or "git am failed"
                return {"success": False, "output": error_msg}
            
        except FileNotFoundError:
            return {"success": False, "output": "git command not found"}
        except Exception as e:
            return {"success": False, "output": f"Error applying patch: {str(e)}"}


class GitGetCommitHash(BaseTool):
    """Get commit hash.
    
    Parameters:
    - commit (string, optional): Commit reference (default: HEAD)
    - short (boolean, optional): Return short hash (default: false)
    
    Returns: Commit hash
    """
    
    name = "git_get_commit_hash"
    
    def __call__(self, params: Dict[str, Any]) -> Dict[str, Any]:
        try:
            commit = params.get("commit", "HEAD")
            short = params.get("short", False)
            
            cmd = ['git', 'rev-parse']
            if short:
                cmd.append('--short')
            cmd.append(commit)
            
            result = subprocess.run(
                cmd,
                cwd=self.cwd,
                capture_output=True,
                text=True
            )
            
            if result.returncode == 0:
                commit_hash = result.stdout.strip()
                return {"success": True, "output": commit_hash, "commit_hash": commit_hash}
            else:
                return {"success": False, "output": result.stderr or "Failed to get commit hash"}
            
        except FileNotFoundError:
            return {"success": False, "output": "git command not found"}
        except Exception as e:
            return {"success": False, "output": f"Error getting commit hash: {str(e)}"}


class GitGetCommitMessage(BaseTool):
    """Get commit message.
    
    Parameters:
    - commit (string, required): Commit hash or reference
    
    Returns: Commit message
    """
    
    name = "git_get_commit_message"
    
    def __call__(self, params: Dict[str, Any]) -> Dict[str, Any]:
        try:
            commit = params.get("commit")
            
            if not commit:
                return {"success": False, "output": "Missing required parameter: commit"}
            
            # Get commit message (body only, no header)
            result = subprocess.run(
                ['git', 'log', '-1', '--format=%B', commit],
                cwd=self.cwd,
                capture_output=True,
                text=True
            )
            
            if result.returncode == 0:
                message = result.stdout.strip()
                return {"success": True, "output": message, "message": message}
            else:
                return {"success": False, "output": result.stderr or "Failed to get commit message"}
            
        except FileNotFoundError:
            return {"success": False, "output": "git command not found"}
        except Exception as e:
            return {"success": False, "output": f"Error getting commit message: {str(e)}"}


class GitListChangedFiles(BaseTool):
    """List files changed in a commit.
    
    Parameters:
    - commit (string, required): Commit hash or reference
    
    Returns: Newline-separated list of changed files
    """
    
    name = "git_list_changed_files"
    
    def __call__(self, params: Dict[str, Any]) -> Dict[str, Any]:
        try:
            commit = params.get("commit")
            
            if not commit:
                return {"success": False, "output": "Missing required parameter: commit"}
            
            # List changed files
            result = subprocess.run(
                ['git', 'diff-tree', '--no-commit-id', '--name-only', '-r', commit],
                cwd=self.cwd,
                capture_output=True,
                text=True
            )
            
            if result.returncode == 0:
                files = result.stdout.strip()
                return {"success": True, "output": files, "files": files.split('\n') if files else []}
            else:
                return {"success": False, "output": result.stderr or "Failed to list changed files"}
            
        except FileNotFoundError:
            return {"success": False, "output": "git command not found"}
        except Exception as e:
            return {"success": False, "output": f"Error listing changed files: {str(e)}"}


class GitShowFile(BaseTool):
    """Show file content at a specific commit.
    
    Parameters:
    - commit (string, required): Commit hash or reference
    - filepath (string, required): Path to file
    
    Returns: File content at that commit
    """
    
    name = "git_show_file"
    
    def __call__(self, params: Dict[str, Any]) -> Dict[str, Any]:
        try:
            commit = params.get("commit")
            filepath = params.get("filepath")
            
            if not commit:
                return {"success": False, "output": "Missing required parameter: commit"}
            if not filepath:
                return {"success": False, "output": "Missing required parameter: filepath"}
            
            # Show file at commit
            result = subprocess.run(
                ['git', 'show', f'{commit}:{filepath}'],
                cwd=self.cwd,
                capture_output=True,
                text=True
            )
            
            if result.returncode == 0:
                return {"success": True, "output": result.stdout}
            else:
                return {"success": False, "output": result.stderr or "Failed to show file"}
            
        except FileNotFoundError:
            return {"success": False, "output": "git command not found"}
        except Exception as e:
            return {"success": False, "output": f"Error showing file: {str(e)}"}


class GitDiffCommit(BaseTool):
    """Show diff for a specific commit.
    
    Parameters:
    - commit (string, required): Commit hash or reference
    
    Returns: Diff output showing changes in that commit
    """
    
    name = "git_diff_commit"
    
    def __call__(self, params: Dict[str, Any]) -> Dict[str, Any]:
        try:
            commit = params.get("commit")
            
            if not commit:
                return {"success": False, "output": "Missing required parameter: commit"}
            
            # Show diff for commit (compare with parent)
            result = subprocess.run(
                ['git', 'diff', f'{commit}~1', commit],
                cwd=self.cwd,
                capture_output=True,
                text=True
            )
            
            if result.returncode == 0:
                output = result.stdout.strip() or "(no changes)"
                return {"success": True, "output": output}
            else:
                return {"success": False, "output": result.stderr or "Failed to show diff"}
            
        except FileNotFoundError:
            return {"success": False, "output": "git command not found"}
        except Exception as e:
            return {"success": False, "output": f"Error showing diff: {str(e)}"}
