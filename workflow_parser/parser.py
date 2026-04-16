"""Workflow DOT file parser."""

import os
import re
from typing import Dict, List, Any, Optional


class WorkflowParseError(Exception):
    """Raised when workflow parsing fails."""
    pass


class WorkflowParser:
    """Parser for workflow DOT files.
    
    Implements minimal Attractor spec + project-specific attributes:
    - Graph: system_prompt, goal (Attractor)
    - Nodes: keyword, prompt, error_prompt, label, shape
    - Edges: label
    
    Example:
        >>> parser = WorkflowParser("workflow.dot")
        >>> start = parser.get_start_node()
        >>> info = parser.get_node_info(start)
        >>> print(info['prompt'])
    """
    
    def __init__(self, dot_file_path: str):
        """Load and parse DOT file.
        
        Args:
            dot_file_path: Path to .dot workflow file
            
        Raises:
            FileNotFoundError: If file doesn't exist
            WorkflowParseError: If DOT syntax is invalid
        """
        if not os.path.exists(dot_file_path):
            raise FileNotFoundError(f"Workflow file not found: {dot_file_path}")
        
        try:
            with open(dot_file_path, 'r') as f:
                self.dot_content = f.read()
            
            self.dot_file_path = dot_file_path
            self._graph_attrs = {}
            self._nodes = {}
            self._edges = {}
            
            self._parse()
            
        except Exception as e:
            if isinstance(e, (FileNotFoundError, WorkflowParseError)):
                raise
            raise WorkflowParseError(f"Failed to parse DOT file: {e}")
    
    def _parse(self):
        """Parse DOT file content."""
        # Remove comments
        content = re.sub(r'//.*$', '', self.dot_content, flags=re.MULTILINE)
        content = re.sub(r'/\*.*?\*/', '', content, flags=re.DOTALL)
        
        # Extract graph attributes
        graph_attr_pattern = r'graph\s*\[(.*?)\]'
        for match in re.finditer(graph_attr_pattern, content, re.DOTALL):
            attrs = match.group(1)
            self._parse_attributes(attrs, self._graph_attrs)
        
        # Extract nodes with balanced bracket matching
        # We need to handle attributes that contain brackets like {issues: [...]}
        pos = 0
        while True:
            # Find next potential node declaration
            match = re.search(r'(\w+)\s*\[', content[pos:], re.DOTALL)
            if not match:
                break
            
            node_id = match.group(1)
            bracket_start = pos + match.end()
            
            # Skip special keywords
            if node_id in ('graph', 'node', 'edge'):
                pos = bracket_start
                continue
            
            # Check if this is an edge (has -> before it)
            context_start = max(0, pos + match.start() - 20)
            context = content[context_start:pos + match.start()]
            if '->' in context:
                pos = bracket_start
                continue
            
            # Find matching closing bracket
            depth = 1
            i = bracket_start
            while i < len(content) and depth > 0:
                if content[i] == '"':
                    # Skip quoted strings
                    i += 1
                    while i < len(content) and content[i] != '"':
                        if content[i] == '\\':
                            i += 2  # Skip escaped char
                        else:
                            i += 1
                    i += 1
                elif content[i] == '[':
                    depth += 1
                    i += 1
                elif content[i] == ']':
                    depth -= 1
                    i += 1
                else:
                    i += 1
            
            if depth == 0:
                attrs_str = content[bracket_start:i-1]
                attrs = {
                    'id': node_id,
                    'label': node_id,
                    'shape': 'box',
                    'keyword': '',
                    'prompt': '',
                    'error_prompt': '',
                }
                self._parse_attributes(attrs_str, attrs)
                self._nodes[node_id] = attrs
            
            pos = i
        
        # Extract edges
        edge_pattern = r'(\w+)\s*->\s*(\w+)\s*(?:\[(.*?)\])?'
        for match in re.finditer(edge_pattern, content, re.DOTALL):
            from_node = match.group(1)
            to_node = match.group(2)
            attrs_str = match.group(3) or ''
            
            # Skip special nodes
            if from_node in ('node', 'edge', 'graph') or to_node in ('node', 'edge', 'graph'):
                continue
            
            edge_attrs = {'label': ''}
            self._parse_attributes(attrs_str, edge_attrs)
            
            if from_node not in self._edges:
                self._edges[from_node] = []
            
            self._edges[from_node].append({
                'to_node': to_node,
                'label': edge_attrs['label']
            })
    
    def _parse_attributes(self, attrs_str: str, target_dict: Dict):
        """Parse attribute string and update target dict.
        
        Args:
            attrs_str: String like 'key="value", key2="value2"'
            target_dict: Dictionary to update with parsed attributes
        """
        # Pattern: key = "value" (with escaped quotes support) or key = bareword
        # Handle multi-line strings and escaped quotes
        attr_pattern = r'(\w+)\s*=\s*(?:"((?:[^"\\]|\\.)*)"|(\w+))'
        for match in re.finditer(attr_pattern, attrs_str, re.DOTALL):
            key = match.group(1)
            # Group 2 is quoted value, group 3 is bareword
            value = match.group(2) if match.group(2) is not None else match.group(3)
            if value is not None:
                # Unescape quotes
                value = value.replace('\\"', '"')
                target_dict[key] = value
    
    def get_start_node(self) -> str:
        """Get the start node ID.
        
        Finds node with shape=Mdiamond (Attractor convention).
        
        Returns:
            Node ID of start node
            
        Raises:
            WorkflowParseError: If no start node or multiple start nodes found
        """
        start_nodes = [
            node_id for node_id, info in self._nodes.items()
            if info['shape'] == 'Mdiamond'
        ]
        
        if len(start_nodes) == 0:
            raise WorkflowParseError("No start node found (shape=Mdiamond)")
        
        if len(start_nodes) > 1:
            raise WorkflowParseError(f"Multiple start nodes found: {start_nodes}")
        
        return start_nodes[0]
    
    def get_node_info(self, node_id: str) -> Dict[str, Any]:
        """Get information about a node.
        
        Args:
            node_id: Node identifier from DOT file
            
        Returns:
            Dictionary with node information:
            {
                "id": "analyze_code",
                "label": "Analyze Code",
                "keyword": "accurate",
                "prompt": "Analyze...",
                "error_prompt": "Invalid format...",
                "shape": "box",
                "edges": [
                    {"to_node": "fix_issues", "label": "issues_found"},
                    {"to_node": "done", "label": "no_issues"}
                ]
            }
            
        Raises:
            KeyError: If node doesn't exist
        """
        if node_id not in self._nodes:
            raise KeyError(f"Node not found: {node_id}")
        
        node_info = self._nodes[node_id].copy()
        node_info['edges'] = self._edges.get(node_id, [])
        
        return node_info
    
    def get_system_prompt(self) -> str:
        """Get graph-level system prompt.
        
        Returns:
            System prompt string or empty string if not set
        """
        return self._graph_attrs.get('system_prompt', '')
    
    def get_graph_goal(self) -> str:
        """Get graph-level goal (Attractor attribute).
        
        Used for $goal variable expansion in prompts.
        
        Returns:
            Goal string or empty string if not set
        """
        return self._graph_attrs.get('goal', '')
    
    def get_all_nodes(self) -> List[str]:
        """Get list of all node IDs.
        
        Returns:
            List of node IDs
        """
        return list(self._nodes.keys())
    
    def validate(self) -> List[str]:
        """Validate workflow structure.
        
        Checks:
        - Has exactly one start node (shape=Mdiamond)
        - All edges reference existing nodes
        - All nodes have required attributes (keyword, prompt)
        - At least one end node (shape=Msquare) recommended
        
        Returns:
            List of error messages (empty list if valid)
        """
        errors = []
        
        # Check for start node
        try:
            self.get_start_node()
        except WorkflowParseError as e:
            errors.append(str(e))
        
        # Check for end node (warning, not error)
        end_nodes = [
            node_id for node_id, info in self._nodes.items()
            if info['shape'] == 'Msquare'
        ]
        if len(end_nodes) == 0:
            errors.append("Warning: No end node found (shape=Msquare)")
        
        # Check all edges reference existing nodes
        for from_node, edges in self._edges.items():
            for edge in edges:
                to_node = edge['to_node']
                if to_node not in self._nodes:
                    errors.append(f"Edge from '{from_node}' references non-existent node '{to_node}'")
        
        # Check required node attributes
        for node_id, info in self._nodes.items():
            # Skip special shapes (start/end don't need keyword/prompt)
            if info['shape'] in ('Mdiamond', 'Msquare'):
                continue
            
            if not info['keyword']:
                errors.append(f"Node '{node_id}' missing required attribute: keyword")
            
            if not info['prompt']:
                errors.append(f"Node '{node_id}' missing required attribute: prompt")
        
        # Check for disconnected nodes (nodes with no incoming or outgoing edges)
        nodes_with_edges = set()
        nodes_with_edges.update(self._edges.keys())
        for edges in self._edges.values():
            nodes_with_edges.update(edge['to_node'] for edge in edges)
        
        for node_id in self._nodes.keys():
            # Start nodes don't need incoming edges
            if self._nodes[node_id]['shape'] == 'Mdiamond':
                continue
            # End nodes don't need outgoing edges
            if self._nodes[node_id]['shape'] == 'Msquare':
                continue
            
            if node_id not in nodes_with_edges:
                errors.append(f"Node '{node_id}' is disconnected (no edges)")
        
        return errors
    
    def expand_variables(self, text: str) -> str:
        """Expand variables in text.
        
        Supports:
        - $goal -> graph goal attribute
        
        Args:
            text: Text with variables
            
        Returns:
            Text with variables expanded
        """
        goal = self.get_graph_goal()
        return text.replace('$goal', goal)
    
    def __repr__(self) -> str:
        """String representation."""
        return f"WorkflowParser({len(self._nodes)} nodes, {sum(len(e) for e in self._edges.values())} edges)"
