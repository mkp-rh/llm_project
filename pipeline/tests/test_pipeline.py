"""Tests for pipeline executor."""

import unittest
import os
import sys
import json
import tempfile
import shutil

# Add project root to path
project_root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, project_root)

from pipeline import Pipeline, PipelineError
from knowledge_graph import KnowledgeGraph


class TestPipelineConfig(unittest.TestCase):
    """Test pipeline configuration loading and validation."""
    
    def setUp(self):
        """Create temporary test directory."""
        self.test_dir = tempfile.mkdtemp()
        
        # Create minimal workflow DOT file
        self.workflow_dot = os.path.join(self.test_dir, "workflow.dot")
        with open(self.workflow_dot, 'w') as f:
            f.write('''digraph G {
                start [shape=Mdiamond]
                process [keyword="test" prompt="Do something"]
                end [shape=Msquare]
                
                start -> process
                process -> end [label="done"]
            }''')
        
        # Create system prompt file
        self.system_prompt = os.path.join(self.test_dir, "system.txt")
        with open(self.system_prompt, 'w') as f:
            f.write("You are a test assistant.")
    
    def tearDown(self):
        """Clean up test directory."""
        shutil.rmtree(self.test_dir)
    
    def test_load_valid_config(self):
        """Test loading a valid config file."""
        config_path = os.path.join(self.test_dir, "config.json")
        config_data = {
            "cwd": self.test_dir,
            "pipeline": "workflow.dot",
            "system_prompt_file": "system.txt",
            "context_file": "checkpoint.json",
            "executors": [
                {
                    "name": "test_executor",
                    "service": "dummy",
                    "keywords": ["test"],
                    "config": {"model": "dummy"}
                }
            ]
        }
        
        with open(config_path, 'w') as f:
            json.dump(config_data, f)
        
        pipeline = Pipeline(config_path)
        
        self.assertEqual(pipeline.config["cwd"], self.test_dir)
        self.assertEqual(len(pipeline.config["executors"]), 1)
    
    def test_missing_config_file(self):
        """Test error when config file doesn't exist."""
        with self.assertRaises(PipelineError):
            Pipeline("/nonexistent/config.json")
    
    def test_missing_required_fields(self):
        """Test error when config is missing required fields."""
        config_path = os.path.join(self.test_dir, "config.json")
        config_data = {
            "cwd": self.test_dir
            # Missing other required fields
        }
        
        with open(config_path, 'w') as f:
            json.dump(config_data, f)
        
        with self.assertRaises(PipelineError):
            Pipeline(config_path)
    
    def test_system_prompt_concatenation(self):
        """Test that config and graph system prompts are concatenated."""
        # Create workflow with graph-level system prompt
        workflow_dot = os.path.join(self.test_dir, "workflow2.dot")
        with open(workflow_dot, 'w') as f:
            f.write('''digraph G {
                graph [system_prompt="Graph-level instructions."]
                start [shape=Mdiamond]
                process [keyword="test" prompt="Do something"]
                end [shape=Msquare]
                
                start -> process
                process -> end [label="done"]
            }''')
        
        config_path = os.path.join(self.test_dir, "config.json")
        config_data = {
            "cwd": self.test_dir,
            "pipeline": "workflow2.dot",
            "system_prompt_file": "system.txt",
            "context_file": "checkpoint.json",
            "executors": [
                {
                    "name": "test_executor",
                    "service": "dummy",
                    "keywords": ["test"],
                    "config": {"model": "dummy"}
                }
            ]
        }
        
        with open(config_path, 'w') as f:
            json.dump(config_data, f)
        
        pipeline = Pipeline(config_path)
        
        # Check that system prompts are concatenated
        self.assertIn("You are a test assistant.", pipeline.full_system_prompt)
        self.assertIn("Graph-level instructions.", pipeline.full_system_prompt)


