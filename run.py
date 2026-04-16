#!/usr/bin/env python3
"""
Attractor Pipeline Runner

Main entry point for running Attractor workflow orchestration pipelines.
Executes DOT workflow files with LLM agents, tools, and checkpointing.
"""

import sys
import os
import argparse
import json
from pathlib import Path

# Add project root to path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from pipeline import Pipeline, PipelineError


__version__ = "0.1.0"


def validate_files(workflow_path: str, config_path: str) -> tuple[Path, Path]:
    """Validate that required files exist and are readable.

    Args:
        workflow_path: Path to workflow DOT file
        config_path: Path to configuration JSON file

    Returns:
        Tuple of (workflow_path, config_path) as Path objects

    Raises:
        FileNotFoundError: If files don't exist or aren't readable
    """
    workflow = Path(workflow_path)
    config = Path(config_path)

    if not workflow.exists():
        raise FileNotFoundError(f"Workflow file not found: {workflow}")

    if not workflow.is_file():
        raise FileNotFoundError(f"Workflow path is not a file: {workflow}")

    if not workflow.suffix == ".dot":
        print(
            f"Warning: Workflow file doesn't have .dot extension: {workflow}",
            file=sys.stderr,
        )

    if not config.exists():
        raise FileNotFoundError(f"Configuration file not found: {config}")

    if not config.is_file():
        raise FileNotFoundError(f"Configuration path is not a file: {config}")

    if not config.suffix == ".json":
        print(
            f"Warning: Config file doesn't have .json extension: {config}",
            file=sys.stderr,
        )

    return workflow, config


def validate_config(config_path: Path, verbose: bool = False) -> dict:
    """Load and validate configuration file.

    Args:
        config_path: Path to configuration JSON file
        verbose: Print detailed validation info

    Returns:
        Configuration dictionary

    Raises:
        ValueError: If configuration is invalid
    """
    try:
        with open(config_path, "r") as f:
            config = json.load(f)
    except json.JSONDecodeError as e:
        raise ValueError(f"Invalid JSON in configuration file: {e}")

    # Required fields
    required_fields = [
        "cwd",
        "pipeline",
        "system_prompt_file",
        "context_file",
        "executors",
    ]
    missing = [field for field in required_fields if field not in config]

    if missing:
        raise ValueError(f"Missing required configuration fields: {', '.join(missing)}")

    # Validate executors
    if not config["executors"]:
        raise ValueError("Configuration must have at least one executor")

    if not isinstance(config["executors"], list):
        raise ValueError("'executors' must be a list")

    # Check referenced files exist (relative to config file)
    config_dir = config_path.parent

    pipeline_path = config_dir / config["pipeline"]
    if not pipeline_path.exists():
        raise ValueError(f"Pipeline file not found: {pipeline_path}")

    system_prompt_path = config_dir / config["system_prompt_file"]
    if not system_prompt_path.exists():
        raise ValueError(f"System prompt file not found: {system_prompt_path}")

    if verbose:
        print(f"Configuration validated:")
        print(f"  Working directory: {config['cwd']}")
        print(f"  Workflow file: {config['pipeline']}")
        print(f"  System prompt: {config['system_prompt_file']}")
        print(f"  Checkpoint file: {config['context_file']}")
        print(f"  Executors: {len(config['executors'])}")
        for i, executor in enumerate(config["executors"], 1):
            print(
                f"    {i}. {executor.get('name', 'unnamed')} "
                f"({executor.get('service', 'unknown')})"
            )

    return config


def print_version():
    """Print version information."""
    print(f"Attractor Pipeline Runner v{__version__}")
    print("A DOT-based workflow orchestration system for AI agents")


