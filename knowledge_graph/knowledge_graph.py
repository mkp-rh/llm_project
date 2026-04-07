"""Immutable append-only knowledge graph implementation."""

import copy
from typing import List, Tuple, Dict, Any, Optional, Iterator


class KnowledgeGraph:
    """Immutable provenance-tracking context store.
    
    Stores data from workflow nodes as a list of [node_title, storage_dict] pairs.
    Each append returns a new KnowledgeGraph instance, making it thread-safe and
    ideal for parallel workflow execution.
    
    Structure:
        [
            ("NodeTitle", {"key": "value"}),
            ("NodeTitle", {"key": "value"}),
            ...
        ]
    
    Example:
        >>> kg = KnowledgeGraph()
        >>> kg = kg.append("AnalyzeCode", {"issues": ["bug1", "bug2"]})
        >>> kg = kg.append("ReviewTests", {"coverage": 0.85})
        >>> 
        >>> # Fork for parallel branches
        >>> kg_refactor = kg.append("PlanRefactor", {"approach": "extract"})
        >>> kg_patch = kg.append("PlanPatch", {"approach": "minimal"})
        >>> 
        >>> # Query data
        >>> issues = kg.get_by_node("AnalyzeCode")
        >>> coverage = kg.search("coverage")
        >>> 
        >>> # Serialize
        >>> data = kg.to_list()
        >>> kg_restored = KnowledgeGraph.from_list(data)
    """
    
    def __init__(self, entries: Optional[Tuple[Tuple[str, Dict[str, Any]], ...]] = None):
        """Initialize knowledge graph.
        
        Args:
            entries: Optional tuple of (node_title, data_dict) tuples.
                    Internal use - prefer from_list() for deserialization.
        """
        self._entries = tuple(entries) if entries else ()
    
    def append(self, node_title: str, data: Dict[str, Any]) -> 'KnowledgeGraph':
        """Add data from a node, returning a NEW KnowledgeGraph.
        
        Args:
            node_title: Title/name of the workflow node
            data: Dictionary of data to store
            
        Returns:
            New KnowledgeGraph instance with the appended entry
            
        Raises:
            TypeError: If data is not a dict
            ValueError: If node_title is empty
        """
        if not isinstance(data, dict):
            raise TypeError(f"Data must be a dict, got {type(data).__name__}")
        
        if not node_title or not isinstance(node_title, str):
            raise ValueError("node_title must be a non-empty string")
        
        new_entries = self._entries + ((node_title, data),)
        return KnowledgeGraph(new_entries)
    
    def get_by_node(self, node_title: str) -> List[Dict[str, Any]]:
        """Get all data entries from a specific node.
        
        Args:
            node_title: Node title to search for
            
        Returns:
            List of data dicts from matching nodes (empty if none found)
        """
        return [entry[1] for entry in self._entries if entry[0] == node_title]
    
    def get_latest_by_node(self, node_title: str) -> Optional[Dict[str, Any]]:
        """Get the most recent data entry from a specific node.
        
        Args:
            node_title: Node title to search for
            
        Returns:
            Most recent data dict from the node, or None if not found
        """
        matches = self.get_by_node(node_title)
        return matches[-1] if matches else None
    
    def search(self, key: str, default: Any = None) -> Any:
        """Search all nodes for a key, returning the most recent value.
        
        Searches backwards through the entry list (most recent first).
        
        Args:
            key: Key to search for in data dicts
            default: Default value if key not found
            
        Returns:
            Value for the key from the most recent node that has it, or default
        """
        for node_title, data in reversed(self._entries):
            if key in data:
                return data[key]
        return default
    
    def search_all(self, key: str) -> List[Tuple[str, Any]]:
        """Search all nodes for a key, returning all matches with provenance.
        
        Args:
            key: Key to search for in data dicts
            
        Returns:
            List of (node_title, value) tuples for all nodes with that key
        """
        results = []
        for node_title, data in self._entries:
            if key in data:
                results.append((node_title, data[key]))
        return results
    
    def get_all_nodes(self) -> List[str]:
        """Get list of all node titles that have contributed data.
        
        Returns:
            List of node titles in order of appearance
        """
        seen = set()
        nodes = []
        for node_title, _ in self._entries:
            if node_title not in seen:
                seen.add(node_title)
                nodes.append(node_title)
        return nodes
    
    def flatten(self) -> Dict[str, Any]:
        """Flatten all entries to a single dict (latest value wins).
        
        Returns:
            Dictionary with all keys, where later entries override earlier ones
        """
        result = {}
        for node_title, data in self._entries:
            result.update(data)
        return result
    
    def copy(self) -> 'KnowledgeGraph':
        """Create a shallow copy.
        
        Since the structure is immutable, copy is very cheap - just creates
        a new wrapper around the same tuple.
        
        Returns:
            New KnowledgeGraph instance (shares same internal data)
        """
        return KnowledgeGraph(self._entries)
    
    def to_list(self) -> List[List]:
        """Export to a plain list for JSON serialization.
        
        Returns:
            List of [node_title, data_dict] pairs suitable for JSON
        """
        return [[entry[0], dict(entry[1])] for entry in self._entries]
    
    @classmethod
    def from_list(cls, entries: List[List]) -> 'KnowledgeGraph':
        """Load from a plain list (JSON deserialization).
        
        Args:
            entries: List of [node_title, data_dict] pairs
            
        Returns:
            New KnowledgeGraph instance
            
        Raises:
            ValueError: If entries format is invalid
        """
        if not isinstance(entries, list):
            raise ValueError("entries must be a list")
        
        tuples = []
        for i, entry in enumerate(entries):
            if not isinstance(entry, (list, tuple)) or len(entry) != 2:
                raise ValueError(f"Entry {i} must be [node_title, data_dict]")
            
            node_title, data = entry
            if not isinstance(node_title, str):
                raise ValueError(f"Entry {i}: node_title must be string")
            if not isinstance(data, dict):
                raise ValueError(f"Entry {i}: data must be dict")
            
            tuples.append((node_title, data))
        
        return cls(tuple(tuples))
    
    def __iter__(self) -> Iterator[Tuple[str, Dict[str, Any]]]:
        """Iterate over (node_title, data_dict) tuples."""
        return iter(self._entries)
    
    def __len__(self) -> int:
        """Get number of entries."""
        return len(self._entries)
    
    def __repr__(self) -> str:
        """String representation for debugging."""
        return f"KnowledgeGraph({len(self._entries)} entries)"
    
    def __eq__(self, other) -> bool:
        """Equality comparison."""
        if not isinstance(other, KnowledgeGraph):
            return False
        return self._entries == other._entries
    
    def __bool__(self) -> bool:
        """Truth value (True if has entries)."""
        return len(self._entries) > 0
