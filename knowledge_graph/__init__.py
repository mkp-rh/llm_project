"""
Knowledge Graph - Provenance-tracking context store for workflow pipelines.

An immutable, thread-safe data structure for tracking information contributed
by each node in a workflow pipeline.
"""

from .knowledge_graph import KnowledgeGraph

__all__ = ['KnowledgeGraph']