def list_available_tools():
    """List all available tools in the system."""
    try:
        from tool_executor import ToolManager
        from knowledge_graph import KnowledgeGraph

        # Create minimal context for ToolManager
        kg = KnowledgeGraph()
        work_queue = []
        node_context = {}

        manager = ToolManager(
            cwd=".",
            node_context=node_context,
            knowledge_graph=kg,
            work_queue=work_queue,
        )

        print("\nAvailable Tools:")
        print("=" * 60)

        tools_by_category = {
            "File Operations": [
                "read_file",
                "write_file",
                "replace_in_file",
                "regex_replace_in_file",
                "list_files",
                "copy_file",
                "move_file",
                "delete_file",
                "make_directory",
            ],
            "Search Operations": ["grep_files", "find_files"],
            "Git Operations": [
                "git_add",
                "git_commit",
                "git_log",
                "git_show",
                "git_diff",
            ],
            "Issue Tracking": [
                "create_issue",
                "list_issues",
                "get_issue",
                "update_issue_status",
                "comment_issue",
                "search_issues",
            ],
            "Web Operations": ["web_search", "web_get"],
            "Knowledge Graph": ["get_context"],
            "Workflow Control": ["transition"],
        }

        total_shown = 0
        for category, tool_names in tools_by_category.items():
            print(f"\n{category}:")
            for tool_name in tool_names:
                if tool_name in manager.tools:
                    tool = manager.tools[tool_name]
                    # Get description from docstring
                    desc = tool.__doc__ or "No description"
                    # Get first line only and truncate
                    desc = desc.strip().split("\n")[0]
                    if len(desc) > 55:
                        desc = desc[:52] + "..."
                    print(f"  • {tool_name:25} - {desc}")
                    total_shown += 1

        print("\n" + "=" * 60)
        print(f"Total: {total_shown} tools available")
        print()

    except Exception as e:
        print(f"Error listing tools: {e}", file=sys.stderr)
        import traceback

        traceback.print_exc()
        sys.exit(1)


def dry_run(config_path: Path, verbose: bool = False):
    """Validate configuration without running the pipeline.

    Args:
        config_path: Path to configuration file
        verbose: Print detailed information
    """
    try:
        print("Performing dry run validation...")
        print()

        # Validate config
        config = validate_config(config_path, verbose=True)

        # Try to load the pipeline
        from workflow_parser import WorkflowParser

        config_dir = config_path.parent
        pipeline_path = config_dir / config["pipeline"]

        print()
        print("Loading workflow...")
        parser = WorkflowParser(str(pipeline_path))

        print(f"  Workflow goal: {parser.get_graph_goal()}")
        print(f"  System prompt: {len(parser.get_system_prompt())} characters")

        # Get workflow structure
        start_nodes = [
            n
            for n in parser.get_all_nodes()
            if parser.get_node_info(n).get("shape") == "Mdiamond"
        ]
        end_nodes = [
            n
            for n in parser.get_all_nodes()
            if parser.get_node_info(n).get("shape") == "Msquare"
        ]

        print(f"  Nodes: {len(parser.get_all_nodes())}")
        print(f"  Start nodes: {len(start_nodes)}")
        print(f"  End nodes: {len(end_nodes)}")

        if len(start_nodes) != 1:
            print(
                f"  WARNING: Should have exactly 1 start node, found {len(start_nodes)}"
            )

        if len(end_nodes) != 1:
            print(f"  WARNING: Should have exactly 1 end node, found {len(end_nodes)}")

        print()
        print("✓ Dry run validation passed")
        print()
        print("Ready to run with:")
        print(f"  python project.py {config_path}")

    except Exception as e:
        print(f"✗ Validation failed: {e}", file=sys.stderr)
        sys.exit(1)


def run_pipeline(config_path: Path, one_shot: bool = False, verbose: bool = False):
    """Run the workflow pipeline.

    Args:
        config_path: Path to configuration file
        one_shot: Exit after one workflow cycle
        verbose: Print detailed execution information
    """
    try:
        if verbose:
            print(f"Loading configuration from: {config_path}")

        # Create pipeline
        pipeline = Pipeline(str(config_path))

        print(f"Workflow: {pipeline.workflow_parser.get_graph_goal()}")
        print(f"Working directory: {pipeline.config['cwd']}")
        print()

        if one_shot:
            print("Running in one-shot mode (will exit after one cycle)")
        else:
            print("Running in continuous mode (press Ctrl+C to stop)")

        print("-" * 60)
        print()

        # Run pipeline
        result = pipeline.run(one_shot=one_shot)

        # Print results for one-shot mode
        if result:
            print()
            print("-" * 60)
            print("Pipeline Execution Summary")
            print("-" * 60)
            print(f"Cycles completed: {result['cycles']}")
            print(f"Nodes executed: {len(result['nodes_executed'])}")
            print(f"Execution path: {' → '.join(result['nodes_executed'])}")
            print()

            # Check for checkpoint
            checkpoint_path = (
                Path(pipeline.config["cwd"]) / pipeline.config["context_file"]
            )
            if checkpoint_path.exists():
                print(f"Checkpoint saved: {checkpoint_path}")
                if verbose:
                    with open(checkpoint_path, "r") as f:
                        checkpoint = json.load(f)
                    print(f"  Work queue size: {len(checkpoint.get('work_queue', []))}")
                    print(f"  Execution count: {checkpoint.get('execution_count', 0)}")

    except KeyboardInterrupt:
        print()
        print("Pipeline stopped by user (Ctrl+C)")
        import traceback

        traceback.print_exc()
        sys.exit(0)

    except PipelineError as e:
        print(f"Pipeline error: {e}", file=sys.stderr)
        if verbose:
            import traceback

            traceback.print_exc()
        sys.exit(1)

    except Exception as e:
        print(f"Unexpected error: {e}", file=sys.stderr)
        if verbose:
            import traceback

            traceback.print_exc()
        sys.exit(1)


