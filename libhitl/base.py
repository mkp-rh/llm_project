"""Base classes for LibHITL providers."""

from abc import ABC, abstractmethod
from typing import List, Dict, Any, Optional
from dataclasses import dataclass, field
import time


@dataclass
class Answer:
    """Human response to a HITL question."""
    request_id: str
    value: str
    timestamp: float = field(default_factory=time.time)
    provider: str = "unknown"
    metadata: Dict[str, Any] = field(default_factory=dict)


class LibHITL(ABC):
    """Abstract interface for human input providers."""
    
    @abstractmethod
    def ask_workflow(self, request_id: str, question: str, 
                     valid_responses: List[str], **kwargs) -> None:
        """Submit a workflow HITL question with fixed responses.
        
        Args:
            request_id: Unique identifier for this request
            question: Question text to present
            valid_responses: List of valid response options
            **kwargs: Additional context (node_context, knowledge_graph, etc.)
        """
        pass
    
    @abstractmethod
    def ask_llm(self, request_id: str, question: str, **kwargs) -> None:
        """Submit an LLM HITL question with freeform response.
        
        Args:
            request_id: Unique identifier for this request
            question: Question text to present
            **kwargs: Additional context
        """
        pass
    
    @abstractmethod
    def check_answer(self, request_id: str) -> Optional[Answer]:
        """Check if an answer is available (non-blocking).
        
        Args:
            request_id: Request to check
            
        Returns:
            Answer if available, None otherwise
        """
        pass
    
    @abstractmethod
    def get_answer(self, request_id: str) -> Answer:
        """Get an answer (blocking until available).
        
        Args:
            request_id: Request to get answer for
            
        Returns:
            Answer when available
        """
        pass
    
    @abstractmethod
    def reject_answer(self, request_id: str, reason: str) -> None:
        """Reject an invalid answer and re-ask the question.
        
        Args:
            request_id: Request ID
            reason: Why the answer was rejected
        """
        pass
    
    @abstractmethod
    def list_pending(self) -> List[str]:
        """List all pending request IDs.
        
        Returns:
            List of request IDs waiting for answers
        """
        pass
    
    @abstractmethod
    def re_ask(self, request_id: str) -> None:
        """Re-display a pending question.
        
        Args:
            request_id: Request to re-display
        """
        pass
