"""Quick reference for Pipeline usage."""

import os
import sys
import json

# Add project root to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from pipeline import Pipeline


# ============================================================================
# Basic Usage
# ============================================================================

# Initialize pipeline from config
pipeline = Pipeline("config.json")

# Run continuously (daemon mode)
# pipeline.run()  # Never returns

# Run one cycle (testing mode)
result = pipeline.run(one_shot=True)
print(f"Completed {result['cycles']} cycles")
print(f"Executed nodes: {result['nodes_executed']}")


# ============================================================================
# Config File Structure
# ============================================================================

config = {
    "cwd": "/workspace",                    # Working directory
    "pipeline": "workflow.dot",              # Workflow file
    "system_prompt_file": "system.txt",     # System prompt
    "context_file": "checkpoint.json",       # Checkpoint file
    "executors": [
        {
            "name": "fast_llm",
            "service": "anthropic",          # For future use
            "keywords": ["fast", "quick"],   # Keywords this executor handles
            "mutex": "main",                 # For future parallelism
            "config": {
                "provider": "anthropic",     # LLM provider
                "model": "claude-3-5-haiku", # Model name
                "api_key": "sk-...",         # API key
                "timeout": 300               # Timeout in seconds
            }
        }
    ]
}


# ============================================================================
# Workflow DOT File
# ============================================================================

workflow_dot = """
digraph MyWorkflow {
    graph [
        system_prompt="Workflow-specific instructions"
        goal="Workflow objective"
    ]
    
    start [shape=Mdiamond]
    
    task1 [
        keyword="accurate"
        prompt="Do something carefully"
    ]
    
    task2 [
        keyword="fast"
        prompt="Quick task"
    ]
    
    end [shape=Msquare]
    
    start -> task1
    task1 -> task2 [label="next"]
    task2 -> end [label="done"]
}
"""


# ============================================================================
# System Prompt File
# ============================================================================

system_prompt = """
You are a helpful coding assistant.

Guidelines:
1. Use the provided tools to accomplish tasks
2. When finished, call the transition tool with the appropriate decision
3. Handle errors gracefully and try alternative approaches
"""


# ============================================================================
# CLI Usage
# ============================================================================

# Run daemon (never exits)
# $ python3 -m project.pipeline config.json

# Run one cycle (for testing)
# $ python3 -m project.pipeline config.json --one-shot


# ============================================================================
# Checkpointing
# ============================================================================

# Checkpoint saved after each node
checkpoint = {
    "work_queue": [
        ["node_id", [["node_title", {"key": "value"}], ...]],
    ],
    "execution_count": 5
}

# On restart, pipeline resumes from checkpoint
# Delete checkpoint.json to start fresh


# ============================================================================
# LLM Executor Selection
# ============================================================================

# Node specifies keyword
# analyze [keyword="accurate" prompt="..."]

# Executor specifies keywords list
# {"keywords": ["accurate", "thorough"], ...}

# First executor where node_keyword IN executor_keywords is selected


# ============================================================================
# Execution Flow
# ============================================================================

# 1. Load config and workflow
# 2. Check for checkpoint (resume if exists)
# 3. Main loop:
#    - If queue empty: restart workflow (add start node)
#    - Pop [node_id, kg] from queue
#    - Execute node:
#      * Select LLM based on keyword
#      * Create ToolManager with node context
#      * Inner loop: Call LLM → Execute tools → Repeat
#      * On WorkflowTransition: Break inner loop
#    - Save checkpoint
#    - Continue to next queue item


# ============================================================================
# Integration with Tools
# ============================================================================

# Tools available in node execution:
# - File operations: read_file, write_file, list_files, etc.
# - Search: grep_files, find_files
# - Git: git_add, git_commit, git_log, etc.
# - Issue tracker: create_issue, list_issues, etc.
# - Web: web_search, web_get
# - Knowledge: get_context (read from KnowledgeGraph)
# - Transition: transition (move to next node)

# LLM receives tool definitions in structured format:
# [{
#     "type": "function",
#     "name": "read_file",
#     "description": "Read file contents...",
#     "parameters": {"type": "object", "properties": {}, "required": []}
# }, ...]


# ============================================================================
# Error Handling
# ============================================================================

# Timeouts: Automatically retry
# Tool errors: Return to LLM in chat history, LLM self-corrects
# Invalid transitions: WorkflowTransition validates edge labels
# Missing keywords: PipelineError raised
# No matching executor: PipelineError raised


# ============================================================================
# Testing
# ============================================================================

# Run unit tests
# $ cd /app/project
# $ python3 -m unittest pipeline.tests.test_pipeline

# Test with dummy LLM (configure with provider_options.script)
dummy_config = {
    "provider": "dummy",
    "model": "dummy",
    "provider_options": {
        "script": {
            "keyword_in_prompt": {
                "content": "Response text",
                "tool_calls": [
                    {"name": "transition", "arguments": {"decision": "next"}}
                ]
            }
        }
    }
}
