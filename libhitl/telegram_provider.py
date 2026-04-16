"""Telegram-based HITL provider."""

from __future__ import annotations
import time
from typing import List, Dict, Any, Optional, TYPE_CHECKING
from dataclasses import dataclass, field

from .base import LibHITL, Answer

if TYPE_CHECKING:
    from telegram import Update

try:
    from telegram import Bot, InlineKeyboardButton, InlineKeyboardMarkup
    from telegram.ext import Updater, CallbackQueryHandler, MessageHandler, Filters
    TELEGRAM_AVAILABLE = True
except ImportError:
    TELEGRAM_AVAILABLE = False


@dataclass
class PendingQuestion:
    """Pending Telegram question."""
    request_id: str
    message_id: int
    question: str
    mode: str  # 'workflow' or 'llm'
    valid_responses: List[str] = field(default_factory=list)
    submitted_at: float = field(default_factory=time.time)


class TelegramProvider(LibHITL):
    """Telegram-based HITL provider with inline buttons and message replies."""
    
    def __init__(self, config: Dict[str, Any]):
        """Initialize Telegram provider.
        
        Args:
            config: Configuration dict with:
                - bot_token: Telegram bot token
                - chat_id: Chat ID to send messages to
                - poll_interval: Polling interval in seconds (default: 2.0)
        """
        if not TELEGRAM_AVAILABLE:
            raise ImportError(
                "python-telegram-bot not installed. Install with: pip install python-telegram-bot==13.15"
            )
        
        self.bot_token = config.get('bot_token')
        self.chat_id = config.get('chat_id')
        self.poll_interval = config.get('poll_interval', 2.0)
        
        if not self.bot_token or not self.chat_id:
            raise ValueError("Telegram provider requires 'bot_token' and 'chat_id' in config")
        
        self.bot = Bot(token=self.bot_token)
        self.pending_questions: Dict[str, PendingQuestion] = {}
        self.answers: Dict[str, Answer] = {}
        
        # Start update handler in background
        self.updater = Updater(token=self.bot_token, use_context=True)
        self.dispatcher = self.updater.dispatcher
        
        # Register handlers
        self.dispatcher.add_handler(
            CallbackQueryHandler(self._handle_callback)
        )
        self.dispatcher.add_handler(
            MessageHandler(Filters.text & Filters.reply, self._handle_reply)
        )
        
        # Start polling in background
        self.updater.start_polling(poll_interval=self.poll_interval)
    
    def ask_workflow(self, request_id: str, question: str, 
                     valid_responses: List[str], **kwargs):
        """Send workflow question to Telegram with inline buttons."""
        # Create inline keyboard with buttons for each valid response
        keyboard = [
            [InlineKeyboardButton(resp, callback_data=f"{request_id}:{resp}")]
            for resp in valid_responses
        ]
        reply_markup = InlineKeyboardMarkup(keyboard)
        
        # Send message
        message = self.bot.send_message(
            chat_id=self.chat_id,
            text=f"🤖 *HUMAN INPUT REQUIRED*\n\n{question}\n\nPlease select an option:",
            parse_mode='Markdown',
            reply_markup=reply_markup
        )
        
        # Store pending question
        self.pending_questions[request_id] = PendingQuestion(
            request_id=request_id,
            message_id=message.message_id,
            question=question,
            mode='workflow',
            valid_responses=valid_responses,
            submitted_at=time.time()
        )
    
    def ask_llm(self, request_id: str, question: str, **kwargs):
        """Send LLM question to Telegram expecting text reply."""
        # Send message asking for reply
        message = self.bot.send_message(
            chat_id=self.chat_id,
            text=f"🤖 *HUMAN INPUT REQUIRED*\n\n{question}\n\n(Reply to this message with your answer)",
            parse_mode='Markdown'
        )
        
        # Store pending question
        self.pending_questions[request_id] = PendingQuestion(
            request_id=request_id,
            message_id=message.message_id,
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
            self.bot.send_message(
                chat_id=self.chat_id,
                text=f"❌ *INVALID RESPONSE*\n\nReason: {reason}",
                parse_mode='Markdown'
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
    
    def _handle_callback(self, update: Update, context):
        """Handle inline button callback."""
        query = update.callback_query
        query.answer()
        
        # Parse callback data: "request_id:response"
        try:
            request_id, response = query.data.split(':', 1)
        except ValueError:
            return
        
        # Check if this is a pending question
        if request_id not in self.pending_questions:
            return
        
        # Store answer
        self.answers[request_id] = Answer(
            request_id=request_id,
            value=response,
            timestamp=time.time(),
            provider='telegram'
        )
        
        # Remove from pending
        del self.pending_questions[request_id]
        
        # Acknowledge
        self.bot.send_message(
            chat_id=self.chat_id,
            text=f"✅ Answer recorded: {response}",
            parse_mode='Markdown'
        )
    
    def _handle_reply(self, update: Update, context):
        """Handle text reply to a message."""
        message = update.message
        
        # Check if this is a reply to one of our questions
        if not message.reply_to_message:
            return
        
        replied_to_id = message.reply_to_message.message_id
        
        # Find pending question by message_id
        request_id = None
        for rid, pending in self.pending_questions.items():
            if pending.message_id == replied_to_id:
                request_id = rid
                break
        
        if not request_id:
            return
        
        # Store answer
        response = message.text.strip()
        self.answers[request_id] = Answer(
            request_id=request_id,
            value=response,
            timestamp=time.time(),
            provider='telegram'
        )
        
        # Remove from pending
        del self.pending_questions[request_id]
        
        # Acknowledge
        self.bot.send_message(
            chat_id=self.chat_id,
            text=f"✅ Answer recorded",
            parse_mode='Markdown'
        )
    
    def shutdown(self):
        """Stop the updater."""
        self.updater.stop()
