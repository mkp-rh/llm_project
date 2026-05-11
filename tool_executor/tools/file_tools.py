"""File operation tools."""

import os
import re
import shutil
import subprocess
from typing import Dict, Any
from ..base import BaseTool


class ReadFile(BaseTool):
    """Read file contents with support for line ranges.

    For large files (>1000 lines), use start_line and end_line parameters
    to read specific sections efficiently.

    Parameters:
    - path (string, required): File path
    - start_line (integer, optional): Starting line number (1-indexed)
    - end_line (integer, optional): Ending line number (inclusive)

    Returns: File contents (full or line range)

    Examples:
        # Read full file (will be truncated if too large)
        read_file(path="src/main.c")

        # Read specific range
        read_file(path="src/main.c", start_line=100, end_line=200)

        # Read first 500 lines
        read_file(path="src/main.c", start_line=1, end_line=500)
    """

    name = "read_file"

    def __call__(self, params: Dict[str, Any]) -> Dict[str, Any]:
        try:
            path = params.get("path")
            if not path:
                return {"success": False, "output": "Missing required parameter: path"}

            # Validate path
            error = self.validate_path(path)
            if error:
                return {"success": False, "output": error}

            full_path = os.path.join(self.cwd, path)

            # Check if file is binary
            try:
                with open(full_path, "r", encoding="utf-8") as f:
                    f.read(512)  # Try reading first 512 bytes
            except UnicodeDecodeError:
                return {
                    "success": False,
                    "output": f"File appears to be binary: {path}",
                }

            # Read file
            with open(full_path, "r", encoding="utf-8") as f:
                lines = f.readlines()

            total_lines = len(lines)

            # Handle line range
            start_line = params.get("start_line")
            end_line = params.get("end_line")

            if isinstance(start_line, str):
                start_line = int(start_line)
            if isinstance(end_line, str):
                start_line = int(end_line)
            if start_line is not None or end_line is not None:
                # User requested specific range
                start = (start_line - 1) if start_line else 0
                end = end_line if end_line else len(lines)

                # Validate range
                if start < 0 or start >= total_lines:
                    return {
                        "success": False,
                        "output": f"start_line {start_line} out of range (file has {total_lines} lines)",
                    }
                if end > total_lines:
                    end = total_lines

                lines = lines[start:end]
                content = "".join(lines)

                # Add context info
                actual_end = min(end, total_lines)
                header = f"File: {path} (lines {start + 1}-{actual_end} of {total_lines})\n\n"
                return {"success": True, "output": header + content}

            # Full file read - will be truncated by manager if too large
            content = "".join(lines)

            # Add file context
            header = f"File: {path} ({total_lines} lines)\n\n"
            return {"success": True, "output": header + content}

        except FileNotFoundError:
            return {"success": False, "output": f"File not found: {path}"}
        except PermissionError:
            return {"success": False, "output": f"Permission denied: {path}"}
        except Exception as e:
            return {"success": False, "output": f"Error reading file: {str(e)}"}


class WriteFile(BaseTool):
    """Write content to file (overwrites existing file).

    Parameters:
    - path (string, required): File path
    - content (string, required): Content to write

    Returns: Success confirmation
    """

    name = "write_file"

    def __call__(self, params: Dict[str, Any]) -> Dict[str, Any]:
        try:
            path = params.get("path")
            content = params.get("content")

            if not path:
                return {"success": False, "output": "Missing required parameter: path"}
            if content is None:
                return {
                    "success": False,
                    "output": "Missing required parameter: content",
                }

            # Validate path
            error = self.validate_path(path)
            if error:
                return {"success": False, "output": error}

            full_path = os.path.join(self.cwd, path)

            # Create parent directory if needed
            os.makedirs(os.path.dirname(full_path), exist_ok=True)

            with open(full_path, "w") as f:
                f.write(content)

            return {"success": True, "output": f"Wrote {len(content)} bytes to {path}"}

        except PermissionError:
            return {"success": False, "output": f"Permission denied: {path}"}
        except Exception as e:
            return {"success": False, "output": f"Error writing file: {str(e)}"}


class ReplaceInFile(BaseTool):
    """Replace text in file using exact match.

    Parameters:
    - path (string, required): File path
    - search (string, required): Text to find
    - replace (string, required): Replacement text
    - all (boolean, optional): Replace all occurrences (default: true)

    Returns: Number of replacements made
    """

    name = "replace_in_file"

    def __call__(self, params: Dict[str, Any]) -> Dict[str, Any]:
        try:
            path = params.get("path")
            search = params.get("search")
            replace = params.get("replace")
            replace_all = params.get("all", True)

            if not path or search is None or replace is None:
                return {
                    "success": False,
                    "output": "Missing required parameters: path, search, replace",
                }

            # Validate path
            error = self.validate_path(path)
            if error:
                return {"success": False, "output": error}

            full_path = os.path.join(self.cwd, path)

            with open(full_path, "r") as f:
                content = f.read()

            if replace_all:
                count = content.count(search)
                new_content = content.replace(search, replace)
            else:
                count = 1 if search in content else 0
                new_content = content.replace(search, replace, 1)

            with open(full_path, "w") as f:
                f.write(new_content)

            return {"success": True, "output": f"Made {count} replacement(s) in {path}"}

        except FileNotFoundError:
            return {"success": False, "output": f"File not found: {path}"}
        except Exception as e:
            return {"success": False, "output": f"Error replacing in file: {str(e)}"}


