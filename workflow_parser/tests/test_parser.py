"""Unit tests for WorkflowParser."""

import unittest
import os
from project.workflow_parser import WorkflowParser, WorkflowParseError


class TestWorkflowParserBasics(unittest.TestCase):
    """Test basic WorkflowParser functionality."""
    
    def setUp(self):
        """Set up test fixtures."""
        self.test_dir = os.path.dirname(__file__)
        self.workflows_dir = os.path.join(self.test_dir, 'test_workflows')
    
    def test_parse_simple_workflow(self):
        """Test parsing a simple valid workflow."""
        workflow_path = os.path.join(self.workflows_dir, 'simple_workflow.dot')
        parser = WorkflowParser(workflow_path)
        
        self.assertIsNotNone(parser)
        self.assertEqual(len(parser.get_all_nodes()), 4)
    
    def test_file_not_found(self):
        """Test error when file doesn't exist."""
        with self.assertRaises(FileNotFoundError):
            WorkflowParser('nonexistent.dot')
    
    def test_get_all_nodes(self):
        """Test getting all node IDs."""
        workflow_path = os.path.join(self.workflows_dir, 'simple_workflow.dot')
        parser = WorkflowParser(workflow_path)
        
        nodes = parser.get_all_nodes()
        self.assertIn('start', nodes)
        self.assertIn('analyze', nodes)
        self.assertIn('fix', nodes)
        self.assertIn('done', nodes)
    
    def test_repr(self):
        """Test string representation."""
        workflow_path = os.path.join(self.workflows_dir, 'simple_workflow.dot')
        parser = WorkflowParser(workflow_path)
        
        repr_str = repr(parser)
        self.assertIn('4 nodes', repr_str)
        self.assertIn('4 edges', repr_str)


class TestWorkflowParserStartNode(unittest.TestCase):
    """Test start node detection."""
    
    def setUp(self):
        """Set up test fixtures."""
        self.test_dir = os.path.dirname(__file__)
        self.workflows_dir = os.path.join(self.test_dir, 'test_workflows')
    
    def test_get_start_node(self):
        """Test getting start node."""
        workflow_path = os.path.join(self.workflows_dir, 'simple_workflow.dot')
        parser = WorkflowParser(workflow_path)
        
        start = parser.get_start_node()
        self.assertEqual(start, 'start')
    
    def test_no_start_node(self):
        """Test error when no start node."""
        workflow_path = os.path.join(self.workflows_dir, 'no_start.dot')
        parser = WorkflowParser(workflow_path)
        
        with self.assertRaises(WorkflowParseError) as ctx:
            parser.get_start_node()
        
        self.assertIn('No start node', str(ctx.exception))
    
    def test_multiple_start_nodes(self):
        """Test error when multiple start nodes."""
        workflow_path = os.path.join(self.workflows_dir, 'multiple_starts.dot')
        parser = WorkflowParser(workflow_path)
        
        with self.assertRaises(WorkflowParseError) as ctx:
            parser.get_start_node()
        
        self.assertIn('Multiple start nodes', str(ctx.exception))


class TestWorkflowParserNodeInfo(unittest.TestCase):
    """Test node information retrieval."""
    
    def setUp(self):
        """Set up test fixtures."""
        self.test_dir = os.path.dirname(__file__)
        self.workflows_dir = os.path.join(self.test_dir, 'test_workflows')
        workflow_path = os.path.join(self.workflows_dir, 'simple_workflow.dot')
        self.parser = WorkflowParser(workflow_path)
    
    def test_get_node_info(self):
        """Test getting node information."""
        info = self.parser.get_node_info('analyze')
        
        self.assertEqual(info['id'], 'analyze')
        self.assertEqual(info['label'], 'Analyze Code')
        self.assertEqual(info['keyword'], 'accurate')
        self.assertIn('Analyze the code', info['prompt'])
        self.assertIn('Invalid format', info['error_prompt'])
    
    def test_get_node_info_with_edges(self):
        """Test that node info includes edges."""
        info = self.parser.get_node_info('analyze')
        
        self.assertIn('edges', info)
        self.assertEqual(len(info['edges']), 2)
        
        # Check edge structure
        edge = info['edges'][0]
        self.assertIn('to_node', edge)
        self.assertIn('label', edge)
    
    def test_get_node_info_edges_targets(self):
        """Test edge targets and labels."""
        info = self.parser.get_node_info('analyze')
        
        edges = info['edges']
        targets = [edge['to_node'] for edge in edges]
        labels = [edge['label'] for edge in edges]
        
        self.assertIn('fix', targets)
        self.assertIn('done', targets)
        self.assertIn('issues_found', labels)
        self.assertIn('no_issues', labels)
    
    def test_get_nonexistent_node(self):
        """Test error when getting non-existent node."""
        with self.assertRaises(KeyError):
            self.parser.get_node_info('nonexistent')
    
    def test_node_without_edges(self):
        """Test node with no outgoing edges."""
        info = self.parser.get_node_info('done')
        
        self.assertEqual(info['id'], 'done')
        self.assertEqual(len(info['edges']), 0)


