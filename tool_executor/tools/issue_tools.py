"""Issue tracker tools - wrapper around Phase 4."""

import os
import sys
from typing import Dict, Any
from ..base import BaseTool

# Add project root to path for imports
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))))

from project.issue_tracker import IssueTracker


class CreateIssue(BaseTool):
    """Create new issue ticket.
    
    Parameters:
    - subject (string, required): Issue title
    - description (string, required): Issue description
    - priority (string, optional): high/med/low (default: med)
    
    Returns: Created ticket ID
    """
    
    name = "create_issue"
    
    def __call__(self, params: Dict[str, Any]) -> Dict[str, Any]:
        try:
            subject = params.get("subject")
            description = params.get("description")
            priority = params.get("priority", "med")
            
            if not subject or not description:
                return {"success": False, "output": "Missing required parameters: subject, description"}
            
            tracker = IssueTracker(self.cwd)
            ticket_id = tracker.create_ticket(subject, description, priority)
            
            return {"success": True, "output": f"Created issue #{ticket_id:04d}: {subject}"}
            
        except ValueError as e:
            return {"success": False, "output": str(e)}
        except Exception as e:
            return {"success": False, "output": f"Error creating issue: {str(e)}"}


class ListIssues(BaseTool):
    """List issue tickets.
    
    Parameters:
    - status (string, optional): Filter by status (open/in_progress/closed/blocked)
    - priority (string, optional): Filter by priority (high/med/low)
    
    Returns: List of issues
    """
    
    name = "list_issues"
    
    def __call__(self, params: Dict[str, Any]) -> Dict[str, Any]:
        try:
            status = params.get("status")
            priority = params.get("priority")
            
            tracker = IssueTracker(self.cwd)
            tickets = tracker.list_tickets(status=status, priority=priority)
            
            if not tickets:
                return {"success": True, "output": "(no issues found)"}
            
            output = '\n'.join(str(t) for t in tickets)
            return {"success": True, "output": output}
            
        except Exception as e:
            return {"success": False, "output": f"Error listing issues: {str(e)}"}


class GetIssue(BaseTool):
    """Get issue ticket details.
    
    Parameters:
    - id (integer, required): Issue ticket ID
    
    Returns: Issue details
    """
    
    name = "get_issue"
    
    def __call__(self, params: Dict[str, Any]) -> Dict[str, Any]:
        try:
            ticket_id = params.get("id")
            
            if ticket_id is None:
                return {"success": False, "output": "Missing required parameter: id"}
            
            tracker = IssueTracker(self.cwd)
            ticket = tracker.get_ticket(int(ticket_id))
            
            if not ticket:
                return {"success": False, "output": f"Issue #{ticket_id} not found"}
            
            output = f"""Issue #{ticket.id:04d}: {ticket.subject}
Priority: {ticket.priority}
Status: {ticket.status}
Created: {ticket.created}
Updated: {ticket.updated}

Description:
{ticket.description}

Comments: {len(ticket.comments)}"""
            
            for i, comment in enumerate(ticket.comments, 1):
                output += f"\n\n[{comment['timestamp']}]\n{comment['text']}"
            
            return {"success": True, "output": output}
            
        except Exception as e:
            return {"success": False, "output": f"Error getting issue: {str(e)}"}


class UpdateIssueStatus(BaseTool):
    """Update issue status.
    
    Parameters:
    - id (integer, required): Issue ticket ID
    - status (string, required): New status (open/in_progress/closed/blocked)
    
    Returns: Success confirmation
    """
    
    name = "update_issue_status"
    
    def __call__(self, params: Dict[str, Any]) -> Dict[str, Any]:
        try:
            ticket_id = params.get("id")
            status = params.get("status")
            
            if ticket_id is None or not status:
                return {"success": False, "output": "Missing required parameters: id, status"}
            
            tracker = IssueTracker(self.cwd)
            tracker.update_status(int(ticket_id), status)
            
            return {"success": True, "output": f"Updated issue #{ticket_id} status to '{status}'"}
            
        except ValueError as e:
            return {"success": False, "output": str(e)}
        except Exception as e:
            return {"success": False, "output": f"Error updating issue: {str(e)}"}


class CommentIssue(BaseTool):
    """Add comment to issue.
    
    Parameters:
    - id (integer, required): Issue ticket ID
    - comment (string, required): Comment text
    
    Returns: Success confirmation
    """
    
    name = "comment_issue"
    
    def __call__(self, params: Dict[str, Any]) -> Dict[str, Any]:
        try:
            ticket_id = params.get("id")
            comment = params.get("comment")
            
            if ticket_id is None or not comment:
                return {"success": False, "output": "Missing required parameters: id, comment"}
            
            tracker = IssueTracker(self.cwd)
            tracker.add_comment(int(ticket_id), comment)
            
            return {"success": True, "output": f"Added comment to issue #{ticket_id}"}
            
        except ValueError as e:
            return {"success": False, "output": str(e)}
        except Exception as e:
            return {"success": False, "output": f"Error adding comment: {str(e)}"}


class SearchIssues(BaseTool):
    """Search issue tickets.
    
    Parameters:
    - query (string, required): Search text
    - status (string, optional): Filter by status
    
    Returns: Matching issues
    """
    
    name = "search_issues"
    
    def __call__(self, params: Dict[str, Any]) -> Dict[str, Any]:
        try:
            query = params.get("query")
            status = params.get("status")
            
            if not query:
                return {"success": False, "output": "Missing required parameter: query"}
            
            tracker = IssueTracker(self.cwd)
            tickets = tracker.search(query, status=status)
            
            if not tickets:
                return {"success": True, "output": "(no matches)"}
            
            output = '\n'.join(str(t) for t in tickets)
            return {"success": True, "output": output}
            
        except Exception as e:
            return {"success": False, "output": f"Error searching issues: {str(e)}"}
