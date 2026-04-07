"""Queue HITL provider for deterministic testing."""

import time
from collections import deque
from typing import List, Dict, Any, Optional

from .base import LibHITL, Answer


class QueueHITLProvider(LibHITL):
    """Pre-filled answer queue for testing."""
    
    def __init__(self, config: Dict[str, Any]):
        """Initialize queue provider.
        
        Args:
            config: Configuration dict with:
                - answers: List of pre-programmed answers
        """
        self.answers_queue = deque(config.get('answers', []))
        self.pending: Dict[str, str] = {}  # request_id -> question
    
    def ask_workflow(self, request_id: str, question: str,
                     valid_responses: List[str], **kwargs):
        """Store workflow question."""
        self.pending[request_id] = question
    
    def ask_llm(self, request_id: str, question: str, **kwargs):
        """Store LLM question."""
        self.pending[request_id] = question
    
    def check_answer(self, request_id: str) -> Optional[Answer]:
        """Check if answer available."""
        if request_id in self.pending and self.answers_queue:
            value = self.answers_queue.popleft()
            del self.pending[request_id]
            return Answer(
                request_id=request_id,
                value=value,
                timestamp=time.time(),
                provider='queue'
            )
        return None
    
    def get_answer(self, request_id: str) -> Answer:
        """Get answer (blocking)."""
        # For testing, we don't actually block
        return self.check_answer(request_id)
    
    def reject_answer(self, request_id: str, reason: str):
        """Reject answer - for testing, just re-add to pending."""
        # In testing, we might want to re-add the request
        pass
    
    def list_pending(self) -> List[str]:
        """List pending requests."""
        return list(self.pending.keys())
    
    def re_ask(self, request_id: str):
        """Re-ask question (no-op for queue provider)."""
        pass
