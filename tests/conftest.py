import itertools

import pytest

from chatbot_starter import Bot, MemoryNotifier
from chatbot_starter.bot import BotConfig, Inbound, ListSender

_ids = itertools.count(1)


class Clock:
    def __init__(self):
        self.now = 1000.0

    def __call__(self):
        return self.now

    def advance(self, s):
        self.now += s


@pytest.fixture
def clock():
    return Clock()


@pytest.fixture
def notifier():
    return MemoryNotifier()


@pytest.fixture
def sender():
    return ListSender()


@pytest.fixture
def bot(clock, notifier, sender):
    return Bot(notifier=notifier, sender=sender, clock=clock, config=BotConfig(max_replies=6))


@pytest.fixture
def say(clock):
    """say(bot, text, phone=..., media=False, id=None) -> Outcome; advances the clock past the duplicate window."""

    def _say(bot, text="", phone="+15550100001", media=False, id=None):
        clock.advance(30)
        return bot.handle(Inbound(id or f"m{next(_ids)}", phone, text, media))

    return _say
