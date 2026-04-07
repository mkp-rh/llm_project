"""Unit tests for IssueTracker."""

import unittest
import os
import shutil
import tempfile
import sys

# Add project root to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))))

from project.issue_tracker import IssueTracker, Ticket


class TestIssueTrackerBasics(unittest.TestCase):
    """Test basic IssueTracker functionality."""
    
    def setUp(self):
        """Create temporary directory for tests."""
        self.test_dir = tempfile.mkdtemp()
        self.tracker = IssueTracker(self.test_dir)
    
    def tearDown(self):
        """Clean up temporary directory."""
        if os.path.exists(self.test_dir):
            shutil.rmtree(self.test_dir)
    
    def test_init_creates_issues_directory(self):
        """Test that initialization creates issues directory."""
        issues_dir = os.path.join(self.test_dir, 'issues')
        self.assertTrue(os.path.exists(issues_dir))
        self.assertTrue(os.path.isdir(issues_dir))
    
    def test_init_creates_next_id_file(self):
        """Test that initialization creates next ID file."""
        next_id_file = os.path.join(self.test_dir, 'issues', '.next_id')
        self.assertTrue(os.path.exists(next_id_file))
        
        with open(next_id_file, 'r') as f:
            content = f.read().strip()
            self.assertEqual(content, '1')
    
    def test_create_ticket(self):
        """Test creating a ticket."""
        ticket_id = self.tracker.create_ticket(
            subject="Test ticket",
            description="This is a test",
            priority="high"
        )
        
        self.assertEqual(ticket_id, 1)
        
        # Check file exists
        ticket_path = os.path.join(self.test_dir, 'issues', '0001.md')
        self.assertTrue(os.path.exists(ticket_path))
    
    def test_create_multiple_tickets(self):
        """Test creating multiple tickets increments ID."""
        id1 = self.tracker.create_ticket("First", "First ticket", "high")
        id2 = self.tracker.create_ticket("Second", "Second ticket", "med")
        id3 = self.tracker.create_ticket("Third", "Third ticket", "low")
        
        self.assertEqual(id1, 1)
        self.assertEqual(id2, 2)
        self.assertEqual(id3, 3)
    
    def test_ticket_file_format(self):
        """Test that ticket file has correct format."""
        self.tracker.create_ticket("Test", "Description", "high")
        
        ticket_path = os.path.join(self.test_dir, 'issues', '0001.md')
        with open(ticket_path, 'r') as f:
            content = f.read()
        
        # Check YAML front matter
        self.assertIn('---', content)
        self.assertIn('id: 1', content)
        self.assertIn('subject: Test', content)
        self.assertIn('priority: high', content)
        self.assertIn('status: open', content)
        self.assertIn('created:', content)
        self.assertIn('updated:', content)
        
        # Check body sections
        self.assertIn('## Description', content)
        self.assertIn('Description', content)
        self.assertIn('## Discussion', content)
    
    def test_invalid_priority(self):
        """Test that invalid priority raises error."""
        with self.assertRaises(ValueError) as ctx:
            self.tracker.create_ticket("Test", "Desc", "invalid")
        
        self.assertIn('Invalid priority', str(ctx.exception))
    
    def test_default_priority(self):
        """Test default priority is med."""
        ticket_id = self.tracker.create_ticket("Test", "Desc")
        ticket = self.tracker.get_ticket(ticket_id)
        
        self.assertEqual(ticket.priority, 'med')
    
    def test_default_status(self):
        """Test default status is open."""
        ticket_id = self.tracker.create_ticket("Test", "Desc", "high")
        ticket = self.tracker.get_ticket(ticket_id)
        
        self.assertEqual(ticket.status, 'open')