class TestExecutorSelection(unittest.TestCase):
    """Test LLM executor selection logic."""
    
    def setUp(self):
        """Create test config."""
        self.test_dir = tempfile.mkdtemp()
        
        # Create minimal files
        workflow_dot = os.path.join(self.test_dir, "workflow.dot")
        with open(workflow_dot, 'w') as f:
            f.write('''digraph G {
                start [shape=Mdiamond]
                fast_task [keyword="fast" prompt="Quick task"]
                accurate_task [keyword="accurate" prompt="Complex task"]
                end [shape=Msquare]
                
                start -> fast_task
                fast_task -> accurate_task [label="next"]
                accurate_task -> end [label="done"]
            }''')
        
        system_prompt = os.path.join(self.test_dir, "system.txt")
        with open(system_prompt, 'w') as f:
            f.write("Test system prompt")
        
        config_path = os.path.join(self.test_dir, "config.json")
        self.config_data = {
            "cwd": self.test_dir,
            "pipeline": "workflow.dot",
            "system_prompt_file": "system.txt",
            "context_file": "checkpoint.json",
            "executors": [
                {
                    "name": "fast_llm",
                    "service": "dummy",
                    "keywords": ["fast", "quick"],
                    "config": {"model": "fast-model"}
                },
                {
                    "name": "accurate_llm",
                    "service": "dummy",
                    "keywords": ["accurate", "thorough"],
                    "config": {"model": "accurate-model"}
                }
            ]
        }
        
        with open(config_path, 'w') as f:
            json.dump(self.config_data, f)
        
        self.pipeline = Pipeline(config_path)
    
    def tearDown(self):
        """Clean up test directory."""
        shutil.rmtree(self.test_dir)
    
    def test_select_fast_executor(self):
        """Test selecting executor for 'fast' keyword."""
        executor = self.pipeline._select_executor("fast")
        self.assertEqual(executor["name"], "fast_llm")
    
    def test_select_accurate_executor(self):
        """Test selecting executor for 'accurate' keyword."""
        executor = self.pipeline._select_executor("accurate")
        self.assertEqual(executor["name"], "accurate_llm")
    
    def test_first_match_wins(self):
        """Test that first matching executor is selected."""
        # 'quick' is in fast_llm's keywords
        executor = self.pipeline._select_executor("quick")
        self.assertEqual(executor["name"], "fast_llm")
    
    def test_unknown_keyword_error(self):
        """Test error when no executor matches keyword."""
        with self.assertRaises(PipelineError):
            self.pipeline._select_executor("unknown_keyword")


class TestCheckpointing(unittest.TestCase):
    """Test checkpoint save/load functionality."""
    
    def setUp(self):
        """Create test environment."""
        self.test_dir = tempfile.mkdtemp()
        
        # Create minimal workflow
        workflow_dot = os.path.join(self.test_dir, "workflow.dot")
        with open(workflow_dot, 'w') as f:
            f.write('''digraph G {
                start [shape=Mdiamond]
                process [keyword="test" prompt="Test"]
                end [shape=Msquare]
                
                start -> process
                process -> end [label="done"]
            }''')
        
        system_prompt = os.path.join(self.test_dir, "system.txt")
        with open(system_prompt, 'w') as f:
            f.write("Test")
        
        self.config_path = os.path.join(self.test_dir, "config.json")
        config_data = {
            "cwd": self.test_dir,
            "pipeline": "workflow.dot",
            "system_prompt_file": "system.txt",
            "context_file": "checkpoint.json",
            "executors": [
                {
                    "name": "test",
                    "service": "dummy",
                    "keywords": ["test"],
                    "config": {"model": "dummy"}
                }
            ]
        }
        
        with open(self.config_path, 'w') as f:
            json.dump(config_data, f)
    
    def tearDown(self):
        """Clean up test directory."""
        shutil.rmtree(self.test_dir)
    
    def test_save_and_load_checkpoint(self):
        """Test saving and loading checkpoint."""
        pipeline = Pipeline(self.config_path)
        
        # Add items to work queue (append returns new instance)
        kg1 = KnowledgeGraph()
        kg1 = kg1.append("test_node", {"data": "value1"})
        pipeline.work_queue.append(["node1", kg1])
        
        kg2 = KnowledgeGraph()
        kg2 = kg2.append("another_node", {"data": "value2"})
        pipeline.work_queue.append(["node2", kg2])
        
        pipeline.execution_count = 5
        
        # Save checkpoint
        pipeline._save_checkpoint()
        
        # Create new pipeline instance (should load checkpoint)
        pipeline2 = Pipeline(self.config_path)
        
        # Verify state was restored
        self.assertEqual(len(pipeline2.work_queue), 2)
        self.assertEqual(pipeline2.work_queue[0][0], "node1")
        self.assertEqual(pipeline2.work_queue[1][0], "node2")
        self.assertEqual(pipeline2.execution_count, 5)
        
        # Verify KG was restored
        kg_restored = pipeline2.work_queue[0][1]
        self.assertEqual(len(kg_restored.to_list()), 1)
        self.assertEqual(kg_restored.to_list()[0][0], "test_node")
    
    def test_fresh_start_without_checkpoint(self):
        """Test starting fresh when no checkpoint exists."""
        pipeline = Pipeline(self.config_path)
        
        # Should start with empty queue
        self.assertEqual(len(pipeline.work_queue), 0)
        self.assertEqual(pipeline.execution_count, 0)


