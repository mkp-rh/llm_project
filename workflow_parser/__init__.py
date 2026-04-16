"""
Workflow Parser - DOT file parser for workflow pipelines.

Parses Graphviz DOT files with minimal Attractor spec + project-specific attributes.
"""

from .parser import WorkflowParser, WorkflowParseError

__all__ = ['WorkflowParser', 'WorkflowParseError']