class TestIssueTrackerRetrieval(unittest.TestCase):
    """Test ticket retrieval functionality."""
    
    def setUp(self):
        """Create temporary directory and tracker."""
        self.test_dir = tempfile.mkdtemp()
        self.tracker = IssueTracker(self.test_dir)
    
    def tearDown(self):
        """Clean up temporary directory."""
        if os.path.exists(self.test_dir):
            shutil.rmtree(self.test_dir)
    
    def test_get_ticket(self):
        """Test getting a ticket by ID."""
        ticket_id = self.tracker.create_ticket("Test", "Description", "high")
        ticket = self.tracker.get_ticket(ticket_id)
        
        self.assertIsNotNone(ticket)
        self.assertEqual(ticket.id, ticket_id)
        self.assertEqual(ticket.subject, "Test")
        self.assertEqual(ticket.description, "Description")
        self.assertEqual(ticket.priority, "high")
        self.assertEqual(ticket.status, "open")
    
    def test_get_nonexistent_ticket(self):
        """Test getting non-existent ticket returns None."""
        ticket = self.tracker.get_ticket(999)
        self.assertIsNone(ticket)
    
    def test_ticket_has_timestamps(self):
        """Test that ticket has created and updated timestamps."""
        ticket_id = self.tracker.create_ticket("Test", "Desc", "med")
        ticket = self.tracker.get_ticket(ticket_id)
        
        self.assertIsNotNone(ticket.created)
        self.assertIsNotNone(ticket.updated)
        self.assertIn('T', ticket.created)  # ISO format
        self.assertIn('Z', ticket.created)  # UTC
    
    def test_ticket_string_representation(self):
        """Test ticket string representation."""
        ticket_id = self.tracker.create_ticket("Test ticket", "Desc", "high")
        ticket = self.tracker.get_ticket(ticket_id)
        
        str_repr = str(ticket)
        self.assertIn('0001', str_repr)
        self.assertIn('high', str_repr)
        self.assertIn('open', str_repr)
        self.assertIn('Test ticket', str_repr)


class TestIssueTrackerListing(unittest.TestCase):
    """Test ticket listing and filtering."""
    
    def setUp(self):
        """Create temporary directory and sample tickets."""
        self.test_dir = tempfile.mkdtemp()
        self.tracker = IssueTracker(self.test_dir)
        
        # Create sample tickets
        self.tracker.create_ticket("Bug 1", "First bug", "high")
        self.tracker.create_ticket("Bug 2", "Second bug", "med")
        self.tracker.create_ticket("Feature", "New feature", "low")
    
    def tearDown(self):
        """Clean up temporary directory."""
        if os.path.exists(self.test_dir):
            shutil.rmtree(self.test_dir)
    
    def test_list_all_tickets(self):
        """Test listing all tickets."""
        tickets = self.tracker.list_tickets()
        self.assertEqual(len(tickets), 3)
    
    def test_list_empty(self):
        """Test listing when no tickets."""
        tracker = IssueTracker(tempfile.mkdtemp())
        tickets = tracker.list_tickets()
        self.assertEqual(len(tickets), 0)
    
    def test_filter_by_priority(self):
        """Test filtering by priority."""
        high_tickets = self.tracker.list_tickets(priority="high")
        self.assertEqual(len(high_tickets), 1)
        self.assertEqual(high_tickets[0].priority, "high")
        
        med_tickets = self.tracker.list_tickets(priority="med")
        self.assertEqual(len(med_tickets), 1)
        self.assertEqual(med_tickets[0].priority, "med")
    
    def test_filter_by_status(self):
        """Test filtering by status."""
        # All should be open initially
        open_tickets = self.tracker.list_tickets(status="open")
        self.assertEqual(len(open_tickets), 3)
        
        # Close one ticket
        self.tracker.update_status(1, "closed")
        
        open_tickets = self.tracker.list_tickets(status="open")
        self.assertEqual(len(open_tickets), 2)
        
        closed_tickets = self.tracker.list_tickets(status="closed")
        self.assertEqual(len(closed_tickets), 1)
    
    def test_filter_by_status_and_priority(self):
        """Test filtering by both status and priority."""
        # Update status of high priority ticket
        self.tracker.update_status(1, "in_progress")
        
        # Filter by both
        tickets = self.tracker.list_tickets(status="in_progress", priority="high")
        self.assertEqual(len(tickets), 1)
        self.assertEqual(tickets[0].id, 1)
    
    def test_list_tickets_sorted(self):
        """Test that tickets are listed in order."""
        tickets = self.tracker.list_tickets()
        ids = [t.id for t in tickets]
        self.assertEqual(ids, [1, 2, 3])