class TestPipelineExecution(unittest.TestCase):
    """Test pipeline execution with dummy LLM."""
    
    def setUp(self):
        """Create test environment."""
        self.test_dir = tempfile.mkdtemp()
        
        # Create simple workflow
        workflow_dot = os.path.join(self.test_dir, "workflow.dot")
        with open(workflow_dot, 'w') as f:
            f.write('''digraph G {
                start [shape=Mdiamond]
                process [keyword="test" prompt="Process data"]
                end [shape=Msquare]
                
                start -> process
                process -> end [label="done"]
            }''')
        
        system_prompt = os.path.join(self.test_dir, "system.txt")
        with open(system_prompt, 'w') as f:
            f.write("You are a helpful assistant.")
        
        self.config_path = os.path.join(self.test_dir, "config.json")
        config_data = {
            "cwd": self.test_dir,
            "pipeline": "workflow.dot",
            "system_prompt_file": "system.txt",
            "context_file": "checkpoint.json",
            "executors": [
                {
                    "name": "dummy_executor",
                    "service": "dummy",
                    "keywords": ["test"],
                    "mutex": "main",
                    "config": {
                        "provider": "dummy",
                        "model": "dummy",
                        "provider_options": {
                            "script": {
                                "Process": {
                                    "content": "I'll transition now",
                                    "tool_calls": [
                                        {
                                            "name": "transition",
                                            "arguments": {
                                                "decision": "done"
                                            }
                                        }
                                    ]
                                }
                            }
                        }
                    }
                }
            ]
        }
        
        with open(self.config_path, 'w') as f:
            json.dump(config_data, f)
    
    def tearDown(self):
        """Clean up test directory."""
        shutil.rmtree(self.test_dir)
    
    def test_one_shot_execution(self):
        """Test executing one workflow cycle."""
        pipeline = Pipeline(self.config_path)
        
        # Run in one-shot mode
        result = pipeline.run(one_shot=True)
        
        # Verify execution completed
        self.assertTrue(result["completed"])
        self.assertGreaterEqual(result["cycles"], 1)
        self.assertGreater(len(result["nodes_executed"]), 0)
    
    def test_work_queue_restart(self):
        """Test that workflow restarts when queue empties."""
        pipeline = Pipeline(self.config_path)
        
        # Verify queue starts empty
        self.assertEqual(len(pipeline.work_queue), 0)
        
        # Run one shot to trigger restart
        result = pipeline.run(one_shot=True)
        
        # Should have completed (cycles increments when restarting)
        # After first workflow completes, queue empties, restarts (cycles=2), then exits
        self.assertTrue(result["completed"])
        self.assertGreaterEqual(result["cycles"], 1)
    
    def test_checkpoint_created(self):
        """Test that checkpoint file is created."""
        pipeline = Pipeline(self.config_path)
        
        # Run one cycle
        pipeline.run(one_shot=True)
        
        # Verify checkpoint exists
        checkpoint_path = os.path.join(self.test_dir, "checkpoint.json")
        self.assertTrue(os.path.exists(checkpoint_path))
        
        # Verify checkpoint content
        with open(checkpoint_path, 'r') as f:
            checkpoint = json.load(f)
        
        self.assertIn("work_queue", checkpoint)
        self.assertIn("execution_count", checkpoint)


class TestNodeContext(unittest.TestCase):
    """Test node context building."""
    
    def setUp(self):
        """Create minimal pipeline."""
        self.test_dir = tempfile.mkdtemp()
        
        workflow_dot = os.path.join(self.test_dir, "workflow.dot")
        with open(workflow_dot, 'w') as f:
            f.write('''digraph G {
                start [shape=Mdiamond]
                analyze [keyword="test" prompt="Analyze code"]
                end [shape=Msquare]
                
                start -> analyze
                analyze -> end [label="complete"]
            }''')
        
        system_prompt = os.path.join(self.test_dir, "system.txt")
        with open(system_prompt, 'w') as f:
            f.write("Test")
        
        config_path = os.path.join(self.test_dir, "config.json")
        config_data = {
            "cwd": self.test_dir,
            "pipeline": "workflow.dot",
            "system_prompt_file": "system.txt",
            "context_file": "checkpoint.json",
            "executors": [
                {
                    "name": "test",
                    "service": "dummy",
                    "keywords": ["test"],
                    "config": {"model": "dummy"}
                }
            ]
        }
        
        with open(config_path, 'w') as f:
            json.dump(config_data, f)
        
        self.pipeline = Pipeline(config_path)
    
    def tearDown(self):
        """Clean up."""
        shutil.rmtree(self.test_dir)
    
    def test_build_node_context(self):
        """Test node context includes edges and valid labels."""
        node_info = self.pipeline.workflow_parser.get_node_info("analyze")
        node_context = self.pipeline._build_node_context("analyze", node_info)
        
        self.assertEqual(node_context["node_id"], "analyze")
        self.assertIn("edges", node_context)
        self.assertIn("valid_labels", node_context)
        self.assertIn("complete", node_context["valid_labels"])


if __name__ == '__main__':
    unittest.main()