def main():
    """Main entry point."""
    parser = argparse.ArgumentParser(
        prog="project.py",
        description="""
Attractor Pipeline Runner - Execute DOT-based workflow orchestration pipelines.

The pipeline runner executes workflows defined in DOT graph files using LLM 
agents, tools, and checkpointing. Workflows can run continuously, restarting
when the work queue empties, or in one-shot mode for testing.

Example usage:
  python project.py config.json                    # Run continuously
  python project.py config.json --one-shot         # Run once and exit
  python project.py config.json --dry-run          # Validate without running
  python project.py --list-tools                   # Show available tools
        """,
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Configuration file format:
  {
    "cwd": "/path/to/working/directory",
    "pipeline": "workflow.dot",
    "system_prompt_file": "system_prompt.txt",
    "context_file": "checkpoint.json",
    "executors": [...]
  }

For more information, see: https://github.com/strongdm/attractor
        """,
    )

    parser.add_argument("config", nargs="?", help="Path to configuration JSON file")

    parser.add_argument(
        "-w", "--workflow", help="Path to workflow DOT file (overrides config)"
    )

    parser.add_argument(
        "-1",
        "--one-shot",
        action="store_true",
        help="Exit after one workflow cycle (for testing/development)",
    )

    parser.add_argument(
        "-n",
        "--dry-run",
        action="store_true",
        help="Validate configuration without running the pipeline",
    )

    parser.add_argument(
        "-v",
        "--verbose",
        action="store_true",
        help="Print detailed execution information",
    )

    parser.add_argument(
        "--list-tools", action="store_true", help="List all available tools and exit"
    )

    parser.add_argument(
        "--version", action="store_true", help="Print version information and exit"
    )

    args = parser.parse_args()

    # Handle special commands
    if args.version:
        print_version()
        sys.exit(0)

    if args.list_tools:
        list_available_tools()
        sys.exit(0)

    # Require config file for normal operation
    if not args.config:
        parser.print_help()
        print()
        print("Error: configuration file is required", file=sys.stderr)
        print("Use --help for more information", file=sys.stderr)
        sys.exit(1)

    try:
        # Convert to Path and validate
        config_path = Path(args.config).resolve()

        if not config_path.exists():
            print(
                f"Error: Configuration file not found: {config_path}", file=sys.stderr
            )
            sys.exit(1)

        # Handle dry run
        if args.dry_run:
            dry_run(config_path, verbose=args.verbose)
            sys.exit(0)

        # Validate workflow file if specified
        if args.workflow:
            workflow_path = Path(args.workflow).resolve()
            if not workflow_path.exists():
                print(
                    f"Error: Workflow file not found: {workflow_path}", file=sys.stderr
                )
                sys.exit(1)

            # TODO: Support workflow override in config
            print("Warning: --workflow override not yet implemented", file=sys.stderr)

        # Run pipeline
        run_pipeline(config_path, one_shot=args.one_shot, verbose=args.verbose)

    except FileNotFoundError as e:
        print(f"Error: {e}", file=sys.stderr)
        sys.exit(1)

    except ValueError as e:
        print(f"Configuration error: {e}", file=sys.stderr)
        sys.exit(1)

    except Exception as e:
        print(f"Unexpected error: {e}", file=sys.stderr)
        if args.verbose:
            import traceback

            traceback.print_exc()
        sys.exit(1)


if __name__ == "__main__":
    main()