class TestIssueTrackerStatusUpdate(unittest.TestCase):
    """Test status update functionality."""
    
    def setUp(self):
        """Create temporary directory and tracker."""
        self.test_dir = tempfile.mkdtemp()
        self.tracker = IssueTracker(self.test_dir)
        self.ticket_id = self.tracker.create_ticket("Test", "Desc", "high")
    
    def tearDown(self):
        """Clean up temporary directory."""
        if os.path.exists(self.test_dir):
            shutil.rmtree(self.test_dir)
    
    def test_update_status(self):
        """Test updating ticket status."""
        self.tracker.update_status(self.ticket_id, "in_progress")
        ticket = self.tracker.get_ticket(self.ticket_id)
        self.assertEqual(ticket.status, "in_progress")
    
    def test_update_status_all_valid_statuses(self):
        """Test all valid status values."""
        for status in ['open', 'in_progress', 'closed', 'blocked']:
            self.tracker.update_status(self.ticket_id, status)
            ticket = self.tracker.get_ticket(self.ticket_id)
            self.assertEqual(ticket.status, status)
    
    def test_update_status_invalid(self):
        """Test that invalid status raises error."""
        with self.assertRaises(ValueError) as ctx:
            self.tracker.update_status(self.ticket_id, "invalid")
        
        self.assertIn('Invalid status', str(ctx.exception))
    
    def test_update_status_nonexistent_ticket(self):
        """Test updating non-existent ticket raises error."""
        with self.assertRaises(ValueError) as ctx:
            self.tracker.update_status(999, "closed")
        
        self.assertIn('not found', str(ctx.exception))
    
    def test_update_status_updates_timestamp(self):
        """Test that status update changes updated timestamp."""
        ticket_before = self.tracker.get_ticket(self.ticket_id)
        updated_before = ticket_before.updated
        
        # Sleep to ensure timestamp changes (1 second resolution)
        import time
        time.sleep(1.1)
        
        self.tracker.update_status(self.ticket_id, "closed")
        
        ticket_after = self.tracker.get_ticket(self.ticket_id)
        updated_after = ticket_after.updated
        
        self.assertNotEqual(updated_before, updated_after)
    
    def test_close_ticket(self):
        """Test close_ticket convenience method."""
        self.tracker.close_ticket(self.ticket_id)
        ticket = self.tracker.get_ticket(self.ticket_id)
        self.assertEqual(ticket.status, "closed")


class TestIssueTrackerComments(unittest.TestCase):
    """Test comment functionality."""
    
    def setUp(self):
        """Create temporary directory and tracker."""
        self.test_dir = tempfile.mkdtemp()
        self.tracker = IssueTracker(self.test_dir)
        self.ticket_id = self.tracker.create_ticket("Test", "Desc", "high")
    
    def tearDown(self):
        """Clean up temporary directory."""
        if os.path.exists(self.test_dir):
            shutil.rmtree(self.test_dir)
    
    def test_add_comment(self):
        """Test adding a comment."""
        self.tracker.add_comment(self.ticket_id, "This is a comment")
        ticket = self.tracker.get_ticket(self.ticket_id)
        
        self.assertEqual(len(ticket.comments), 1)
        self.assertEqual(ticket.comments[0]['text'], "This is a comment")
    
    def test_add_multiple_comments(self):
        """Test adding multiple comments."""
        self.tracker.add_comment(self.ticket_id, "First comment")
        self.tracker.add_comment(self.ticket_id, "Second comment")
        self.tracker.add_comment(self.ticket_id, "Third comment")
        
        ticket = self.tracker.get_ticket(self.ticket_id)
        self.assertEqual(len(ticket.comments), 3)
    
    def test_comment_has_timestamp(self):
        """Test that comment has timestamp."""
        self.tracker.add_comment(self.ticket_id, "Test comment")
        ticket = self.tracker.get_ticket(self.ticket_id)
        
        comment = ticket.comments[0]
        self.assertIn('timestamp', comment)
        self.assertIsNotNone(comment['timestamp'])
        self.assertIn('T', comment['timestamp'])
    
    def test_comment_updates_ticket_timestamp(self):
        """Test that adding comment updates ticket timestamp."""
        ticket_before = self.tracker.get_ticket(self.ticket_id)
        updated_before = ticket_before.updated
        
        # Sleep to ensure timestamp changes (1 second resolution)
        import time
        time.sleep(1.1)
        
        self.tracker.add_comment(self.ticket_id, "Comment")
        
        ticket_after = self.tracker.get_ticket(self.ticket_id)
        updated_after = ticket_after.updated
        
        self.assertNotEqual(updated_before, updated_after)
    
    def test_add_comment_nonexistent_ticket(self):
        """Test adding comment to non-existent ticket."""
        with self.assertRaises(ValueError) as ctx:
            self.tracker.add_comment(999, "Comment")
        
        self.assertIn('not found', str(ctx.exception))
    
    def test_comments_persist(self):
        """Test that comments are saved to file."""
        self.tracker.add_comment(self.ticket_id, "Persistent comment")
        
        # Create new tracker instance
        tracker2 = IssueTracker(self.test_dir)
        ticket = tracker2.get_ticket(self.ticket_id)
        
        self.assertEqual(len(ticket.comments), 1)
        self.assertEqual(ticket.comments[0]['text'], "Persistent comment")


