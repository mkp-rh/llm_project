"""CLI entry point for pipeline execution."""

import sys
import argparse
import os

# Add project root to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from pipeline import Pipeline


def main():
    """Main entry point."""
    parser = argparse.ArgumentParser(
        description="Run workflow pipeline daemon"
    )
    parser.add_argument(
        "config",
        help="Path to config JSON file"
    )
    parser.add_argument(
        "--one-shot",
        action="store_true",
        help="Exit after one workflow cycle (for testing/development)"
    )
    
    args = parser.parse_args()
    
    # Create and run pipeline
    try:
        pipeline = Pipeline(args.config)
        result = pipeline.run(one_shot=args.one_shot)
        
        # If one_shot, print result
        if result:
            print(f"Pipeline completed: {result['cycles']} cycles, "
                  f"{len(result['nodes_executed'])} nodes executed")
    
    except KeyboardInterrupt:
        print("\nPipeline stopped by user")
        sys.exit(0)
    except Exception as e:
        print(f"Pipeline error: {e}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
