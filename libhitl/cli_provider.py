"""CLI HITL provider with hashtag-based reply tracking."""

import time
from typing import List, Dict, Any, Optional
from dataclasses import dataclass, field

from .base import LibHITL, Answer

try:
    from termcolor import colored
except ImportError:
    # Fallback if termcolor not available
    def colored(text, color=None, on_color=None, attrs=None):
        return text


@dataclass
class PendingQuestion:
    """Pending HITL question."""
    request_id: str
    tag: str
    question: str
    mode: str  # 'workflow' or 'llm'
    valid_responses: List[str] = field(default_factory=list)
    submitted_at: float = field(default_factory=time.time)


class CLIProvider(LibHITL):
    """Command-line HITL provider with reply tracking."""
    
    def __init__(self, config: Dict[str, Any]):
        """Initialize CLI provider.
        
        Args:
            config: Configuration dict with:
                - colors: Enable colored output (default: True)
        """
        self.pending_questions: Dict[str, PendingQuestion] = {}
        self.answers: Dict[str, Answer] = {}
        self.use_colors = config.get('colors', True)
    
    def ask_workflow(self, request_id: str, question: str, 
                     valid_responses: List[str], **kwargs):
        """Display workflow question with hashtag ID."""
        # Generate short hashtag
        tag = self._generate_tag(request_id)
        
        # Store pending question
        self.pending_questions[request_id] = PendingQuestion(
            request_id=request_id,
            tag=tag,
            question=question,
            mode='workflow',
            valid_responses=valid_responses,
            submitted_at=time.time()
        )
        
        # Display to user
        self._display_workflow_question(tag, question, valid_responses)
    
    def ask_llm(self, request_id: str, question: str, **kwargs):
        """Display LLM question with hashtag ID."""
        tag = self._generate_tag(request_id)
        
        self.pending_questions[request_id] = PendingQuestion(
            request_id=request_id,
            tag=tag,
            question=question,
            mode='llm',
            submitted_at=time.time()
        )
        
        self._display_llm_question(tag, question)
    
    def check_answer(self, request_id: str) -> Optional[Answer]:
        """Check if answer available (non-blocking).
        
        Raises:
            KeyError: If request_id was never asked (e.g., restored from checkpoint)
        """
        # If question was never asked in this session, raise KeyError
        if request_id not in self.pending_questions and request_id not in self.answers:
            raise KeyError(f"Question {request_id} was never asked in this session")
        
        return self.answers.get(request_id)
    
    def get_answer(self, request_id: str) -> Answer:
        """Get answer (blocking on stdin input).
        
        Args:
            request_id: Request to get answer for
            
        Returns:
            Answer from user input
            
        Raises:
            KeyboardInterrupt: If user wants to exit (Ctrl+C)
        """
        pending = self.pending_questions.get(request_id)
        if not pending:
            return None
        
        # Display the question if not already shown recently
        print()
        if self.use_colors:
            print(colored(f"Waiting for answer to #{pending.tag}...", 'yellow'))
        else:
            print(f"Waiting for answer to #{pending.tag}...")
        print()
        
        try:
            # Block on input
            response = input(f"Your response [{', '.join(pending.valid_responses) if pending.mode == 'workflow' else 'any text'}]: ").strip()
            
            # Strip tag if user included it (e.g., "#ABC123 answer" -> "answer")
            response = self._strip_tag(response)
            
            # Store answer
            answer = Answer(
                request_id=request_id,
                value=response,
                timestamp=time.time(),
                provider='cli'
            )
            
            # Remove from pending
            del self.pending_questions[request_id]
            
            return answer
            
        except KeyboardInterrupt:
            # User wants to exit - re-raise so pipeline can save state
            if self.use_colors:
                print(colored("\n\nKeyboardInterrupt: Saving state and exiting...", 'yellow'))
            else:
                print("\n\nKeyboardInterrupt: Saving state and exiting...")
            raise
    
    def reject_answer(self, request_id: str, reason: str):
        """Reject answer and re-ask."""
        if request_id in self.answers:
            del self.answers[request_id]
        
        # Get original question
        pending = self.pending_questions.get(request_id)
        if pending:
            print()
            if self.use_colors:
                print(colored(f"INVALID RESPONSE #{pending.tag}", 'red', attrs=['bold']))
                print(colored(f"Reason: {reason}", 'red'))
            else:
                print(f"INVALID RESPONSE #{pending.tag}")
                print(f"Reason: {reason}")
            print()
            # Re-display question
            self.re_ask(request_id)
    
    def list_pending(self) -> List[str]:
        """List all pending questions."""
        return list(self.pending_questions.keys())
    
    def re_ask(self, request_id: str):
        """Re-display a question."""
        pending = self.pending_questions.get(request_id)
        if not pending:
            return
        
        if pending.mode == 'workflow':
            self._display_workflow_question(
                pending.tag, 
                pending.question, 
                pending.valid_responses
            )
        else:
            self._display_llm_question(pending.tag, pending.question)
    
    def _generate_tag(self, request_id: str) -> str:
        """Generate short memorable tag from request ID."""
        # Use last 6 chars of request_id
        return request_id[-6:].upper()
    
    def _strip_tag(self, response: str) -> str:
        """Strip tag from response if user included it.
        
        Args:
            response: User's response, possibly with #TAG prefix
            
        Returns:
            Response with tag removed
        """
        import re
        # Match #TAG at start (6 uppercase alphanumeric chars)
        match = re.match(r'^#[A-Z0-9]{6}\s+', response)
        if match:
            return response[match.end():].strip()
        return response
    
    def _display_workflow_question(self, tag: str, question: str, 
                                   valid_responses: List[str]):
        """Display workflow question with colored output."""
        print()
        if self.use_colors:
            print(colored(f"{'='*60}", 'cyan'))
            print(colored(f"HUMAN INPUT REQUIRED #{tag}", 'yellow', attrs=['bold']))
            print(colored(f"{'='*60}", 'cyan'))
            print()
            print(colored("Question:", 'white', attrs=['bold']))
            print(f"  {question}")
            print()
            print(colored("Valid responses:", 'white', attrs=['bold']))
            for i, response in enumerate(valid_responses, 1):
                print(f"  [{i}] {response}")
            print()
            print(colored(f"To respond: hitl-reply #{tag} <your response>", 'green'))
            print(colored(f"To list all: hitl-list", 'green'))
        else:
            print("="*60)
            print(f"HUMAN INPUT REQUIRED #{tag}")
            print("="*60)
            print()
            print("Question:")
            print(f"  {question}")
            print()
            print("Valid responses:")
            for i, response in enumerate(valid_responses, 1):
                print(f"  [{i}] {response}")
            print()
            print(f"To respond: hitl-reply #{tag} <your response>")
            print(f"To list all: hitl-list")
        print()
    
    def _display_llm_question(self, tag: str, question: str):
        """Display LLM question with colored output."""
        print()
        if self.use_colors:
            print(colored(f"{'='*60}", 'cyan'))
            print(colored(f"HUMAN INPUT REQUIRED #{tag}", 'yellow', attrs=['bold']))
            print(colored(f"{'='*60}", 'cyan'))
            print()
            print(colored("Question:", 'white', attrs=['bold']))
            print(f"  {question}")
            print()
            print(colored("(Any response accepted)", 'white', attrs=['dim']))
            print()
            print(colored(f"To respond: hitl-reply #{tag} <your response>", 'green'))
            print(colored(f"To list all: hitl-list", 'green'))
        else:
            print("="*60)
            print(f"HUMAN INPUT REQUIRED #{tag}")
            print("="*60)
            print()
            print("Question:")
            print(f"  {question}")
            print()
            print("(Any response accepted)")
            print()
            print(f"To respond: hitl-reply #{tag} <your response>")
            print(f"To list all: hitl-list")
        print()
    
    def process_cli_command(self, command: str) -> bool:
        """Process HITL CLI commands.
        
        Args:
            command: Command string
            
        Returns:
            True if command was handled, False otherwise
        """
        if command.startswith("hitl-reply "):
            return self._handle_reply(command)
        elif command == "hitl-list":
            return self._handle_list()
        elif command.startswith("hitl-show "):
            return self._handle_show(command)
        return False
    
    def _handle_reply(self, command: str) -> bool:
        """Handle hitl-reply #TAG response"""
        # Parse: hitl-reply #ABC123 rest of answer
        parts = command.split(None, 2)
        if len(parts) < 3:
            msg = "Usage: hitl-reply #TAG <your answer>"
            if self.use_colors:
                print(colored(msg, 'red'))
            else:
                print(msg)
            return True
        
        tag = parts[1].lstrip('#')
        response = parts[2]
        
        # Find request by tag
        request_id = None
        for rid, pending in self.pending_questions.items():
            if pending.tag == tag:
                request_id = rid
                break
        
        if not request_id:
            msg = f"No pending question with tag #{tag}"
            if self.use_colors:
                print(colored(msg, 'red'))
            else:
                print(msg)
            return True
        
        # Store answer
        self.answers[request_id] = Answer(
            request_id=request_id,
            value=response,
            timestamp=time.time(),
            provider='cli'
        )
        
        # Remove from pending
        del self.pending_questions[request_id]
        
        msg = f"✓ Answer recorded for #{tag}"
        if self.use_colors:
            print(colored(msg, 'green'))
        else:
            print(msg)
        return True
    
    def _handle_list(self) -> bool:
        """Handle hitl-list command."""
        if not self.pending_questions:
            msg = "No pending questions."
            if self.use_colors:
                print(colored(msg, 'yellow'))
            else:
                print(msg)
            return True
        
        print()
        if self.use_colors:
            print(colored("PENDING QUESTIONS:", 'cyan', attrs=['bold']))
        else:
            print("PENDING QUESTIONS:")
        print()
        
        for request_id, pending in self.pending_questions.items():
            age = time.time() - pending.submitted_at
            if self.use_colors:
                print(colored(f"  #{pending.tag}", 'yellow', attrs=['bold']))
            else:
                print(f"  #{pending.tag}")
            print(f"    Mode: {pending.mode}")
            print(f"    Age: {age:.0f}s")
            print(f"    Question: {pending.question[:60]}...")
            if pending.mode == 'workflow':
                print(f"    Valid: {', '.join(pending.valid_responses)}")
            print()
        
        msg = f"Total: {len(self.pending_questions)} pending"
        if self.use_colors:
            print(colored(msg, 'cyan'))
        else:
            print(msg)
        print()
        return True
    
    def _handle_show(self, command: str) -> bool:
        """Handle hitl-show #TAG command."""
        parts = command.split(None, 1)
        if len(parts) < 2:
            msg = "Usage: hitl-show #TAG"
            if self.use_colors:
                print(colored(msg, 'red'))
            else:
                print(msg)
            return True
        
        tag = parts[1].lstrip('#')
        
        # Find and re-display
        for request_id, pending in self.pending_questions.items():
            if pending.tag == tag:
                self.re_ask(request_id)
                return True
        
        msg = f"No pending question with tag #{tag}"
        if self.use_colors:
            print(colored(msg, 'red'))
        else:
            print(msg)
        return True
