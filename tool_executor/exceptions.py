"""Custom exceptions for tool executor."""

from typing import List, Dict, Any


class WorkflowTransition(Exception):
    """Raised when workflow should transition to next node.
    
    This is the only exception that tools are allowed to raise.
    Only the Transition tool raises this exception.
    
    Attributes:
        next_node: ID of next workflow node
        knowledge_graph: Updated knowledge graph for next node
    """
    
    def __init__(self, next_node, knowledge_graph):
        """Initialize transition exception.
        
        Args:
            next_node: ID of next workflow node
            knowledge_graph: Updated knowledge graph instance
        """
        self.next_node = next_node
        self.knowledge_graph = knowledge_graph
        super().__init__(f"Transition to node: {next_node}")


class HITLTransition(Exception):
    """Raised when LLM requests human input via ask_human tool.
    
    This exception pauses the current node execution and creates
    a HITL work item that will resume the node after receiving answer.
    
    Attributes:
        request_id: Unique request identifier
        question: Question to ask human
        chat_history: Snapshot of chat history
        node_context: Node context for resumption
    """
    
    def __init__(self, request_id: str, question: str, 
                 chat_history: List[Dict[str, Any]], node_context: Dict[str, Any]):
        """Initialize HITL transition exception.
        
        Args:
            request_id: Unique request identifier
            question: Question to ask human
            chat_history: Snapshot of chat history for restoration
            node_context: Node context for resumption
        """
        self.request_id = request_id
        self.question = question
        self.chat_history = chat_history
        self.node_context = node_context
        super().__init__(f"HITL requested: {question}")
