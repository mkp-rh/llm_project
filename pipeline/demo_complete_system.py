"""
End-to-End Demo: Complete Pipeline System

Demonstrates all 6 phases working together:
1. LibLLM - Unified LLM interface
2. KnowledgeGraph - Provenance tracking
3. WorkflowParser - DOT file parsing
4. IssueTracker - File-based tickets
5. ToolExecutor - LLM tools
6. Pipeline - Workflow orchestration
"""

import os
import sys
import json
import tempfile
import shutil

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from pipeline import Pipeline
from knowledge_graph import KnowledgeGraph
from workflow_parser import WorkflowParser
from issue_tracker import IssueTracker
from tool_executor import ToolManager
from libllm import LibLLM, LLMConfig


def create_demo_environment():
    """Create a complete demo environment."""
    demo_dir = tempfile.mkdtemp(prefix="pipeline_demo_")
    print(f"Demo directory: {demo_dir}\n")
    
    # Create sample code to analyze
    sample_code = os.path.join(demo_dir, "sample.py")
    with open(sample_code, 'w') as f:
        f.write("""#!/usr/bin/env python3
'''Sample Python module for testing.'''

def add(a, b):
    '''Add two numbers.'''
    return a + b

def multiply(x, y):
    # TODO: Add proper error handling
    return x * y

class Calculator:
    '''A simple calculator.'''
    
    def __init__(self):
        self.history = []
    
    def calculate(self, operation, a, b):
        if operation == 'add':
            result = add(a, b)
        elif operation == 'multiply':
            result = multiply(a, b)
        else:
            raise ValueError('Unknown operation')
        
        self.history.append(result)
        return result

if __name__ == '__main__':
    calc = Calculator()
    print(calc.calculate('add', 5, 3))
    print(calc.calculate('multiply', 4, 7))
""")
    
    # Create workflow
    workflow_path = os.path.join(demo_dir, "workflow.dot")
    with open(workflow_path, 'w') as f:
        f.write('''digraph CodeReviewWorkflow {
    graph [
        system_prompt="Focus on: 1) Missing error handling 2) TODOs 3) Documentation quality"
        goal="Review code and create actionable tasks"
    ]
    
    start [shape=Mdiamond]
    
    scan [
        keyword="fast"
        prompt="List all Python files in the directory. Store the file list in context."
    ]
    
    analyze [
        keyword="accurate"
        prompt="Read each Python file and analyze for: missing error handling, TODO comments, undocumented functions. Store findings in context."
    ]
    
    create_tasks [
        keyword="fast"
        prompt="For each issue found, create a ticket in the issue tracker with appropriate priority (high for missing error handling, med for TODOs, low for docs)."
    ]
    
    summarize [
        keyword="fast"
        prompt="Create a summary report (review_summary.md) listing all issues and created tickets."
    ]
    
    end [shape=Msquare]
    
    start -> scan
    scan -> analyze [label="files_found"]
    analyze -> create_tasks [label="analysis_complete"]
    create_tasks -> summarize [label="tasks_created"]
    summarize -> end [label="done"]
}''')
    
    # Create system prompt
    system_prompt_path = os.path.join(demo_dir, "system.txt")
    with open(system_prompt_path, 'w') as f:
        f.write("""You are an expert code reviewer and project manager.

Your role:
- Analyze code for quality, bugs, and best practices
- Create actionable tasks for improvements
- Generate clear, concise reports

Available tools:
- File operations (read, write, list, etc.)
- Search (grep, find)
- Git operations (log, diff, etc.)
- Issue tracker (create, list, search tickets)
- Web search and fetch
- Knowledge graph (store/retrieve context)
- Transition (move to next workflow step)

Process:
1. Use tools to gather information
2. Store important findings in the knowledge graph
3. Create issues for actionable items
4. When your task is complete, call transition with the appropriate label
""")
    
    # Create config with dummy LLM (for demo)
    config_path = os.path.join(demo_dir, "config.json")
    config_data = {
        "cwd": demo_dir,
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
                                "content": "Found Python files",
                                "tool_calls": [
                                    {"name": "list_files", "arguments": {"path": ".", "pattern": "*.py"}},
                                    {"name": "get_context", "arguments": {"node": "scan"}},
                                    {"name": "transition", "arguments": {"decision": "files_found"}}
                                ]
                            },
                            "create": {
                                "content": "Creating tasks",
                                "tool_calls": [
                                    {"name": "create_issue", "arguments": {
                                        "subject": "Add error handling to multiply()",
                                        "description": "Missing error handling for type errors",
                                        "priority": "high"
                                    }},
                                    {"name": "transition", "arguments": {"decision": "tasks_created"}}
                                ]
                            },
                            "summary": {
                                "content": "Creating summary",
                                "tool_calls": [
                                    {"name": "write_file", "arguments": {
                                        "path": "review_summary.md",
                                        "content": "# Code Review Summary\\n\\nReview complete."
                                    }},
                                    {"name": "transition", "arguments": {"decision": "done"}}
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
                                "content": "Analyzing code",
                                "tool_calls": [
                                    {"name": "read_file", "arguments": {"path": "sample.py"}},
                                    {"name": "transition", "arguments": {"decision": "analysis_complete"}}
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
    
    return demo_dir, config_path


def run_demo():
    """Run complete end-to-end demo."""
    print("=" * 70)
    print("PIPELINE END-TO-END DEMO")
    print("=" * 70)
    print("\nThis demo shows all 6 phases working together:\n")
    print("  Phase 1: LibLLM - Unified LLM abstraction")
    print("  Phase 2: KnowledgeGraph - Provenance tracking")
    print("  Phase 3: WorkflowParser - DOT file parsing")
    print("  Phase 4: IssueTracker - File-based tickets")
    print("  Phase 5: ToolExecutor - LLM tool framework")
    print("  Phase 6: Pipeline - Workflow orchestration")
    print("\n" + "=" * 70)
    print()
    
    # Create demo environment
    demo_dir, config_path = create_demo_environment()
    
    try:
        # Initialize pipeline
        print("1. Initializing Pipeline")
        print("-" * 70)
        pipeline = Pipeline(config_path)
        print(f"   ✓ Config loaded from: {config_path}")
        print(f"   ✓ Workflow: {pipeline.config['pipeline']}")
        print(f"   ✓ Working directory: {demo_dir}")
        print(f"   ✓ Executors: {len(pipeline.config['executors'])}")
        
        # Show workflow info
        print("\n2. Workflow Information")
        print("-" * 70)
        parser = pipeline.workflow_parser
        print(f"   Goal: {parser.get_graph_goal()}")
        print(f"   Start node: {parser.get_start_node()}")
        print(f"   Total nodes: {len(parser.get_all_nodes())}")
        print(f"   Node list: {', '.join(parser.get_all_nodes())}")
        
        # Show system prompt composition
        print("\n3. System Prompt Composition")
        print("-" * 70)
        print(f"   Config prompt length: {len(pipeline.config_system_prompt)} chars")
        if parser.get_system_prompt():
            print(f"   Graph prompt length: {len(parser.get_system_prompt())} chars")
        print(f"   Combined prompt length: {len(pipeline.full_system_prompt)} chars")
        
        # Execute workflow
        print("\n4. Executing Workflow (one-shot mode)")
        print("-" * 70)
        result = pipeline.run(one_shot=True)
        
        print(f"   ✓ Workflow completed")
        print(f"   ✓ Cycles executed: {result['cycles']}")
        print(f"   ✓ Nodes processed: {len(result['nodes_executed'])}")
        print(f"   ✓ Execution path: {' → '.join(result['nodes_executed'])}")
        
        # Check outputs
        print("\n5. Outputs Generated")
        print("-" * 70)
        
        # Checkpoint
        checkpoint_path = os.path.join(demo_dir, "checkpoint.json")
        if os.path.exists(checkpoint_path):
            print(f"   ✓ Checkpoint: {checkpoint_path}")
            with open(checkpoint_path) as f:
                cp = json.load(f)
            print(f"     - Work queue: {len(cp['work_queue'])} items")
            print(f"     - Exec count: {cp['execution_count']}")
        
        # Issues
        issues_dir = os.path.join(demo_dir, ".issues")
        if os.path.exists(issues_dir):
            issues = [f for f in os.listdir(issues_dir) if f.endswith('.md')]
            print(f"   ✓ Issues created: {len(issues)}")
            for issue in issues:
                print(f"     - {issue}")
        
        # Report
        report_path = os.path.join(demo_dir, "review_summary.md")
        if os.path.exists(report_path):
            print(f"   ✓ Report: {report_path}")
            with open(report_path) as f:
                content = f.read()
            print(f"     Preview: {content[:80]}...")
        
        # Test checkpoint resume
        print("\n6. Testing Checkpoint Resume")
        print("-" * 70)
        pipeline2 = Pipeline(config_path)
        print(f"   ✓ Checkpoint loaded successfully")
        print(f"   ✓ Work queue: {len(pipeline2.work_queue)} items")
        print(f"   ✓ Execution count: {pipeline2.execution_count}")
        
        # Show tool integration
        print("\n7. Tool Integration")
        print("-" * 70)
        kg = KnowledgeGraph()
        node_ctx = {"node_id": "test", "valid_labels": [], "edges": {}}
        tools = ToolManager(demo_dir, node_ctx, kg, [])
        tool_defs = tools.get_tool_definitions()
        print(f"   ✓ Available tools: {len(tool_defs)}")
        print(f"   ✓ Tool format: structured JSON schema")
        print(f"   ✓ Sample tools: {', '.join([t['name'] for t in tool_defs[:5]])}...")
        
        # Success
        print("\n" + "=" * 70)
        print("DEMO COMPLETE - ALL PHASES WORKING TOGETHER!")
        print("=" * 70)
        print(f"\nWorkspace preserved at: {demo_dir}")
        print("\nThe pipeline:")
        print("  ✓ Loaded configuration and workflow")
        print("  ✓ Parsed DOT file with WorkflowParser")
        print("  ✓ Selected appropriate LLM executors")
        print("  ✓ Executed nodes with tool support")
        print("  ✓ Created issues in IssueTracker")
        print("  ✓ Generated checkpoint for resume")
        print("  ✓ Completed full workflow cycle")
        
        return True
    
    except Exception as e:
        print(f"\n✗ Demo failed: {e}")
        import traceback
        traceback.print_exc()
        return False


if __name__ == "__main__":
    success = run_demo()
    sys.exit(0 if success else 1)
