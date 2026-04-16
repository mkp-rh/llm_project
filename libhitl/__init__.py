"""LibHITL - Human-in-the-Loop provider abstraction.

Provides unified interface for human input across multiple channels:
- CLI (command line)
- Telegram
- Signal
- Queue (testing)
- Script (testing)
"""

from .base import LibHITL, Answer
from .cli_provider import CLIProvider
from .queue_provider import QueueHITLProvider
from .script_provider import ScriptHITLProvider
from .telegram_provider import TelegramProvider
from .signal_provider import SignalProvider

__all__ = [
    'LibHITL',
    'Answer',
    'CLIProvider',
    'QueueHITLProvider',
    'ScriptHITLProvider',
    'TelegramProvider',
    'SignalProvider',
]
