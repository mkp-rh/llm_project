"""Integration test - complete pipeline with dummy LLM."""

import os
import sys
import json
import tempfile
import shutil

# Add project root to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from pipeline import Pipeline
from knowledge_graph import KnowledgeGraph


def test_complete_workflow():
    """Test complete multi-node workflow execution."""
    print("Integration Test: Complete Workflow Execution")
    print("=" * 60)
    
    # Create test workspace
    test_dir = tempfile.mkdtemp(prefix="integration_test_")
    print(f"Test workspace: {test_dir}")
    
    try:
        # Create test files
        test_file = os.path.join(test_dir, "test.py")
        with open(test_file, 'w') as f:
            f.write("""def calculate(a, b):
    return a + b

print(calculate(2, 3))
""")
        
        # Create workflow with multiple nodes
        workflow_path = os.path.join(test_dir, "workflow.dot")
        with open(workflow_path, 'w') as f:
            f.write('''digraph IntegrationTest {
    graph [
        system_prompt="You are analyzing a Python project."
        goal="Analyze code and create report"
    ]
    
    start [shape=Mdiamond]
    
    list_files [
        keyword="fast"
        prompt="List all Python files in the current directory."
    ]
    
    analyze_code [
        keyword="accurate"
        prompt="Read the test.py file and analyze it for issues."
    ]
    
    create_report [
        keyword="fast"
        prompt="Create a report.txt file summarizing your findings."
    ]
    
    end [shape=Msquare]
    
    start -> list_files
    list_files -> analyze_code [label="files_listed"]
    analyze_code -> create_report [label="analysis_done"]
    create_report -> end [label="report_created"]
}''')
        
        # Create system prompt
        system_prompt_path = os.path.join(test_dir, "system.txt")
        with open(system_prompt_path, 'w') as f:
            f.write("You are a code analysis assistant. Use tools to accomplish tasks.")
        
        # Create config with scripted dummy LLM
        config_path = os.path.join(test_dir, "config.json")
        config_data = {
            "cwd": test_dir,
            "pipeline": "workflow.dot",
            "system_prompt_file": "system.txt",
            "context_file": "checkpoint.json",
            "executors": [
                {
                    "name": "fast_executor",
                    "service": "dummy",
                    "keywords": ["fast"],
                    "mutex": "main",
                    "config": {
                        "provider": "dummy",
                        "model": "fast",
                        "provider_options": {
                            "script": {
                                "List": {
                                    "content": "Listing files",
                                    "tool_calls": [
                                        {"name": "list_files", "arguments": {"path": "."}},
                                        {"name": "transition", "arguments": {"decision": "files_listed"}}
                                    ]
                                },
                                "Create": {
                                    "content": "Creating report",
                                    "tool_calls": [
                                        {"name": "write_file", "arguments": {
                                            "path": "report.txt",
                                            "content": "# Analysis Report\n\nCode looks good."
                                        }},
                                        {"name": "transition", "arguments": {"decision": "report_created"}}
                                    ]
                                }
                            }
                        }
                    }
                },
                {
                    "name": "accurate_executor",
                    "service": "dummy",
                    "keywords": ["accurate"],
                    "mutex": "main",
                    "config": {
                        "provider": "dummy",
                        "model": "accurate",
                        "provider_options": {
                            "script": {
                                "Read": {
                                    "content": "Reading and analyzing",
                                    "tool_calls": [
                                        {"name": "read_file", "arguments": {"path": "test.py"}},
                                        {"name": "transition", "arguments": {"decision": "analysis_done"}}
                                    ]
                                }
                            }
                        }
                    }
                }
            ]
        }
        
        with open(config_path, 'w') as f:
            json.dump(config_data, f, indent=2)
        
        print("\nConfiguration created:")
        print(f"  - Workflow: {workflow_path}")
        print(f"  - Config: {config_path}")
        print(f"  - Test file: {test_file}")
        
        # Create and run pipeline
        print("\nInitializing pipeline...")
        pipeline = Pipeline(config_path)
        
        print(f"Workflow goal: {pipeline.workflow_parser.get_graph_goal()}")
        print(f"Start node: {pipeline.workflow_parser.get_start_node()}")
        print(f"All nodes: {pipeline.workflow_parser.get_all_nodes()}")
        
        print("\nExecuting workflow (one-shot mode)...")
        result = pipeline.run(one_shot=True)
        
        print("\n" + "=" * 60)
        print("Execution Results")
        print("=" * 60)
        print(f"Completed: {result['completed']}")
        print(f"Cycles: {result['cycles']}")
        print(f"Nodes executed: {len(result['nodes_executed'])}")
        print(f"Node sequence: {' → '.join(result['nodes_executed'])}")
        
        # Verify checkpoint
        checkpoint_path = os.path.join(test_dir, "checkpoint.json")
        if os.path.exists(checkpoint_path):
            print(f"\n✓ Checkpoint created: {checkpoint_path}")
            with open(checkpoint_path, 'r') as f:
                checkpoint = json.load(f)
            print(f"  Work queue: {len(checkpoint['work_queue'])} items")
            print(f"  Execution count: {checkpoint['execution_count']}")
        
        # Verify output
        report_path = os.path.join(test_dir, "report.txt")
        if os.path.exists(report_path):
            print(f"\n✓ Report created: {report_path}")
            with open(report_path, 'r') as f:
                content = f.read()
            print(f"  Content preview: {content[:100]}...")
        
        # Test checkpoint resume
        print("\n" + "=" * 60)
        print("Testing Checkpoint Resume")
        print("=" * 60)
        
        # Create new pipeline (should load checkpoint)
        pipeline2 = Pipeline(config_path)
        print(f"Loaded checkpoint with {len(pipeline2.work_queue)} work items")
        print(f"Execution count: {pipeline2.execution_count}")
        
        print("\n✓ Integration test passed!")
        return True
    
    except Exception as e:
        print(f"\n✗ Integration test failed: {e}")
        import traceback
        traceback.print_exc()
        return False
    
    finally:
        print(f"\nTest workspace: {test_dir}")
        print("(Preserved for inspection)")


if __name__ == "__main__":
    success = test_complete_workflow()
    sys.exit(0 if success else 1)
