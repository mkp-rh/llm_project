"""HITL tools for human-in-the-loop interaction."""

import uuid
from typing import Dict, Any, List, Optional

from .base import BaseTool
from .exceptions import HITLTransition


class AskHumanTool(BaseTool):
    """Tool for LLMs to request human input.
    
    This tool collects HITL requests during tool execution and
    raises HITLTransition after all tools complete.
    """
    
    def __init__(self, manager, node_id: str, node_context: Dict[str, Any]):
        """Initialize ask_human tool.
        
        Args:
            manager: ToolManager instance
            node_id: Current node ID
            node_context: Node context for resumption
        """
        super().__init__(manager)
        self.node_id = node_id
        self.node_context = node_context
        self.hitl_requests: List[Dict[str, Any]] = []
        self.chat_history_snapshot: Optional[List] = None
    
    def __call__(self, params: Dict[str, Any]) -> Dict[str, Any]:
        """Ask a human a question and wait for their response.
        
        Use this when you need human judgment, approval, or input 
        that cannot be automated. You can call this multiple times 
        in one response if you have multiple questions.
        
        Args:
            params: Dict containing:
                - question (required): The question to ask the human
                - context (optional): Background information
                
        Returns:
            Acknowledgment that question was submitted
        """
        question = params.get('question')
        if not question:
            return {
                'success': False,
                'output': 'Error: question parameter is required'
            }
        
        context = params.get('context', '')
        tool_call_id = params.get('_tool_call_id', '')  # Internal param from manager
        
        # Generate unique request ID
        request_id = f"llm_{self.node_id}_{uuid.uuid4().hex[:8]}"
        
        # Store request
        self.hitl_requests.append({
            'request_id': request_id,
            'question': question,
            'context': context,
            'tool_call_id': tool_call_id
        })
        
        # Return acknowledgment (not the actual answer)
        return {
            'success': True,
            'output': f"[HITL_REQUEST:{request_id}] Question submitted to human. Execution paused pending response."
        }
    
    def set_chat_history_snapshot(self, chat_history: List):
        """Set chat history snapshot for restoration.
        
        Args:
            chat_history: Current chat history to snapshot
        """
        self.chat_history_snapshot = chat_history.copy()
    
    def finalize(self) -> Optional[HITLTransition]:
        """Check if HITL was requested and create transition.
        
        Called after all tools execute to check if any HITL requests
        were made.
        
        Returns:
            HITLTransition if HITL was requested, None otherwise
        """
        if not self.hitl_requests:
            return None
        
        # Handle multiple requests
        if len(self.hitl_requests) > 1:
            # Concatenate multiple questions
            concatenated = self._concatenate_questions(self.hitl_requests)
            request_id = f"llm_{self.node_id}_{uuid.uuid4().hex[:8]}_multi"
            
            # For multiple requests, store all tool_call_ids
            tool_call_ids = [r['tool_call_id'] for r in self.hitl_requests]
            
            return HITLTransition(
                request_id=request_id,
                question=concatenated['question'],
                chat_history=self.chat_history_snapshot or [],
                node_context={
                    **self.node_context,
                    'multiple_questions': concatenated['questions'],
                    'original_requests': self.hitl_requests,
                    'tool_call_id': tool_call_ids[0] if tool_call_ids else ''  # Use first for simplicity
                }
            )
        else:
            # Single request
            req = self.hitl_requests[0]
            return HITLTransition(
                request_id=req['request_id'],
                question=req['question'],
                chat_history=self.chat_history_snapshot or [],
                node_context={
                    **self.node_context,
                    'tool_call_id': req['tool_call_id']
                }
            )
    
    def _concatenate_questions(self, requests: List[Dict[str, Any]]) -> Dict[str, Any]:
        """Concatenate multiple HITL requests into single question.
        
        Args:
            requests: List of request dicts
            
        Returns:
            Dict with 'question' and 'questions' keys
        """
        parts = []
        for i, req in enumerate(requests, 1):
            parts.append(f"Question {i}: {req['question']}")
            if req.get('context'):
                parts.append(f"Context: {req['context']}")
            parts.append("")  # Blank line
        
        header = f"The system has {len(requests)} questions for you:\n\n"
        full_question = header + "\n".join(parts)
        
        return {
            'question': full_question,
            'questions': [r['question'] for r in requests]
        }
