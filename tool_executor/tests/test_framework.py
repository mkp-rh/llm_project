"""Unit tests for tool executor core framework."""

import unittest
import os
import sys
import tempfile
import shutil

# Add project root to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))))

from project.tool_executor import WorkflowTransition, BaseTool, ToolManager
from project.knowledge_graph import KnowledgeGraph


class TestWorkflowTransition(unittest.TestCase):
    """Test WorkflowTransition exception."""
    
    def test_create_exception(self):
        """Test creating transition exception."""
        kg = KnowledgeGraph()
        exc = WorkflowTransition("next_node", kg)
        
        self.assertEqual(exc.next_node, "next_node")
        self.assertIsInstance(exc.knowledge_graph, KnowledgeGraph)
        self.assertIn("next_node", str(exc))


class TestBaseTool(unittest.TestCase):
    """Test BaseTool class."""
    
    def setUp(self):
        """Create test fixtures."""
        self.test_dir = tempfile.mkdtemp()
        self.kg = KnowledgeGraph()
        self.node_context = {
            "node_id": "test_node",
            "valid_labels": ["success", "failure"],
            "edges": {"success": "next_node", "failure": "error_node"}
        }
        
        # Mock manager
        class MockManager:
            def __init__(self, cwd, node_context, kg):
                self.cwd = cwd
                self.node_context = node_context
                self.knowledge_graph = kg
        
        self.manager = MockManager(self.test_dir, self.node_context, self.kg)
    
    def tearDown(self):
        """Clean up."""
        if os.path.exists(self.test_dir):
            shutil.rmtree(self.test_dir)
    
    def test_base_tool_init(self):
        """Test BaseTool initialization."""
        tool = BaseTool(self.manager)
        
        self.assertEqual(tool.cwd, self.test_dir)
        self.assertEqual(tool.node_context, self.node_context)
        self.assertEqual(tool.knowledge_graph, self.kg)
    
    def test_base_tool_call_not_implemented(self):
        """Test that BaseTool raises NotImplementedError."""
        tool = BaseTool(self.manager)
        
        with self.assertRaises(NotImplementedError):
            tool({})
    
    def test_validate_path_valid(self):
        """Test path validation for valid path."""
        tool = BaseTool(self.manager)
        
        error = tool.validate_path("subdir/file.txt")
        self.assertIsNone(error)
    
    def test_validate_path_invalid(self):
        """Test path validation for invalid path."""
        tool = BaseTool(self.manager)
        
        error = tool.validate_path("../outside/file.txt")
        self.assertIsNotNone(error)
        self.assertIn("within working directory", error)


class TestToolManager(unittest.TestCase):
    """Test ToolManager class."""
    
    def setUp(self):
        """Create test fixtures."""
        self.test_dir = tempfile.mkdtemp()
        self.kg = KnowledgeGraph()
        self.work_queue = []
        self.node_context = {
            "node_id": "test_node",
            "valid_labels": ["success"],
            "edges": {"success": "next_node"}
        }
        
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
    
    def test_manager_init(self):
        """Test ToolManager initialization."""
        self.assertEqual(self.manager.cwd, self.test_dir)
        self.assertEqual(self.manager.node_context, self.node_context)
        self.assertIsNotNone(self.manager.tools)
        self.assertIn("read_file", self.manager.tools)
        self.assertIn("transition", self.manager.tools)
    
    def test_get_tool_definitions(self):
        """Test getting tool definitions."""
        definitions = self.manager.get_tool_definitions()
        
        self.assertIsInstance(definitions, list)
        self.assertGreater(len(definitions), 0)
        
        # Check structure of first tool (new structured format)
        first_def = definitions[0]
        self.assertIn("type", first_def)
        self.assertIn("name", first_def)
        self.assertIn("description", first_def)
        self.assertIn("parameters", first_def)
        
        # Verify structured format
        self.assertEqual(first_def["type"], "function")
        self.assertIsInstance(first_def["parameters"], dict)
        self.assertEqual(first_def["parameters"]["type"], "object")
    
    def test_execute_unknown_tool(self):
        """Test executing unknown tool."""
        result = self.manager.execute_tool("nonexistent", {})
        
        self.assertFalse(result["success"])
        self.assertIn("Unknown tool", result["output"])
    
    def test_execute_tool(self):
        """Test executing a valid tool."""
        # Create a test file
        test_file = os.path.join(self.test_dir, "test.txt")
        with open(test_file, 'w') as f:
            f.write("test content")
        
        result = self.manager.execute_tool("read_file", {"path": "test.txt"})
        
        self.assertTrue(result["success"])
        self.assertIn("test content", result["output"])
    
    def test_execute_multiple_tools(self):
        """Test executing multiple tools."""
        # Create test file
        test_file = os.path.join(self.test_dir, "test.txt")
        with open(test_file, 'w') as f:
            f.write("test")
        
        tool_calls = [
            {"name": "read_file", "arguments": {"path": "test.txt"}},
            {"name": "list_files", "arguments": {}}
        ]
        
        results = self.manager.execute_tools(tool_calls)
        
        self.assertEqual(len(results), 2)
        self.assertTrue(results[0]["success"])
        self.assertTrue(results[1]["success"])
    
    def test_execute_tools_with_transition(self):
        """Test that transition exception is raised after all tools execute."""
        # Create test file
        test_file = os.path.join(self.test_dir, "test.txt")
        with open(test_file, 'w') as f:
            f.write("test")
        
        tool_calls = [
            {"name": "read_file", "arguments": {"path": "test.txt"}},
            {"name": "transition", "arguments": {"decision": "success"}},
            {"name": "list_files", "arguments": {}}
        ]
        
        with self.assertRaises(WorkflowTransition) as ctx:
            self.manager.execute_tools(tool_calls)
        
        # Verify next node
        self.assertEqual(ctx.exception.next_node, "next_node")
        
        # Verify work queue was updated
        self.assertEqual(len(self.work_queue), 1)
        self.assertEqual(self.work_queue[0][0], "next_node")


class TestToolResultFormat(unittest.TestCase):
    """Test that all tools return correct format."""
    
    def setUp(self):
        """Create test fixtures."""
        self.test_dir = tempfile.mkdtemp()
        self.kg = KnowledgeGraph()
        self.work_queue = []
        self.node_context = {
            "node_id": "test",
            "valid_labels": ["ok"],
            "edges": {"ok": "next"}
        }
        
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
    
    def test_result_format(self):
        """Test that tools return correct format."""
        # Test with a simple tool
        result = self.manager.execute_tool("list_files", {})
        
        self.assertIn("success", result)
        self.assertIn("output", result)
        self.assertIsInstance(result["success"], bool)
        self.assertIsInstance(result["output"], str)
    
    def test_error_format(self):
        """Test that errors are returned correctly."""
        result = self.manager.execute_tool("read_file", {"path": "nonexistent.txt"})
        
        self.assertFalse(result["success"])
        self.assertIn("output", result)
        self.assertIsInstance(result["output"], str)


if __name__ == '__main__':
    unittest.main()
