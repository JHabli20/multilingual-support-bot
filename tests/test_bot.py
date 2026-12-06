import pytest

from chatbot_starter import Bot, MemoryNotifier
from chatbot_starter.bot import BotConfig, Inbound, ListSender
from chatbot_starter.messages import message


def handoff_text(lang="en"):
    return message("handoff", lang)


# ------------------------------------------------------------- answering

def test_answers_in_the_customers_language(bot, say):
    out = say(bot, "¿Cuánto cuesta el plan?")
    assert out.action == "answered" and out.lang == "es"
    assert out.sources == ["pricing"]
    assert "tres planes" in out.reply


def test_reply_language_sticks_when_a_message_has_no_evidence(bot, say):
    say(bot, "Bonjour, combien coûte l'offre ?")
    out = say(bot, "STOP")  # no language evidence in this word
    assert out.lang == "fr" and out.reply == message("opt_out", "fr")


# ------------------------------------------------------------- hot leads

def test_hot_lead_is_flagged_and_notified_once(bot, say, notifier):
    out = say(bot, "We have 60 creators across 4 markets and we are ready to pay.")
    assert out.hot and "hot_lead" in out.flags
    hot = [n for n in notifier.items if n.kind == "hot_lead"]
    assert len(hot) == 1
    assert "seats:60" in hot[0].reasons and "ready_to_pay" in hot[0].reasons
    say(bot, "We have 80 creators in 5 markets, please send the invoice")
    assert len([n for n in notifier.items if n.kind == "hot_lead"]) == 1


def test_hot_lead_with_an_answerable_question_gets_answer_plus_note(bot, say, notifier):
    out = say(bot, "We need 50 seats. How much does it cost?")
    assert out.action == "answered" and out.hot
    assert out.reply.endswith(message("hot_note", "en"))
    assert len(notifier.items) == 1


def test_hot_signals_add_up_across_messages(bot, say, notifier):
    say(bot, "We have 12 creators")
    assert not notifier.items
    out = say(bot, "They work in 3 markets")
    assert out.hot
    assert [n.kind for n in notifier.items] == ["hot_lead"]


def test_ordinary_question_is_not_hot(bot, say, notifier):
    out = say(bot, "How much does it cost?")
    assert not out.hot and not notifier.items


def test_a_failing_notifier_never_blocks_the_reply(clock, sender, say):
    class Broken:
        def notify(self, n):
            raise OSError("sink down")

    bot = Bot(notifier=Broken(), sender=sender, clock=clock)
    out = say(bot, "We are ready to pay for 100 seats")
    assert out.reply and "notify_failed" in out.flags


# ---------------------------------------------------------------- handoff

@pytest.mark.parametrize(
    "text,reason,lang",
    [
        ("The API returns an error 500 on every call", "technical", "en"),
        ("What is the status of my invoice?", "status", "en"),
        ("¿Cuál es el estado de mi factura?", "status", "es"),
        ("Ma connexion ne fonctionne pas", "technical", "fr"),
        ("Quantum entanglement of pineapples", "unknown", "en"),
    ],
)
def test_technical_status_and_unknown_questions_go_to_a_human(bot, say, notifier, text, reason, lang):
    out = say(bot, text)
    assert out.action == "handoff"
    assert out.reply == handoff_text(lang)
    assert f"handoff:{reason}" in out.flags
    assert [n.kind for n in notifier.items] == ["handoff"]
    assert notifier.items[0].reasons == (reason,)


def test_second_handoff_in_the_same_chat_is_flagged_but_quiet(bot, say, notifier, sender):
    say(bot, "The app crashes")
    out = say(bot, "What is the status of my invoice?")
    assert out.action == "handoff_quiet" and out.reply is None
    assert "handoff:status" in out.flags
    assert len(notifier.items) == 2  # humans still hear about it
    assert len(sender.sent) == 1


def test_answerable_question_after_handoff_is_still_answered(bot, say):
    say(bot, "The app crashes")
    assert say(bot, "How much does it cost?").action == "answered"


# ---------------------------------------------- never claim unknown features

INVENTED = [
    "Do you support Pinterest scheduling?",
    "Do you have a desktop app for Windows?",
    "Does it integrate with Spotify?",
    "Is there a TikTok analytics export?",
    "Do you offer automatic video captions?",
]


@pytest.mark.parametrize("question", INVENTED)
def test_invented_features_are_never_confirmed(bot, say, question):
    out = say(bot, question)
    assert out.action in ("handoff", "handoff_quiet")
    assert out.reply in (handoff_text("en"), None)
    assert out.sources == []


def test_every_answer_is_built_only_from_knowledge_cards(bot, say):
    questions = ["How much does it cost?", "Can I add more seats?", "Do you have a mobile app?",
                 "Can I export a report as PDF?", "What languages do you support?"]
    for q in questions:
        out = say(bot, q)
        assert out.action == "answered", q
        card_texts = [bot.kb.get(cid).text_for("en") for cid in out.sources]
        assert out.reply == " ".join(card_texts), q


def test_a_real_feature_question_is_confirmed_from_its_card(bot, say):
    out = say(bot, "Do you have a mobile app for iOS and Android?")
    assert out.action == "answered" and out.sources[0] == "mobile"


# ---------------------------------------------------------------- opt-out

def test_opt_out_ends_the_conversation(bot, say, sender):
    out = say(bot, "STOP")
    assert out.action == "opt_out" and "opt_out" in out.flags
    sent = len(sender.sent)
    later = say(bot, "How much does it cost?")
    assert later.action == "closed" and later.reply is None
    assert len(sender.sent) == sent


def test_opt_out_works_in_other_languages_and_replies_in_them(bot, say):
    say(bot, "Hola, ¿cuánto cuesta?")
    out = say(bot, "Parar")
    assert out.action == "opt_out" and out.lang == "es"
    assert out.reply == message("opt_out", "es")


