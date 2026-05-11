"""Search operation tools."""

import os
import subprocess
from typing import Dict, Any
from ..base import BaseTool


class GrepFiles(BaseTool):
    """Search for text in files.

    Parameters:
    - query (string, required): Text to search for
    - path (string, optional): Directory to search in (default: current)
    - pattern (string, optional): File pattern like "*.py" (default: all files)

    Returns: Lines containing the search text
    """

    name = "grep_files"

    def __call__(self, params: Dict[str, Any]) -> Dict[str, Any]:
        try:
            query = params.get("query")
            path = params.get("path", ".")
            pattern = params.get("pattern", "*")

            if not query:
                return {"success": False, "output": "Missing required parameter: query"}

            # Validate path
            error = self.validate_path(path)
            if error:
                return {"success": False, "output": error}

            full_path = os.path.join(self.cwd, path)

            # Use grep with limits
            result = subprocess.run(
                [
                    "grep",
                    "-r",
                    "-n",
                    "--max-count=50",  # Max 50 matches per file
                    "--exclude-dir=.git",
                    "--exclude-dir=__pycache__",
                    "--exclude=*.pyc",
                    "--exclude=*.o",
                    query,
                    full_path,
                ],
                capture_output=True,
                text=True,
                timeout=30,
            )

            if result.returncode == 0:
                # Make paths relative
                output_lines = []
                for line in result.stdout.strip().split("\n"):
                    if line:
                        # Make path relative to cwd
                        if line.startswith(self.cwd):
                            line = line[len(self.cwd) + 1 :]
                        line = line.lstrip("/")
                        output_lines.append(line)

                if not output_lines:
                    return {"success": True, "output": "(no matches)"}

                # Add header with match count
                output = f"Found {len(output_lines)} matches for '{query}'\n\n"
                output += "\n".join(output_lines)
                return {"success": True, "output": output}

            elif result.returncode == 1:
                return {"success": True, "output": "(no matches)"}
            else:
                return {"success": False, "output": result.stderr or "grep failed"}

        except subprocess.TimeoutExpired:
            return {"success": False, "output": "Search timed out after 30 seconds"}
        except FileNotFoundError:
            return {"success": False, "output": "grep command not found"}
        except Exception as e:
            return {"success": False, "output": f"Error searching files: {str(e)}"}


class FindFiles(BaseTool):
    """Find files by name pattern.

    Parameters:
    - name (string, required): Filename pattern (supports wildcards)
    - path (string, optional): Directory to search in (default: current)

    Returns: List of matching file paths
    """

    name = "find_files"

    def __call__(self, params: Dict[str, Any]) -> Dict[str, Any]:
        try:
            name = params.get("name")
            path = params.get("path", ".")

            if not name:
                return {"success": False, "output": "Missing required parameter: name"}

            # Validate path
            error = self.validate_path(path)
            if error:
                return {"success": False, "output": error}

            full_path = os.path.join(self.cwd, path)

            # Use find command
            result = subprocess.run(
                ["find", full_path, "-name", name], capture_output=True, text=True
            )

            if result.returncode == 0:
                # Make paths relative
                files = []
                for line in result.stdout.strip().split("\n"):
                    if line:
                        rel_path = os.path.relpath(line, self.cwd)
                        files.append(rel_path)

                output = "\n".join(sorted(files)) if files else "(no files found)"
                return {"success": True, "output": output}
            else:
                return {"success": False, "output": result.stderr or "find failed"}

        except FileNotFoundError:
            return {"success": False, "output": "find command not found"}
        except Exception as e:
            return {"success": False, "output": f"Error finding files: {str(e)}"}
