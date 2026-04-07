"""Transition tool - special workflow navigation tool."""

import json
from typing import Dict, Any
from ..base import BaseTool
from ..exceptions import WorkflowTransition


class Transition(BaseTool):
    """Transition to next workflow node.
    
    Parameters:
    - decision (string, required): Edge label to follow
    - metadata (object, optional): Data to store in knowledge graph
    
    Returns: Transition confirmation (never actually returned - raises exception)
    
    This tool is special - it raises WorkflowTransition exception to signal
    that the current node is complete and workflow should move to next node.
    """
    
    name = "transition"
    
    def __call__(self, params: Dict[str, Any]) -> Dict[str, Any]:
        try:
            # Validate parameters
            if "decision" not in params:
                valid_labels = self.node_context.get('valid_labels', [])
                return {
                    "success": False,
                    "output": f"Missing 'decision' parameter. Valid labels: {valid_labels}"
                }
            
            decision = params["decision"]
            metadata = params.get("metadata", {})
            
            # Parse metadata if it's a JSON string
            if isinstance(metadata, str):
                try:
                    metadata = json.loads(metadata)
                except json.JSONDecodeError as e:
                    return {
                        "success": False,
                        "output": f"Invalid JSON in metadata parameter: {str(e)}"
                    }
            
            # Validate metadata is provided (REQUIRED)
            if not metadata or not isinstance(metadata, dict) or len(metadata) == 0:
                return {
                    "success": False,
                    "output": f"Missing 'metadata' parameter. You MUST pass all important context data (ticket info, decisions, library lists, etc.) via the metadata parameter so subsequent nodes can access it. Example: transition({{\"decision\": \"{decision}\", \"metadata\": {{\"current_ticket_id\": \"1\", \"current_ticket_title\": \"...\"}}}})"}
            
            # Validate decision is valid label
            valid_labels = self.node_context.get('valid_labels', [])
            if decision not in valid_labels:
                return {
                    "success": False,
                    "output": f"Invalid decision '{decision}'. Valid labels: {valid_labels}"
                }
            
            # Find next node
            edges = self.node_context.get('edges', {})
            next_node = edges.get(decision)
            
            if not next_node:
                return {
                    "success": False,
                    "output": f"No target node found for decision '{decision}'"
                }
            
            # Copy knowledge graph
            kg_copy = self.knowledge_graph.copy()
            
            # Add metadata if provided
            if metadata:
                node_id = self.node_context.get('node_id', 'unknown')
                kg_copy = kg_copy.append(node_id, metadata)
            
            # Append to work queue
            self.work_queue.append([next_node, kg_copy])
            
            # Raise transition exception (pipeline catches this)
            raise WorkflowTransition(next_node, kg_copy)
            
        except WorkflowTransition:
            # Re-raise transition exception
            raise
        except Exception as e:
            # Catch any other errors and return as tool error
            return {"success": False, "output": f"Transition error: {str(e)}"}
