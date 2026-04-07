"""Core issue tracker implementation."""

import os
import re
import subprocess
import tempfile
from datetime import datetime
from dataclasses import dataclass
from typing import List, Optional, Dict, Any


@dataclass
class Ticket:
    """Represents an issue ticket."""
    id: int
    subject: str
    priority: str
    status: str
    created: str
    updated: str
    description: str
    comments: List[Dict[str, str]]
    
    def __str__(self):
        """String representation for list output."""
        return f"{self.id:04d}: [{self.priority:4s}] [{self.status:11s}] {self.subject}"


class IssueTracker:
    """File-based markdown issue tracker.
    
    Stores issues as numbered markdown files with YAML front matter.
    
    Example:
        >>> tracker = IssueTracker("/path/to/project")
        >>> ticket_id = tracker.create_ticket("Fix bug", "Description", "high")
        >>> tickets = tracker.list_tickets(status="open")
    """
    
    VALID_PRIORITIES = ['high', 'med', 'low']
    VALID_STATUSES = ['open', 'in_progress', 'closed', 'blocked']
    
    def __init__(self, base_path: str):
        """Initialize issue tracker.
        
        Args:
            base_path: Base directory for the project (issues/ will be created here)
        """
        self.base_path = os.path.abspath(base_path)
        self.issues_dir = os.path.join(self.base_path, 'issues')
        self.next_id_file = os.path.join(self.issues_dir, '.next_id')
        
        # Create issues directory if it doesn't exist
        if not os.path.exists(self.issues_dir):
            os.makedirs(self.issues_dir)
            self._write_next_id(1)
    
    def _get_next_id(self) -> int:
        """Get next available ticket ID and increment atomically."""
        # Read current ID
        if os.path.exists(self.next_id_file):
            with open(self.next_id_file, 'r') as f:
                current_id = int(f.read().strip())
        else:
            current_id = 1
        
        # Write next ID
        next_id = current_id + 1
        self._write_next_id(next_id)
        
        return current_id
    
    def _write_next_id(self, next_id: int):
        """Write next ID to file."""
        with open(self.next_id_file, 'w') as f:
            f.write(str(next_id))
    
    def _get_ticket_path(self, ticket_id: int) -> str:
        """Get file path for a ticket."""
        return os.path.join(self.issues_dir, f"{ticket_id:04d}.md")
    
    def _parse_ticket(self, ticket_path: str) -> Optional[Ticket]:
        """Parse a ticket file."""
        if not os.path.exists(ticket_path):
            return None
        
        with open(ticket_path, 'r') as f:
            content = f.read()
        
        # Parse YAML front matter
        match = re.match(r'^---\n(.*?)\n---\n(.*)$', content, re.DOTALL)
        if not match:
            return None
        
        yaml_content = match.group(1)
        body = match.group(2)
        
        # Parse YAML fields
        metadata = {}
        for line in yaml_content.split('\n'):
            if ':' in line:
                key, value = line.split(':', 1)
                metadata[key.strip()] = value.strip()
        
        # Parse body
        description = ""
        comments = []
        
        # Split by ## headers
        sections = re.split(r'^## ', body, flags=re.MULTILINE)
        
        for section in sections:
            if not section.strip():
                continue
            
            if section.startswith('Description'):
                desc_content = section[len('Description'):].strip()
                # Extract content before Discussion section
                if '## Discussion' in desc_content:
                    description = desc_content.split('## Discussion')[0].strip()
                else:
                    description = desc_content
            elif section.startswith('Discussion'):
                # Parse comments
                disc_content = section[len('Discussion'):].strip()
                comment_pattern = r'^### (.+?)\n(.+?)(?=^###|\Z)'
                for match in re.finditer(comment_pattern, disc_content, re.MULTILINE | re.DOTALL):
                    timestamp = match.group(1).strip()
                    text = match.group(2).strip()
                    comments.append({'timestamp': timestamp, 'text': text})
        
        return Ticket(
            id=int(metadata.get('id', 0)),
            subject=metadata.get('subject', ''),
            priority=metadata.get('priority', 'med'),
            status=metadata.get('status', 'open'),
            created=metadata.get('created', ''),
            updated=metadata.get('updated', ''),
            description=description,
            comments=comments
        )
    
    def _write_ticket(self, ticket: Ticket):
        """Write ticket to file."""
        ticket_path = self._get_ticket_path(ticket.id)
        
        # Build content
        content = f"""---
id: {ticket.id}
subject: {ticket.subject}
priority: {ticket.priority}
status: {ticket.status}
created: {ticket.created}
updated: {ticket.updated}
---

## Description

{ticket.description}

## Discussion

"""
        
        # Add comments
        for comment in ticket.comments:
            content += f"### {comment['timestamp']}\n{comment['text']}\n\n"
        
        # Write atomically (write to temp, then rename)
        temp_path = ticket_path + '.tmp'
        with open(temp_path, 'w') as f:
            f.write(content)
        os.rename(temp_path, ticket_path)
    
    def _get_timestamp(self) -> str:
        """Get current timestamp in ISO format."""
        return datetime.utcnow().strftime('%Y-%m-%dT%H:%M:%SZ')
    
    def create_ticket(self, subject: str, description: str, priority: str = 'med') -> int:
        """Create a new ticket programmatically.
        
        Args:
            subject: Ticket subject/title
            description: Ticket description
            priority: Priority (high, med, low)
            
        Returns:
            Ticket ID
            
        Raises:
            ValueError: If priority is invalid
        """
        if priority not in self.VALID_PRIORITIES:
            raise ValueError(f"Invalid priority: {priority}. Must be one of {self.VALID_PRIORITIES}")
        
        ticket_id = self._get_next_id()
        timestamp = self._get_timestamp()
        
        ticket = Ticket(
            id=ticket_id,
            subject=subject,
            priority=priority,
            status='open',
            created=timestamp,
            updated=timestamp,
            description=description,
            comments=[]
        )
        
        self._write_ticket(ticket)
        return ticket_id
    
    def create_ticket_interactive(self) -> Optional[int]:
        """Create a ticket interactively using $EDITOR.
        
        Opens editor with template. If unchanged, returns None.
        
        Returns:
            Ticket ID if created, None if cancelled
        """
        # Get editor
        editor = os.environ.get('EDITOR', 'vim')
        
        # Create template
        template = """# Subject line goes here

Priority: med
Status: open

## Description

Write your description here...
"""
        
        # Write to temp file
        with tempfile.NamedTemporaryFile(mode='w', suffix='.md', delete=False) as f:
            temp_path = f.name
            f.write(template)
        
        try:
            # Open editor
            subprocess.run([editor, temp_path])
            
            # Read result
            with open(temp_path, 'r') as f:
                content = f.read()
            
            # Check if modified
            if content.strip() == template.strip():
                return None
            
            # Parse content
            lines = content.split('\n')
            subject = lines[0].replace('#', '').strip()
            
            if not subject:
                return None
            
            priority = 'med'
            status = 'open'
            description = ""
            
            in_description = False
            for line in lines[1:]:
                if line.startswith('Priority:'):
                    priority = line.split(':', 1)[1].strip()
                elif line.startswith('Status:'):
                    status = line.split(':', 1)[1].strip()
                elif line.startswith('## Description'):
                    in_description = True
                elif in_description:
                    description += line + '\n'
            
            description = description.strip()
            
            # Create ticket
            return self.create_ticket(subject, description, priority)
            
        finally:
            # Clean up temp file
            if os.path.exists(temp_path):
                os.unlink(temp_path)
    
    def get_ticket(self, ticket_id: int) -> Optional[Ticket]:
        """Get a ticket by ID.
        
        Args:
            ticket_id: Ticket ID
            
        Returns:
            Ticket object or None if not found
        """
        ticket_path = self._get_ticket_path(ticket_id)
        return self._parse_ticket(ticket_path)
    
    def list_tickets(self, status: Optional[str] = None, priority: Optional[str] = None) -> List[Ticket]:
        """List tickets with optional filtering.
        
        Args:
            status: Filter by status (open, in_progress, closed, blocked)
            priority: Filter by priority (high, med, low)
            
        Returns:
            List of Ticket objects
        """
        tickets = []
        
        if not os.path.exists(self.issues_dir):
            return tickets
        
        # Get all ticket files
        for filename in sorted(os.listdir(self.issues_dir)):
            if not filename.endswith('.md'):
                continue
            
            ticket_path = os.path.join(self.issues_dir, filename)
            ticket = self._parse_ticket(ticket_path)
            
            if ticket is None:
                continue
            
            # Apply filters
            if status and ticket.status != status:
                continue
            
            if priority and ticket.priority != priority:
                continue
            
            tickets.append(ticket)
        
        return tickets
    
    def update_status(self, ticket_id: int, status: str):
        """Update ticket status.
        
        Args:
            ticket_id: Ticket ID
            status: New status (open, in_progress, closed, blocked)
            
        Raises:
            ValueError: If status is invalid or ticket not found
        """
        if status not in self.VALID_STATUSES:
            raise ValueError(f"Invalid status: {status}. Must be one of {self.VALID_STATUSES}")
        
        ticket = self.get_ticket(ticket_id)
        if ticket is None:
            raise ValueError(f"Ticket {ticket_id} not found")
        
        ticket.status = status
        ticket.updated = self._get_timestamp()
        self._write_ticket(ticket)
    
    def close_ticket(self, ticket_id: int):
        """Close a ticket (set status to closed).
        
        Args:
            ticket_id: Ticket ID
        """
        self.update_status(ticket_id, 'closed')
    
    def add_comment(self, ticket_id: int, comment: str):
        """Add a comment to a ticket.
        
        Args:
            ticket_id: Ticket ID
            comment: Comment text
            
        Raises:
            ValueError: If ticket not found
        """
        ticket = self.get_ticket(ticket_id)
        if ticket is None:
            raise ValueError(f"Ticket {ticket_id} not found")
        
        timestamp = self._get_timestamp()
        ticket.comments.append({
            'timestamp': timestamp,
            'text': comment
        })
        ticket.updated = timestamp
        
        self._write_ticket(ticket)
    
    def search(self, query: str, status: Optional[str] = None) -> List[Ticket]:
        """Search tickets using grep.
        
        Args:
            query: Search query (will grep through ticket files)
            status: Optional status filter
            
        Returns:
            List of matching Ticket objects
        """
        matching_tickets = []
        
        if not os.path.exists(self.issues_dir):
            return matching_tickets
        
        # Get all ticket files
        for filename in sorted(os.listdir(self.issues_dir)):
            if not filename.endswith('.md'):
                continue
            
            ticket_path = os.path.join(self.issues_dir, filename)
            
            # Read file and check if query matches
            with open(ticket_path, 'r') as f:
                content = f.read()
            
            if query.lower() in content.lower():
                ticket = self._parse_ticket(ticket_path)
                if ticket is None:
                    continue
                
                # Apply status filter if provided
                if status and ticket.status != status:
                    continue
                
                matching_tickets.append(ticket)
        
        return matching_tickets
