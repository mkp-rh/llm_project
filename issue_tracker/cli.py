#!/usr/bin/env python3
"""Command-line interface for issue tracker."""

import sys
import os
import argparse

# Add project root to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from project.issue_tracker import IssueTracker


def cmd_create(args):
    """Create a new ticket."""
    tracker = IssueTracker(args.dir)
    
    if args.interactive:
        ticket_id = tracker.create_ticket_interactive()
        if ticket_id:
            print(f"Created ticket {ticket_id:04d}")
        else:
            print("Ticket creation cancelled (no changes)")
    else:
        if not args.subject:
            print("Error: --subject required for non-interactive creation", file=sys.stderr)
            sys.exit(1)
        
        description = args.description or ""
        priority = args.priority or "med"
        
        ticket_id = tracker.create_ticket(args.subject, description, priority)
        print(f"Created ticket {ticket_id:04d}")


def cmd_list(args):
    """List tickets."""
    tracker = IssueTracker(args.dir)
    
    tickets = tracker.list_tickets(status=args.status, priority=args.priority)
    
    if not tickets:
        print("No tickets found")
        return
    
    for ticket in tickets:
        print(ticket)


def cmd_show(args):
    """Show a ticket."""
    tracker = IssueTracker(args.dir)
    
    ticket = tracker.get_ticket(args.id)
    if not ticket:
        print(f"Ticket {args.id:04d} not found", file=sys.stderr)
        sys.exit(1)
    
    print(f"Ticket #{ticket.id:04d}: {ticket.subject}")
    print(f"Priority: {ticket.priority}")
    print(f"Status: {ticket.status}")
    print(f"Created: {ticket.created}")
    print(f"Updated: {ticket.updated}")
    print()
    print("Description:")
    print(ticket.description)
    
    if ticket.comments:
        print()
        print("Comments:")
        for comment in ticket.comments:
            print(f"\n[{comment['timestamp']}]")
            print(comment['text'])


def cmd_status(args):
    """Update ticket status."""
    tracker = IssueTracker(args.dir)
    
    try:
        tracker.update_status(args.id, args.status)
        print(f"Updated ticket {args.id:04d} status to '{args.status}'")
    except ValueError as e:
        print(f"Error: {e}", file=sys.stderr)
        sys.exit(1)


def cmd_close(args):
    """Close a ticket."""
    tracker = IssueTracker(args.dir)
    
    try:
        tracker.close_ticket(args.id)
        print(f"Closed ticket {args.id:04d}")
    except ValueError as e:
        print(f"Error: {e}", file=sys.stderr)
        sys.exit(1)


def cmd_comment(args):
    """Add a comment to a ticket."""
    tracker = IssueTracker(args.dir)
    
    try:
        tracker.add_comment(args.id, args.comment)
        print(f"Added comment to ticket {args.id:04d}")
    except ValueError as e:
        print(f"Error: {e}", file=sys.stderr)
        sys.exit(1)


def cmd_search(args):
    """Search tickets."""
    tracker = IssueTracker(args.dir)
    
    tickets = tracker.search(args.query, status=args.status)
    
    if not tickets:
        print("No tickets found")
        return
    
    for ticket in tickets:
        print(ticket)


def main():
    """Main CLI entry point."""
    parser = argparse.ArgumentParser(
        description='File-based markdown issue tracker',
        prog='issue'
    )
    
    parser.add_argument(
        '--dir',
        default=os.getcwd(),
        help='Project directory (default: current directory)'
    )
    
    subparsers = parser.add_subparsers(dest='command', help='Commands')
    
    # Create command
    create_parser = subparsers.add_parser('create', help='Create a new ticket')
    create_parser.add_argument('-i', '--interactive', action='store_true',
                              help='Open editor to create ticket')
    create_parser.add_argument('-s', '--subject', help='Ticket subject')
    create_parser.add_argument('-d', '--description', help='Ticket description')
    create_parser.add_argument('-p', '--priority', choices=['high', 'med', 'low'],
                              help='Ticket priority')
    create_parser.set_defaults(func=cmd_create)
    
    # List command
    list_parser = subparsers.add_parser('list', help='List tickets')
    list_parser.add_argument('--status', choices=['open', 'in_progress', 'closed', 'blocked'],
                            help='Filter by status')
    list_parser.add_argument('--priority', choices=['high', 'med', 'low'],
                            help='Filter by priority')
    list_parser.set_defaults(func=cmd_list)
    
    # Show command
    show_parser = subparsers.add_parser('show', help='Show ticket details')
    show_parser.add_argument('id', type=int, help='Ticket ID')
    show_parser.set_defaults(func=cmd_show)
    
    # Status command
    status_parser = subparsers.add_parser('status', help='Update ticket status')
    status_parser.add_argument('id', type=int, help='Ticket ID')
    status_parser.add_argument('status', choices=['open', 'in_progress', 'closed', 'blocked'],
                              help='New status')
    status_parser.set_defaults(func=cmd_status)
    
    # Close command
    close_parser = subparsers.add_parser('close', help='Close a ticket')
    close_parser.add_argument('id', type=int, help='Ticket ID')
    close_parser.set_defaults(func=cmd_close)
    
    # Comment command
    comment_parser = subparsers.add_parser('comment', help='Add comment to ticket')
    comment_parser.add_argument('id', type=int, help='Ticket ID')
    comment_parser.add_argument('comment', help='Comment text')
    comment_parser.set_defaults(func=cmd_comment)
    
    # Search command
    search_parser = subparsers.add_parser('search', help='Search tickets')
    search_parser.add_argument('query', help='Search query')
    search_parser.add_argument('--status', choices=['open', 'in_progress', 'closed', 'blocked'],
                              help='Filter by status')
    search_parser.set_defaults(func=cmd_search)
    
    args = parser.parse_args()
    
    if not args.command:
        parser.print_help()
        sys.exit(1)
    
    args.func(args)


if __name__ == '__main__':
    main()
