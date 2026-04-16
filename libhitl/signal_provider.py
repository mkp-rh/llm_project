"""Signal-based HITL provider using signal-cli."""

import time
import subprocess
import json
import threading
from typing import List, Dict, Any, Optional
from dataclasses import dataclass, field

from .base import LibHITL, Answer


@dataclass
class PendingQuestion:
    """Pending Signal question."""
    request_id: str
    tag: str
    question: str
    mode: str  # 'workflow' or 'llm'
    valid_responses: List[str] = field(default_factory=list)
    submitted_at: float = field(default_factory=time.time)


class SignalProvider(LibHITL):
    """Signal-based HITL provider using signal-cli."""
    
    def __init__(self, config: Dict[str, Any]):
        """Initialize Signal provider.
        
        Args:
            config: Configuration dict with:
                - phone_number: Your Signal phone number (e.g., '+1234567890')
                - recipient: Recipient phone number
                - signal_cli_path: Path to signal-cli (default: 'signal-cli')
                - poll_interval: Polling interval in seconds (default: 2.0)
        """
        self.phone_number = config.get('phone_number')
        self.recipient = config.get('recipient')
        self.signal_cli_path = config.get('signal_cli_path', 'signal-cli')
        self.poll_interval = config.get('poll_interval', 2.0)
        
        if not self.phone_number or not self.recipient:
            raise ValueError("Signal provider requires 'phone_number' and 'recipient' in config")
        
        # Check if signal-cli is available
        try:
            subprocess.run(
                [self.signal_cli_path, '--version'],
                capture_output=True,
                timeout=5
            )
        except (subprocess.TimeoutExpired, FileNotFoundError) as e:
            raise RuntimeError(
                f"signal-cli not found at {self.signal_cli_path}. "
                f"Install from: https://github.com/AsamK/signal-cli"
            )
        
        self.pending_questions: Dict[str, PendingQuestion] = {}
        self.answers: Dict[str, Answer] = {}
        self.running = True
        
        # Start background thread to receive messages
        self.receive_thread = threading.Thread(target=self._receive_loop, daemon=True)
        self.receive_thread.start()
    
    def ask_workflow(self, request_id: str, question: str, 
                     valid_responses: List[str], **kwargs):
        """Send workflow question to Signal with hashtag."""
        tag = self._generate_tag(request_id)
        
        # Format message with tag and valid responses
        message = (
            f"🤖 HUMAN INPUT REQUIRED #{tag}\n\n"
            f"{question}\n\n"
            f"Valid responses:\n"
        )
        for i, resp in enumerate(valid_responses, 1):
            message += f"  [{i}] {resp}\n"
        message += f"\nReply: #{tag} <your response>"
        
        # Send via signal-cli
        self._send_message(message)
        
        # Store pending question
        self.pending_questions[request_id] = PendingQuestion(
            request_id=request_id,
            tag=tag,
            question=question,
            mode='workflow',
            valid_responses=valid_responses,
            submitted_at=time.time()
        )
    
    def ask_llm(self, request_id: str, question: str, **kwargs):
        """Send LLM question to Signal with hashtag."""
        tag = self._generate_tag(request_id)
        
        # Format message with tag
        message = (
            f"🤖 HUMAN INPUT REQUIRED #{tag}\n\n"
            f"{question}\n\n"
            f"(Any response accepted)\n\n"
            f"Reply: #{tag} <your answer>"
        )
        
        # Send via signal-cli
        self._send_message(message)
        
        # Store pending question
        self.pending_questions[request_id] = PendingQuestion(
            request_id=request_id,
            tag=tag,
            question=question,
            mode='llm',
            submitted_at=time.time()
        )
    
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
        """Get answer (blocking until available).
        
        Args:
            request_id: Request to get answer for
            
        Returns:
            Answer when available
        """
        pending = self.pending_questions.get(request_id)
        if not pending:
            return None
        
        # Poll until answer arrives
        while request_id not in self.answers:
            time.sleep(self.poll_interval)
        
        return self.answers[request_id]
    
    def reject_answer(self, request_id: str, reason: str):
        """Reject answer and re-ask question."""
        if request_id in self.answers:
            del self.answers[request_id]
        
        pending = self.pending_questions.get(request_id)
        if pending:
            # Send rejection message
            self._send_message(
                f"❌ INVALID RESPONSE #{pending.tag}\n\n"
                f"Reason: {reason}"
            )
            # Re-ask the question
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
            self.ask_workflow(
                request_id,
                pending.question,
                pending.valid_responses
            )
        else:
            self.ask_llm(request_id, pending.question)
    
    def _generate_tag(self, request_id: str) -> str:
        """Generate short tag from request ID."""
        return request_id[-6:].upper()
    
    def _send_message(self, message: str):
        """Send message via signal-cli."""
        try:
            subprocess.run(
                [
                    self.signal_cli_path,
                    '-a', self.phone_number,
                    'send',
                    '-m', message,
                    self.recipient
                ],
                capture_output=True,
                text=True,
                timeout=30
            )
        except subprocess.TimeoutExpired:
            print("Warning: Signal message send timed out")
        except Exception as e:
            print(f"Error sending Signal message: {e}")
    
    def _receive_loop(self):
        """Background thread to receive Signal messages."""
        while self.running:
            try:
                # Receive messages in JSON format
                result = subprocess.run(
                    [
                        self.signal_cli_path,
                        '-a', self.phone_number,
                        'receive',
                        '--json'
                    ],
                    capture_output=True,
                    text=True,
                    timeout=10
                )
                
                if result.stdout:
                    # Parse JSON messages
                    for line in result.stdout.strip().split('\n'):
                        if not line:
                            continue
                        try:
                            msg = json.loads(line)
                            self._process_message(msg)
                        except json.JSONDecodeError:
                            continue
                
            except subprocess.TimeoutExpired:
                # Normal timeout, continue polling
                pass
            except Exception as e:
                print(f"Error in Signal receive loop: {e}")
                time.sleep(self.poll_interval)
    
    def _process_message(self, msg: Dict[str, Any]):
        """Process received Signal message."""
        # Extract message text
        envelope = msg.get('envelope', {})
        data_message = envelope.get('dataMessage', {})
        text = data_message.get('message', '').strip()
        
        if not text:
            return
        
        # Check if this is a reply to one of our questions
        # Format: "#TAG response text"
        import re
        match = re.match(r'^#([A-Z0-9]{6})\s+(.+)', text, re.DOTALL)
        if not match:
            return
        
        tag = match.group(1)
        response = match.group(2).strip()
        
        # Find request by tag
        request_id = None
        for rid, pending in self.pending_questions.items():
            if pending.tag == tag:
                request_id = rid
                break
        
        if not request_id:
            return
        
        # Store answer
        self.answers[request_id] = Answer(
            request_id=request_id,
            value=response,
            timestamp=time.time(),
            provider='signal'
        )
        
        # Remove from pending
        del self.pending_questions[request_id]
        
        # Send acknowledgment
        self._send_message(f"✅ Answer recorded for #{tag}")
    
    def shutdown(self):
        """Stop the receive loop."""
        self.running = False
        if self.receive_thread.is_alive():
            self.receive_thread.join(timeout=5)
