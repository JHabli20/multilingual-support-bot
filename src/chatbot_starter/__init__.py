"""multilingual-chatbot-starter: a small, dependency-free multilingual chatbot core."""

from .bot import Bot, Inbound, Outcome
from .knowledge import KnowledgeBase
from .language import Detection, detect
from .memory import ConversationStore
from .models import HTTPModel, Model, TemplateModel
from .notifier import (
    FileNotifier,
    MemoryNotifier,
    MultiNotifier,
    Notification,
    NtfyNotifier,
    StdoutNotifier,
    WebhookNotifier,
)
from .retrieval import Retriever

__all__ = [
    "Bot",
    "ConversationStore",
    "Detection",
    "FileNotifier",
    "HTTPModel",
    "Inbound",
    "KnowledgeBase",
    "MemoryNotifier",
    "MultiNotifier",
    "Model",
    "Notification",
    "NtfyNotifier",
    "Outcome",
    "Retriever",
    "StdoutNotifier",
    "TemplateModel",
    "WebhookNotifier",
    "detect",
]

__version__ = "0.1.0"
