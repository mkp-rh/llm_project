"""Unit tests for KnowledgeGraph."""

import unittest
import json
from project.knowledge_graph import KnowledgeGraph


class TestKnowledgeGraphBasics(unittest.TestCase):
    """Test basic KnowledgeGraph operations."""
    
    def test_empty_initialization(self):
        """Test creating an empty knowledge graph."""
        kg = KnowledgeGraph()
        self.assertEqual(len(kg), 0)
        self.assertFalse(kg)
        self.assertEqual(kg.to_list(), [])
    
    def test_append_creates_new_instance(self):
        """Test that append returns a new instance."""
        kg1 = KnowledgeGraph()
        kg2 = kg1.append("Node1", {"key": "value"})
        
        self.assertIsNot(kg1, kg2)
        self.assertEqual(len(kg1), 0)
        self.assertEqual(len(kg2), 1)
    
    def test_append_single_entry(self):
        """Test appending a single entry."""
        kg = KnowledgeGraph()
        kg = kg.append("AnalyzeCode", {"issues": ["bug1", "bug2"]})
        
        self.assertEqual(len(kg), 1)
        self.assertTrue(kg)
        entries = kg.to_list()
        self.assertEqual(entries, [["AnalyzeCode", {"issues": ["bug1", "bug2"]}]])
    
    def test_append_multiple_entries(self):
        """Test appending multiple entries."""
        kg = KnowledgeGraph()
        kg = kg.append("Node1", {"a": 1})
        kg = kg.append("Node2", {"b": 2})
        kg = kg.append("Node3", {"c": 3})
        
        self.assertEqual(len(kg), 3)
        entries = kg.to_list()
        self.assertEqual(entries, [
            ["Node1", {"a": 1}],
            ["Node2", {"b": 2}],
            ["Node3", {"c": 3}]
        ])
    
    def test_append_same_node_multiple_times(self):
        """Test appending to the same node multiple times."""
        kg = KnowledgeGraph()
        kg = kg.append("AnalyzeCode", {"issues": ["bug1"]})
        kg = kg.append("AnalyzeCode", {"issues": ["bug2"]})
        
        self.assertEqual(len(kg), 2)
        all_data = kg.get_by_node("AnalyzeCode")
        self.assertEqual(len(all_data), 2)
    
    def test_append_validates_data_type(self):
        """Test that append validates data is a dict."""
        kg = KnowledgeGraph()
        
        with self.assertRaises(TypeError):
            kg.append("Node1", "not a dict")
        
        with self.assertRaises(TypeError):
            kg.append("Node1", ["not", "a", "dict"])
        
        with self.assertRaises(TypeError):
            kg.append("Node1", 123)
    
    def test_append_validates_node_title(self):
        """Test that append validates node_title."""
        kg = KnowledgeGraph()
        
        with self.assertRaises(ValueError):
            kg.append("", {"key": "value"})
        
        with self.assertRaises(ValueError):
            kg.append(None, {"key": "value"})