class RegexReplaceInFile(BaseTool):
    """Replace text in file using regex pattern.

    Parameters:
    - path (string, required): File path
    - pattern (string, required): Regex pattern to match
    - replacement (string, required): Replacement text (supports \\1, \\2 groups)

    Returns: Number of replacements made
    """

    name = "regex_replace_in_file"

    def __call__(self, params: Dict[str, Any]) -> Dict[str, Any]:
        try:
            path = params.get("path")
            pattern = params.get("pattern")
            replacement = params.get("replacement")

            if not path or not pattern or replacement is None:
                return {
                    "success": False,
                    "output": "Missing required parameters: path, pattern, replacement",
                }

            # Validate path
            error = self.validate_path(path)
            if error:
                return {"success": False, "output": error}

            full_path = os.path.join(self.cwd, path)

            with open(full_path, "r") as f:
                content = f.read()

            new_content, count = re.subn(pattern, replacement, content)

            with open(full_path, "w") as f:
                f.write(new_content)

            return {
                "success": True,
                "output": f"Made {count} regex replacement(s) in {path}",
            }

        except FileNotFoundError:
            return {"success": False, "output": f"File not found: {path}"}
        except re.error as e:
            return {"success": False, "output": f"Invalid regex pattern: {str(e)}"}
        except Exception as e:
            return {"success": False, "output": f"Error in regex replace: {str(e)}"}


class ListFiles(BaseTool):
    """List files in directory.

    Parameters:
    - path (string, optional): Directory path (default: current)
    - pattern (string, optional): Glob pattern like "*.py"

    Returns: List of file paths
    """

    name = "list_files"

    def __call__(self, params: Dict[str, Any]) -> Dict[str, Any]:
        try:
            path = params.get("path", ".")
            pattern = params.get("pattern", "*")

            # Validate path
            error = self.validate_path(path)
            if error:
                return {"success": False, "output": error}

            full_path = os.path.join(self.cwd, path)

            # Use glob
            import glob

            search_pattern = os.path.join(full_path, pattern)
            files = glob.glob(search_pattern)

            # Make relative to cwd
            rel_files = [os.path.relpath(f, self.cwd) for f in files]
            rel_files.sort()

            output = "\n".join(rel_files) if rel_files else "(no files found)"
            return {"success": True, "output": output}

        except Exception as e:
            return {"success": False, "output": f"Error listing files: {str(e)}"}


class CopyFile(BaseTool):
    """Copy file to new location.

    Parameters:
    - source (string, required): Source file path
    - dest (string, required): Destination file path

    Returns: Success confirmation
    """

    name = "copy_file"

    def __call__(self, params: Dict[str, Any]) -> Dict[str, Any]:
        try:
            source = params.get("source")
            dest = params.get("dest")

            if not source or not dest:
                return {
                    "success": False,
                    "output": "Missing required parameters: source, dest",
                }

            # Validate paths
            error = self.validate_path(source)
            if error:
                return {"success": False, "output": f"Source: {error}"}

            error = self.validate_path(dest)
            if error:
                return {"success": False, "output": f"Destination: {error}"}

            full_source = os.path.join(self.cwd, source)
            full_dest = os.path.join(self.cwd, dest)

            shutil.copy2(full_source, full_dest)

            return {"success": True, "output": f"Copied {source} to {dest}"}

        except FileNotFoundError:
            return {"success": False, "output": f"Source file not found: {source}"}
        except Exception as e:
            return {"success": False, "output": f"Error copying file: {str(e)}"}


class MoveFile(BaseTool):
    """Move/rename file.

    Parameters:
    - source (string, required): Source file path
    - dest (string, required): Destination file path

    Returns: Success confirmation
    """

    name = "move_file"

    def __call__(self, params: Dict[str, Any]) -> Dict[str, Any]:
        try:
            source = params.get("source")
            dest = params.get("dest")

            if not source or not dest:
                return {
                    "success": False,
                    "output": "Missing required parameters: source, dest",
                }

            # Validate paths
            error = self.validate_path(source)
            if error:
                return {"success": False, "output": f"Source: {error}"}

            error = self.validate_path(dest)
            if error:
                return {"success": False, "output": f"Destination: {error}"}

            full_source = os.path.join(self.cwd, source)
            full_dest = os.path.join(self.cwd, dest)

            shutil.move(full_source, full_dest)

            return {"success": True, "output": f"Moved {source} to {dest}"}

        except FileNotFoundError:
            return {"success": False, "output": f"Source file not found: {source}"}
        except Exception as e:
            return {"success": False, "output": f"Error moving file: {str(e)}"}


class DeleteFile(BaseTool):
    """Delete file.

    Parameters:
    - path (string, required): File path to delete

    Returns: Success confirmation
    """

    name = "delete_file"

    def __call__(self, params: Dict[str, Any]) -> Dict[str, Any]:
        try:
            path = params.get("path")

            if not path:
                return {"success": False, "output": "Missing required parameter: path"}

            # Validate path
            error = self.validate_path(path)
            if error:
                return {"success": False, "output": error}

            full_path = os.path.join(self.cwd, path)

            os.remove(full_path)

            return {"success": True, "output": f"Deleted {path}"}

        except FileNotFoundError:
            return {"success": False, "output": f"File not found: {path}"}
        except Exception as e:
            return {"success": False, "output": f"Error deleting file: {str(e)}"}


class MakeDirectory(BaseTool):
    """Create directory.

    Parameters:
    - path (string, required): Directory path to create

    Returns: Success confirmation
    """

    name = "make_directory"

    def __call__(self, params: Dict[str, Any]) -> Dict[str, Any]:
        try:
            path = params.get("path")

            if not path:
                return {"success": False, "output": "Missing required parameter: path"}

            # Validate path
            error = self.validate_path(path)
            if error:
                return {"success": False, "output": error}

            full_path = os.path.join(self.cwd, path)

            os.makedirs(full_path, exist_ok=True)

            return {"success": True, "output": f"Created directory {path}"}

        except Exception as e:
            return {"success": False, "output": f"Error creating directory: {str(e)}"}
