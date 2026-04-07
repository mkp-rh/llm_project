"""
Pipeline - Main workflow pipeline executor.

Continuous daemon for executing LLM-driven workflows with checkpointing.
"""

from .pipeline import Pipeline, PipelineError

__all__ = ['Pipeline', 'PipelineError']