class TestKnowledgeGraphQuery(unittest.TestCase):
    """Test query methods."""
    
    def setUp(self):
        """Set up test knowledge graph."""
        kg = KnowledgeGraph()
        kg = kg.append("AnalyzeCode", {
            "issues": ["bug1", "bug2"],
            "complexity": 8.5
        })
        kg = kg.append("ReviewTests", {
            "coverage": 0.85,
            "failing_tests": []
        })
        kg = kg.append("AnalyzeCode", {
            "issues": ["bug3"],
            "files_checked": 5
        })
        self.kg = kg
    
    def test_get_by_node(self):
        """Test getting all data from a specific node."""
        data = self.kg.get_by_node("AnalyzeCode")
        self.assertEqual(len(data), 2)
        self.assertEqual(data[0]["issues"], ["bug1", "bug2"])
        self.assertEqual(data[1]["issues"], ["bug3"])
    
    def test_get_by_node_not_found(self):
        """Test getting data from non-existent node."""
        data = self.kg.get_by_node("NonExistentNode")
        self.assertEqual(data, [])
    
    def test_get_latest_by_node(self):
        """Test getting most recent data from a node."""
        data = self.kg.get_latest_by_node("AnalyzeCode")
        self.assertEqual(data, {"issues": ["bug3"], "files_checked": 5})
    
    def test_get_latest_by_node_not_found(self):
        """Test getting latest from non-existent node."""
        data = self.kg.get_latest_by_node("NonExistentNode")
        self.assertIsNone(data)
    
    def test_search_finds_most_recent(self):
        """Test that search returns most recent value."""
        # "issues" appears in two AnalyzeCode entries
        issues = self.kg.search("issues")
        self.assertEqual(issues, ["bug3"])  # Most recent
    
    def test_search_with_default(self):
        """Test search with default value."""
        value = self.kg.search("nonexistent_key", default="default_value")
        self.assertEqual(value, "default_value")
    
    def test_search_all(self):
        """Test searching all nodes for a key."""
        results = self.kg.search_all("issues")
        self.assertEqual(len(results), 2)
        self.assertEqual(results[0], ("AnalyzeCode", ["bug1", "bug2"]))
        self.assertEqual(results[1], ("AnalyzeCode", ["bug3"]))
    
    def test_search_all_not_found(self):
        """Test search_all with non-existent key."""
        results = self.kg.search_all("nonexistent")
        self.assertEqual(results, [])
    
    def test_get_all_nodes(self):
        """Test getting list of all node titles."""
        nodes = self.kg.get_all_nodes()
        self.assertEqual(nodes, ["AnalyzeCode", "ReviewTests"])
    
    def test_flatten(self):
        """Test flattening to a single dict."""
        flat = self.kg.flatten()
        
        # Later values should win
        self.assertEqual(flat["issues"], ["bug3"])
        self.assertEqual(flat["coverage"], 0.85)
        self.assertEqual(flat["failing_tests"], [])
        self.assertEqual(flat["files_checked"], 5)


class TestKnowledgeGraphImmutability(unittest.TestCase):
    """Test immutability and thread safety."""
    
    def test_copy_is_cheap(self):
        """Test that copy shares internal data."""
        kg1 = KnowledgeGraph()
        kg1 = kg1.append("Node1", {"key": "value"})
        kg2 = kg1.copy()
        
        # Should be equal
        self.assertEqual(kg1, kg2)
        self.assertIsNot(kg1, kg2)
    
    def test_forking_workflow(self):
        """Test forking for parallel workflow branches."""
        # Base knowledge graph
        kg = KnowledgeGraph()
        kg = kg.append("AnalyzeCode", {"issues": ["bug1", "bug2"]})
        kg = kg.append("ReviewTests", {"coverage": 0.85})
        
        # Fork into two branches
        kg_refactor = kg.append("PlanRefactor", {"approach": "extract_class"})
        kg_patch = kg.append("PlanPatch", {"approach": "minimal_fix"})
        
        # Branches should be independent
        self.assertEqual(len(kg), 2)
        self.assertEqual(len(kg_refactor), 3)
        self.assertEqual(len(kg_patch), 3)
        
        # Check branch-specific data
        self.assertEqual(kg_refactor.search("approach"), "extract_class")
        self.assertEqual(kg_patch.search("approach"), "minimal_fix")
        
        # Original should be unchanged
        self.assertIsNone(kg.search("approach"))
    
    def test_immutable_iteration(self):
        """Test that iterating doesn't allow modification."""
        kg = KnowledgeGraph()
        kg = kg.append("Node1", {"key": "value"})
        
        # Get the internal tuple
        for node, data in kg:
            # This should not affect the knowledge graph
            pass
        
        # Should still have the entry
        self.assertEqual(len(kg), 1)