class TestIssueTrackerSearch(unittest.TestCase):
    """Test search functionality."""
    
    def setUp(self):
        """Create temporary directory and sample tickets."""
        self.test_dir = tempfile.mkdtemp()
        self.tracker = IssueTracker(self.test_dir)
        
        # Create sample tickets
        self.tracker.create_ticket("Bug in parser", "The parser fails on brackets", "high")
        self.tracker.create_ticket("Feature request", "Add new parser mode", "med")
        self.tracker.create_ticket("Documentation", "Update docs for database", "low")
    
    def tearDown(self):
        """Clean up temporary directory."""
        if os.path.exists(self.test_dir):
            shutil.rmtree(self.test_dir)
    
    def test_search_by_subject(self):
        """Test searching in subject."""
        results = self.tracker.search("parser")
        self.assertEqual(len(results), 2)
    
    def test_search_by_description(self):
        """Test searching in description."""
        results = self.tracker.search("brackets")
        self.assertEqual(len(results), 1)
        self.assertEqual(results[0].id, 1)
    
    def test_search_case_insensitive(self):
        """Test that search is case insensitive."""
        results = self.tracker.search("PARSER")
        self.assertEqual(len(results), 2)
    
    def test_search_no_results(self):
        """Test search with no results."""
        results = self.tracker.search("nonexistent")
        self.assertEqual(len(results), 0)
    
    def test_search_with_status_filter(self):
        """Test search with status filter."""
        # Close one ticket
        self.tracker.update_status(1, "closed")
        
        # Search only open tickets
        results = self.tracker.search("parser", status="open")
        self.assertEqual(len(results), 1)
        self.assertEqual(results[0].id, 2)
    
    def test_search_in_comments(self):
        """Test that search includes comments."""
        self.tracker.add_comment(1, "This comment mentions database")
        
        results = self.tracker.search("database")
        self.assertEqual(len(results), 2)  # Found in ticket 1 comment and ticket 3 description


class TestIssueTrackerPersistence(unittest.TestCase):
    """Test data persistence across tracker instances."""
    
    def setUp(self):
        """Create temporary directory."""
        self.test_dir = tempfile.mkdtemp()
    
    def tearDown(self):
        """Clean up temporary directory."""
        if os.path.exists(self.test_dir):
            shutil.rmtree(self.test_dir)
    
    def test_next_id_persists(self):
        """Test that next ID persists across instances."""
        tracker1 = IssueTracker(self.test_dir)
        tracker1.create_ticket("First", "Desc", "high")
        tracker1.create_ticket("Second", "Desc", "med")
        
        # Create new instance
        tracker2 = IssueTracker(self.test_dir)
        ticket_id = tracker2.create_ticket("Third", "Desc", "low")
        
        self.assertEqual(ticket_id, 3)
    
    def test_tickets_persist(self):
        """Test that tickets persist across instances."""
        tracker1 = IssueTracker(self.test_dir)
        id1 = tracker1.create_ticket("Test", "Description", "high")
        
        # Create new instance
        tracker2 = IssueTracker(self.test_dir)
        ticket = tracker2.get_ticket(id1)
        
        self.assertIsNotNone(ticket)
        self.assertEqual(ticket.subject, "Test")
        self.assertEqual(ticket.description, "Description")
    
    def test_status_updates_persist(self):
        """Test that status updates persist."""
        tracker1 = IssueTracker(self.test_dir)
        ticket_id = tracker1.create_ticket("Test", "Desc", "high")
        tracker1.update_status(ticket_id, "in_progress")
        
        tracker2 = IssueTracker(self.test_dir)
        ticket = tracker2.get_ticket(ticket_id)
        
        self.assertEqual(ticket.status, "in_progress")
    
    def test_comments_persist(self):
        """Test that comments persist."""
        tracker1 = IssueTracker(self.test_dir)
        ticket_id = tracker1.create_ticket("Test", "Desc", "high")
        tracker1.add_comment(ticket_id, "First comment")
        
        tracker2 = IssueTracker(self.test_dir)
        ticket = tracker2.get_ticket(ticket_id)
        
        self.assertEqual(len(ticket.comments), 1)
        self.assertEqual(ticket.comments[0]['text'], "First comment")


if __name__ == '__main__':
    unittest.main()