def test_start_reopens_a_closed_conversation(bot, say):
    say(bot, "STOP")
    out = say(bot, "START")
    assert out.action == "resumed"
    assert say(bot, "How much does it cost?").action == "answered"


def test_opt_out_beats_the_reply_budget(clock, notifier, sender, say):
    bot = Bot(notifier=notifier, sender=sender, clock=clock, config=BotConfig(max_replies=1))
    say(bot, "How much does it cost?")
    assert say(bot, "STOP").action == "opt_out"


# ------------------------------------------------------------------ media

def test_media_only_gets_a_send_text_reply(bot, say):
    out = say(bot, "", media=True)
    assert out.action == "media" and out.reply == message("media", "en")


def test_media_with_a_caption_is_treated_as_text(bot, say):
    out = say(bot, "How much does it cost?", media=True)
    assert out.action == "answered"


def test_media_reply_uses_the_known_language(bot, say):
    say(bot, "Merhaba, fiyatlar nedir?")
    assert say(bot, "", media=True).reply == message("media", "tr")


# --------------------------------------------------------- duplicate guard

def test_same_message_id_never_sends_twice(bot, sender):
    msg = Inbound("wamid.1", "+15550100002", "How much does it cost?")
    first = bot.handle(msg)
    second = bot.handle(msg)
    assert first.sent and second.action == "duplicate" and second.reply is None
    assert len(sender.sent) == 1


def test_provider_retry_with_a_new_id_inside_the_window_is_dropped(bot, sender, clock):
    bot.handle(Inbound("a", "+15550100003", "How much does it cost?"))
    clock.advance(2)
    again = bot.handle(Inbound("b", "+15550100003", "How much does it cost?"))
    assert again.action == "duplicate"
    clock.advance(60)
    later = bot.handle(Inbound("c", "+15550100003", "How much does it cost?"))
    assert later.action == "answered"
    assert len(sender.sent) == 2


def test_same_text_from_two_phones_is_not_a_duplicate(bot, sender):
    bot.handle(Inbound("a", "+15550100004", "How much does it cost?"))
    assert bot.handle(Inbound("b", "+15550100005", "How much does it cost?")).action == "answered"
    assert len(sender.sent) == 2


def test_a_crash_before_sending_releases_the_claim_so_a_retry_works(clock, sender):
    class Flaky:
        calls = 0

        def generate(self, request):
            Flaky.calls += 1
            if Flaky.calls == 1:
                raise RuntimeError("boom")
            return request.cards[0].text

    bot = Bot(model=Flaky(), sender=sender, clock=clock)
    msg = Inbound("x1", "+15550100006", "How much does it cost?")
    with pytest.raises(RuntimeError):
        bot.handle(msg)
    assert bot.handle(msg).action == "answered"
    assert len(sender.sent) == 1


def test_every_inbound_produces_at_most_one_send(bot, sender, say):
    texts = ["Hi", "How much does it cost?", "We have 60 creators and are ready to pay", "The API fails",
             "Thanks", "STOP", "hello again"]
    for t in texts:
        before = len(sender.sent)
        say(bot, t)
        assert len(sender.sent) - before <= 1


# --------------------------------------------------- memory and the budget

def test_conversations_are_kept_per_phone_number(bot, say):
    say(bot, "Bonjour, combien coûte l'offre ?", phone="+15550100010")
    say(bot, "Hello, how much is it?", phone="+15550100011")
    assert bot.store.get("+15550100010").lang == "fr"
    assert bot.store.get("+15550100011").lang == "en"


def test_phone_formats_map_to_the_same_conversation(bot, say):
    say(bot, "How much does it cost?", phone="+1 (555) 010-0020")
    say(bot, "Can I add seats?", phone="15550100020")
    assert len(bot.store) == 1
    assert bot.store.get("+15550100020").replies_sent == 2


def test_reply_budget_hands_the_chat_to_a_human_then_goes_quiet(bot, say, notifier):
    for _ in range(6):
        assert say(bot, "How much does it cost?").action == "answered"
    over = say(bot, "How much does it cost?")
    assert over.action == "budget" and over.reply == message("budget", "en")
    assert "handoff:budget" in over.flags
    quiet = say(bot, "And what about seats?")
    assert quiet.action == "budget_quiet" and quiet.reply is None
    assert [n.reasons for n in notifier.items if n.kind == "handoff"] == [("budget",)]


def test_history_is_capped(clock):
    bot = Bot(clock=clock, config=BotConfig(max_turns=4, max_replies=50))
    for i in range(6):
        clock.advance(30)
        bot.handle(Inbound(f"m{i}", "+15550100030", "How much does it cost?"))
    assert len(bot.store.get("+15550100030").turns) == 4


def test_state_survives_a_restart_with_a_json_file(tmp_path, clock):
    from chatbot_starter import ConversationStore

    path = tmp_path / "state.json"
    bot = Bot(store=ConversationStore(path), clock=clock)
    bot.handle(Inbound("a", "+15550100040", "STOP"))
    reloaded = Bot(store=ConversationStore(path), clock=clock)
    clock.advance(60)
    out = reloaded.handle(Inbound("b", "+15550100040", "How much does it cost?"))
    assert out.action == "closed"


def test_ack_gets_no_reply_and_no_handoff(bot, say, notifier):
    out = say(bot, "👍")
    assert out.action == "ack" and out.reply is None and not notifier.items


def test_replies_are_trimmed_to_the_budget(clock):
    bot = Bot(clock=clock, config=BotConfig(max_reply_chars=80))
    out = bot.handle(Inbound("t1", "+15550100050", "How much does it cost?"))
    assert len(out.reply) <= 80