class TestWorkflowParserGraphAttributes(unittest.TestCase):
    """Test graph-level attributes."""
    
    def setUp(self):
        """Set up test fixtures."""
        self.test_dir = os.path.dirname(__file__)
        self.workflows_dir = os.path.join(self.test_dir, 'test_workflows')
    
    def test_get_system_prompt(self):
        """Test getting system prompt."""
        workflow_path = os.path.join(self.workflows_dir, 'simple_workflow.dot')
        parser = WorkflowParser(workflow_path)
        
        system_prompt = parser.get_system_prompt()
        self.assertIn('expert code analyst', system_prompt)
    
    def test_get_graph_goal(self):
        """Test getting graph goal."""
        workflow_path = os.path.join(self.workflows_dir, 'simple_workflow.dot')
        parser = WorkflowParser(workflow_path)
        
        goal = parser.get_graph_goal()
        self.assertEqual(goal, 'Analyze and fix code issues')
    
    def test_missing_system_prompt(self):
        """Test empty system prompt when not set."""
        workflow_path = os.path.join(self.workflows_dir, 'goal_expansion.dot')
        parser = WorkflowParser(workflow_path)
        
        system_prompt = parser.get_system_prompt()
        self.assertEqual(system_prompt, '')
    
    def test_missing_goal(self):
        """Test empty goal when not set."""
        workflow_path = os.path.join(self.workflows_dir, 'no_start.dot')
        parser = WorkflowParser(workflow_path)
        
        goal = parser.get_graph_goal()
        self.assertEqual(goal, '')


class TestWorkflowParserValidation(unittest.TestCase):
    """Test workflow validation."""
    
    def setUp(self):
        """Set up test fixtures."""
        self.test_dir = os.path.dirname(__file__)
        self.workflows_dir = os.path.join(self.test_dir, 'test_workflows')
    
    def test_validate_valid_workflow(self):
        """Test validation of valid workflow."""
        workflow_path = os.path.join(self.workflows_dir, 'simple_workflow.dot')
        parser = WorkflowParser(workflow_path)
        
        errors = parser.validate()
        self.assertEqual(len(errors), 0)
    
    def test_validate_no_start_node(self):
        """Test validation catches missing start node."""
        workflow_path = os.path.join(self.workflows_dir, 'no_start.dot')
        parser = WorkflowParser(workflow_path)
        
        errors = parser.validate()
        self.assertTrue(any('start' in err.lower() for err in errors))
    
    def test_validate_bad_edge(self):
        """Test validation catches invalid edge target."""
        workflow_path = os.path.join(self.workflows_dir, 'bad_edge.dot')
        parser = WorkflowParser(workflow_path)
        
        errors = parser.validate()
        self.assertTrue(any('nonexistent' in err for err in errors))
    
    def test_validate_missing_keyword(self):
        """Test validation catches missing keyword."""
        workflow_path = os.path.join(self.workflows_dir, 'missing_attributes.dot')
        parser = WorkflowParser(workflow_path)
        
        errors = parser.validate()
        keyword_errors = [e for e in errors if 'keyword' in e.lower()]
        self.assertTrue(len(keyword_errors) > 0)
    
    def test_validate_missing_prompt(self):
        """Test validation catches missing prompt."""
        workflow_path = os.path.join(self.workflows_dir, 'missing_attributes.dot')
        parser = WorkflowParser(workflow_path)
        
        errors = parser.validate()
        prompt_errors = [e for e in errors if 'prompt' in e.lower()]
        self.assertTrue(len(prompt_errors) > 0)
    
    def test_validate_multiple_errors(self):
        """Test validation returns all errors."""
        workflow_path = os.path.join(self.workflows_dir, 'missing_attributes.dot')
        parser = WorkflowParser(workflow_path)
        
        errors = parser.validate()
        # Should have errors for both missing keyword and missing prompt
        self.assertGreaterEqual(len(errors), 2)


