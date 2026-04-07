"""Unit tests for file tools."""

import unittest
import os
import sys
import tempfile
import shutil

# Add project root to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))))

from project.tool_executor import ToolManager
from project.knowledge_graph import KnowledgeGraph


class TestFileTools(unittest.TestCase):
    """Test file operation tools."""
    
    def setUp(self):
        """Create test fixtures."""
        self.test_dir = tempfile.mkdtemp()
        self.kg = KnowledgeGraph()
        self.work_queue = []
        self.node_context = {"node_id": "test", "valid_labels": [], "edges": {}}
        
        self.manager = ToolManager(
            self.test_dir,
            self.node_context,
            self.kg,
            self.work_queue
        )
    
    def tearDown(self):
        """Clean up."""
        if os.path.exists(self.test_dir):
            shutil.rmtree(self.test_dir)
    
    def test_write_and_read_file(self):
        """Test writing and reading a file."""
        # Write file
        result = self.manager.execute_tool("write_file", {
            "path": "test.txt",
            "content": "Hello, world!"
        })
        
        self.assertTrue(result["success"])
        
        # Read file
        result = self.manager.execute_tool("read_file", {"path": "test.txt"})
        
        self.assertTrue(result["success"])
        self.assertEqual(result["output"], "Hello, world!")
    
    def test_read_file_line_range(self):
        """Test reading file with line range."""
        # Write file with multiple lines
        content = "line1\nline2\nline3\nline4\nline5"
        self.manager.execute_tool("write_file", {
            "path": "multi.txt",
            "content": content
        })
        
        # Read lines 2-3
        result = self.manager.execute_tool("read_file", {
            "path": "multi.txt",
            "start_line": 2,
            "end_line": 3
        })
        
        self.assertTrue(result["success"])
        self.assertEqual(result["output"], "line2\nline3\n")
    
    def test_read_nonexistent_file(self):
        """Test reading non-existent file."""
        result = self.manager.execute_tool("read_file", {"path": "nonexistent.txt"})
        
        self.assertFalse(result["success"])
        self.assertIn("not found", result["output"])
    
    def test_replace_in_file(self):
        """Test replacing text in file."""
        # Create file
        self.manager.execute_tool("write_file", {
            "path": "test.txt",
            "content": "hello world hello"
        })
        
        # Replace
        result = self.manager.execute_tool("replace_in_file", {
            "path": "test.txt",
            "search": "hello",
            "replace": "goodbye"
        })
        
        self.assertTrue(result["success"])
        self.assertIn("2 replacement", result["output"])
        
        # Verify
        read_result = self.manager.execute_tool("read_file", {"path": "test.txt"})
        self.assertEqual(read_result["output"], "goodbye world goodbye")
    
    def test_regex_replace_in_file(self):
        """Test regex replacement in file."""
        # Create file
        self.manager.execute_tool("write_file", {
            "path": "test.txt",
            "content": "apple123 banana456 cherry789"
        })
        
        # Replace numbers with spaces preserved
        result = self.manager.execute_tool("regex_replace_in_file", {
            "path": "test.txt",
            "pattern": r"(\d+)",
            "replacement": "XXX"
        })
        
        self.assertTrue(result["success"])
        
        # Verify (spaces around numbers are in the original string)
        read_result = self.manager.execute_tool("read_file", {"path": "test.txt"})
        self.assertEqual(read_result["output"], "appleXXX bananaXXX cherryXXX")
    
    def test_list_files(self):
        """Test listing files."""
        # Create some files
        for name in ["file1.txt", "file2.txt", "data.csv"]:
            path = os.path.join(self.test_dir, name)
            with open(path, 'w') as f:
                f.write("test")
        
        # List all files
        result = self.manager.execute_tool("list_files", {})
        
        self.assertTrue(result["success"])
        self.assertIn("file1.txt", result["output"])
        self.assertIn("file2.txt", result["output"])
    
    def test_list_files_with_pattern(self):
        """Test listing files with pattern."""
        # Create files
        for name in ["file1.txt", "file2.txt", "data.csv"]:
            path = os.path.join(self.test_dir, name)
            with open(path, 'w') as f:
                f.write("test")
        
        # List only .txt files
        result = self.manager.execute_tool("list_files", {"pattern": "*.txt"})
        
        self.assertTrue(result["success"])
        self.assertIn("file1.txt", result["output"])
        self.assertNotIn("data.csv", result["output"])
    
    def test_copy_file(self):
        """Test copying file."""
        # Create source file
        self.manager.execute_tool("write_file", {
            "path": "source.txt",
            "content": "copy me"
        })
        
        # Copy
        result = self.manager.execute_tool("copy_file", {
            "source": "source.txt",
            "dest": "dest.txt"
        })
        
        self.assertTrue(result["success"])
        
        # Verify both exist
        read_result = self.manager.execute_tool("read_file", {"path": "dest.txt"})
        self.assertEqual(read_result["output"], "copy me")
    
    def test_move_file(self):
        """Test moving file."""
        # Create source file
        self.manager.execute_tool("write_file", {
            "path": "source.txt",
            "content": "move me"
        })
        
        # Move
        result = self.manager.execute_tool("move_file", {
            "source": "source.txt",
            "dest": "dest.txt"
        })
        
        self.assertTrue(result["success"])
        
        # Verify source is gone
        read_result = self.manager.execute_tool("read_file", {"path": "source.txt"})
        self.assertFalse(read_result["success"])
        
        # Verify dest exists
        read_result = self.manager.execute_tool("read_file", {"path": "dest.txt"})
        self.assertEqual(read_result["output"], "move me")
    
    def test_delete_file(self):
        """Test deleting file."""
        # Create file
        self.manager.execute_tool("write_file", {
            "path": "delete_me.txt",
            "content": "delete"
        })
        
        # Delete
        result = self.manager.execute_tool("delete_file", {"path": "delete_me.txt"})
        
        self.assertTrue(result["success"])
        
        # Verify deleted
        read_result = self.manager.execute_tool("read_file", {"path": "delete_me.txt"})
        self.assertFalse(read_result["success"])
    
    def test_make_directory(self):
        """Test creating directory."""
        result = self.manager.execute_tool("make_directory", {"path": "newdir"})
        
        self.assertTrue(result["success"])
        
        # Verify directory exists
        dir_path = os.path.join(self.test_dir, "newdir")
        self.assertTrue(os.path.isdir(dir_path))
    
    def test_path_validation(self):
        """Test that path validation prevents escaping."""
        result = self.manager.execute_tool("read_file", {"path": "../outside.txt"})
        
        self.assertFalse(result["success"])
        self.assertIn("within working directory", result["output"])


if __name__ == '__main__':
    unittest.main()
