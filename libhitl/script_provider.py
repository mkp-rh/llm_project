"""Script HITL provider for keyword-based testing."""

import time
from typing import List, Dict, Any, Optional

from .base import LibHITL, Answer


class ScriptHITLProvider(LibHITL):
    """Scripted HITL provider matching keywords."""
    
    def __init__(self, config: Dict[str, Any]):
        """Initialize script provider.
        
        Args:
            config: Configuration dict with:
                - script: Dict mapping keywords to answers
                  e.g., {"review": "Approve", "deploy": "yes", "_default": "ok"}
        """
        self.script = config.get('script', {})
        self.pending: Dict[str, str] = {}  # request_id -> question
    
    def ask_workflow(self, request_id: str, question: str,
                     valid_responses: List[str], **kwargs):
        """Store workflow question."""
        self.pending[request_id] = question
    
    def ask_llm(self, request_id: str, question: str, **kwargs):
        """Store LLM question."""
        self.pending[request_id] = question
    
    def check_answer(self, request_id: str) -> Optional[Answer]:
        """Check if answer available based on keyword matching."""
        if request_id not in self.pending:
            return None
        
        question = self.pending[request_id]
        
        # Find matching keyword
        for keyword, answer in self.script.items():
            if keyword == '_default':
                continue
            if keyword.lower() in question.lower():
                del self.pending[request_id]
                return Answer(
                    request_id=request_id,
                    value=answer,
                    timestamp=time.time(),
                    provider='script'
                )
        
        # No match - use default
        default = self.script.get('_default', 'ok')
        del self.pending[request_id]
        return Answer(
            request_id=request_id,
            value=default,
            timestamp=time.time(),
            provider='script'
        )
    
    def get_answer(self, request_id: str) -> Answer:
        """Get answer (blocking)."""
        return self.check_answer(request_id)
    
    def reject_answer(self, request_id: str, reason: str):
        """Reject answer - for testing, just clear."""
        if request_id in self.pending:
            del self.pending[request_id]
    
    def list_pending(self) -> List[str]:
        """List pending requests."""
        return list(self.pending.keys())
    
    def re_ask(self, request_id: str):
        """Re-ask question (no-op for script provider)."""
        pass