class TestKnowledgeGraphSerialization(unittest.TestCase):
    """Test serialization and deserialization."""
    
    def test_to_list(self):
        """Test exporting to list."""
        kg = KnowledgeGraph()
        kg = kg.append("Node1", {"a": 1, "b": 2})
        kg = kg.append("Node2", {"c": 3})
        
        data = kg.to_list()
        self.assertEqual(data, [
            ["Node1", {"a": 1, "b": 2}],
            ["Node2", {"c": 3}]
        ])
    
    def test_from_list(self):
        """Test loading from list."""
        data = [
            ["Node1", {"a": 1, "b": 2}],
            ["Node2", {"c": 3}]
        ]
        kg = KnowledgeGraph.from_list(data)
        
        self.assertEqual(len(kg), 2)
        self.assertEqual(kg.search("a"), 1)
        self.assertEqual(kg.search("c"), 3)
    
    def test_round_trip(self):
        """Test serialization round-trip."""
        kg1 = KnowledgeGraph()
        kg1 = kg1.append("AnalyzeCode", {"issues": ["bug1"]})
        kg1 = kg1.append("ReviewTests", {"coverage": 0.85})
        
        # Serialize and deserialize
        data = kg1.to_list()
        kg2 = KnowledgeGraph.from_list(data)
        
        # Should be equal
        self.assertEqual(kg1, kg2)
        self.assertEqual(kg1.to_list(), kg2.to_list())
    
    def test_json_serialization(self):
        """Test JSON serialization."""
        kg = KnowledgeGraph()
        kg = kg.append("Node1", {"key": "value"})
        
        # Serialize to JSON
        json_str = json.dumps(kg.to_list())
        
        # Deserialize from JSON
        data = json.loads(json_str)
        kg_restored = KnowledgeGraph.from_list(data)
        
        self.assertEqual(kg, kg_restored)
    
    def test_from_list_validates_format(self):
        """Test that from_list validates input format."""
        # Not a list
        with self.assertRaises(ValueError):
            KnowledgeGraph.from_list("not a list")
        
        # Wrong number of elements
        with self.assertRaises(ValueError):
            KnowledgeGraph.from_list([["Node1"]])
        
        with self.assertRaises(ValueError):
            KnowledgeGraph.from_list([["Node1", {}, "extra"]])
        
        # Wrong types
        with self.assertRaises(ValueError):
            KnowledgeGraph.from_list([[123, {}]])
        
        with self.assertRaises(ValueError):
            KnowledgeGraph.from_list([["Node1", "not a dict"]])


class TestKnowledgeGraphMagicMethods(unittest.TestCase):
    """Test magic methods."""
    
    def test_len(self):
        """Test __len__."""
        kg = KnowledgeGraph()
        self.assertEqual(len(kg), 0)
        
        kg = kg.append("Node1", {})
        self.assertEqual(len(kg), 1)
        
        kg = kg.append("Node2", {})
        self.assertEqual(len(kg), 2)
    
    def test_bool(self):
        """Test __bool__."""
        kg = KnowledgeGraph()
        self.assertFalse(kg)
        
        kg = kg.append("Node1", {})
        self.assertTrue(kg)
    
    def test_iter(self):
        """Test __iter__."""
        kg = KnowledgeGraph()
        kg = kg.append("Node1", {"a": 1})
        kg = kg.append("Node2", {"b": 2})
        
        items = list(kg)
        self.assertEqual(len(items), 2)
        self.assertEqual(items[0], ("Node1", {"a": 1}))
        self.assertEqual(items[1], ("Node2", {"b": 2}))
    
    def test_repr(self):
        """Test __repr__."""
        kg = KnowledgeGraph()
        self.assertEqual(repr(kg), "KnowledgeGraph(0 entries)")
        
        kg = kg.append("Node1", {})
        self.assertEqual(repr(kg), "KnowledgeGraph(1 entries)")
        
        kg = kg.append("Node2", {})
        self.assertEqual(repr(kg), "KnowledgeGraph(2 entries)")
    
    def test_eq(self):
        """Test __eq__."""
        kg1 = KnowledgeGraph()
        kg1 = kg1.append("Node1", {"a": 1})
        
        kg2 = KnowledgeGraph()
        kg2 = kg2.append("Node1", {"a": 1})
        
        kg3 = KnowledgeGraph()
        kg3 = kg3.append("Node1", {"a": 2})
        
        self.assertEqual(kg1, kg2)
        self.assertNotEqual(kg1, kg3)
        self.assertNotEqual(kg1, "not a kg")