class TestWorkflowParserVariableExpansion(unittest.TestCase):
    """Test variable expansion."""
    
    def setUp(self):
        """Set up test fixtures."""
        self.test_dir = os.path.dirname(__file__)
        self.workflows_dir = os.path.join(self.test_dir, 'test_workflows')
    
    def test_expand_goal_variable(self):
        """Test expanding $goal variable."""
        workflow_path = os.path.join(self.workflows_dir, 'goal_expansion.dot')
        parser = WorkflowParser(workflow_path)
        
        text = "The goal is: $goal"
        expanded = parser.expand_variables(text)
        
        self.assertEqual(expanded, "The goal is: Test variable expansion")
    
    def test_expand_multiple_occurrences(self):
        """Test expanding multiple $goal occurrences."""
        workflow_path = os.path.join(self.workflows_dir, 'goal_expansion.dot')
        parser = WorkflowParser(workflow_path)
        
        text = "$goal is important. Remember $goal."
        expanded = parser.expand_variables(text)
        
        self.assertNotIn('$goal', expanded)
        self.assertEqual(expanded.count('Test variable expansion'), 2)
    
    def test_expand_no_variables(self):
        """Test text without variables."""
        workflow_path = os.path.join(self.workflows_dir, 'goal_expansion.dot')
        parser = WorkflowParser(workflow_path)
        
        text = "No variables here"
        expanded = parser.expand_variables(text)
        
        self.assertEqual(expanded, text)
    
    def test_expand_empty_goal(self):
        """Test expansion with no goal set."""
        workflow_path = os.path.join(self.workflows_dir, 'no_start.dot')
        parser = WorkflowParser(workflow_path)
        
        text = "Goal: $goal"
        expanded = parser.expand_variables(text)
        
        self.assertEqual(expanded, "Goal: ")


class TestWorkflowParserIntegration(unittest.TestCase):
    """Integration tests for real-world scenarios."""
    
    def setUp(self):
        """Set up test fixtures."""
        self.test_dir = os.path.dirname(__file__)
        self.workflows_dir = os.path.join(self.test_dir, 'test_workflows')
    
    def test_complete_workflow_traversal_simulation(self):
        """Test simulating a complete workflow traversal."""
        workflow_path = os.path.join(self.workflows_dir, 'simple_workflow.dot')
        parser = WorkflowParser(workflow_path)
        
        # Get start node
        current = parser.get_start_node()
        self.assertEqual(current, 'start')
        
        # Get start node info
        info = parser.get_node_info(current)
        self.assertEqual(len(info['edges']), 1)
        
        # Transition to first real node
        current = info['edges'][0]['to_node']
        self.assertEqual(current, 'analyze')
        
        # Get analyze node info
        info = parser.get_node_info(current)
        self.assertEqual(info['keyword'], 'accurate')
        self.assertIn('Analyze', info['prompt'])
        
        # Has two possible transitions
        self.assertEqual(len(info['edges']), 2)
        
        # Simulate taking "issues_found" path
        issues_edge = [e for e in info['edges'] if e['label'] == 'issues_found'][0]
        current = issues_edge['to_node']
        self.assertEqual(current, 'fix')
        
        # Get fix node info
        info = parser.get_node_info(current)
        self.assertEqual(info['keyword'], 'fast')
        
        # Transition to done
        current = info['edges'][0]['to_node']
        self.assertEqual(current, 'done')
        
        # Done node has no edges
        info = parser.get_node_info(current)
        self.assertEqual(len(info['edges']), 0)
        self.assertEqual(info['shape'], 'Msquare')
    
    def test_workflow_with_goal_expansion_in_prompts(self):
        """Test using goal expansion in actual workflow."""
        workflow_path = os.path.join(self.workflows_dir, 'goal_expansion.dot')
        parser = WorkflowParser(workflow_path)
        
        goal = parser.get_graph_goal()
        start = parser.get_start_node()
        
        # Find first task node
        start_info = parser.get_node_info(start)
        task_node = start_info['edges'][0]['to_node']
        
        task_info = parser.get_node_info(task_node)
        prompt = task_info['prompt']
        
        # Expand variables in prompt
        expanded_prompt = parser.expand_variables(prompt)
        
        self.assertIn('Test variable expansion', expanded_prompt)
        self.assertNotIn('$goal', expanded_prompt)


if __name__ == '__main__':
    unittest.main()