class TestKnowledgeGraphRealWorldScenarios(unittest.TestCase):
    """Test realistic usage scenarios."""
    
    def test_code_analysis_pipeline(self):
        """Test a code analysis pipeline scenario."""
        kg = KnowledgeGraph()
        
        # Step 1: Analyze code
        kg = kg.append("AnalyzeCode", {
            "files_analyzed": ["main.py", "utils.py"],
            "issues_found": ["bug1", "bug2", "bug3"],
            "complexity_score": 8.5
        })
        
        # Step 2: Review tests
        kg = kg.append("ReviewTests", {
            "test_coverage": 0.75,
            "failing_tests": ["test_login"],
            "missing_tests": ["test_logout"]
        })
        
        # Step 3: Generate recommendations
        issues = kg.search("issues_found")
        coverage = kg.search("test_coverage")
        
        kg = kg.append("GenerateRecommendations", {
            "priority": "high" if len(issues) > 2 else "medium",
            "should_refactor": coverage < 0.80
        })
        
        # Verify final state
        self.assertEqual(len(kg), 3)
        self.assertEqual(kg.search("priority"), "high")
        self.assertTrue(kg.search("should_refactor"))
    
    def test_parallel_exploration(self):
        """Test parallel workflow exploration."""
        # Base analysis
        kg = KnowledgeGraph()
        kg = kg.append("AnalyzeIssue", {
            "issue_type": "bug",
            "severity": "high",
            "affected_files": ["auth.py"]
        })
        
        # Fork into multiple solution approaches
        approaches = []
        
        kg_approach1 = kg.append("ApproachRefactor", {
            "strategy": "refactor",
            "estimated_time": "2 days",
            "risk": "medium"
        })
        approaches.append(("refactor", kg_approach1))
        
        kg_approach2 = kg.append("ApproachPatch", {
            "strategy": "quick_patch",
            "estimated_time": "2 hours",
            "risk": "low"
        })
        approaches.append(("patch", kg_approach2))
        
        kg_approach3 = kg.append("ApproachRewrite", {
            "strategy": "rewrite",
            "estimated_time": "5 days",
            "risk": "high"
        })
        approaches.append(("rewrite", kg_approach3))
        
        # All should have the base analysis
        for name, approach_kg in approaches:
            self.assertEqual(approach_kg.search("issue_type"), "bug")
            self.assertEqual(approach_kg.search("severity"), "high")
        
        # Each should have unique strategy
        strategies = [kg.search("strategy") for _, kg in approaches]
        self.assertEqual(set(strategies), {"refactor", "quick_patch", "rewrite"})
    
    def test_checkpoint_and_resume(self):
        """Test saving and resuming a pipeline."""
        # Run part of pipeline
        kg = KnowledgeGraph()
        kg = kg.append("Step1", {"result": "A"})
        kg = kg.append("Step2", {"result": "B"})
        
        # Save checkpoint
        checkpoint_data = kg.to_list()
        checkpoint_json = json.dumps(checkpoint_data)
        
        # Simulate crash and restart
        # ... time passes ...
        
        # Resume from checkpoint
        restored_data = json.loads(checkpoint_json)
        kg_resumed = KnowledgeGraph.from_list(restored_data)
        
        # Continue pipeline
        kg_resumed = kg_resumed.append("Step3", {"result": "C"})
        
        # Verify continuity
        self.assertEqual(len(kg_resumed), 3)
        self.assertEqual(kg_resumed.search("result"), "C")
        results = [data["result"] for _, data in kg_resumed]
        self.assertEqual(results, ["A", "B", "C"])


if __name__ == '__main__':
    unittest.main()
