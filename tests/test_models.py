import pytest

from chatbot_starter import Bot, HTTPModel, TemplateModel
from chatbot_starter.bot import Inbound, is_grounded, trim_reply
from chatbot_starter.memory import Turn
from chatbot_starter.messages import message
from chatbot_starter.models import (NO_ANSWER, CardView, ModelConfigError, ModelError, ModelRequest,
                                    build_messages, build_system_prompt)
from chatbot_starter.transport import TransportError

CARD = CardView("pricing", "There are three plans. Every plan starts with a free trial.", 4.0)


def request(**kw):
    base = dict(lang="en", question="How much?", cards=(CARD,), company="Acme Streaming Agency Tools")
    base.update(kw)
    return ModelRequest(**base)


class FakeTransport:
    def __init__(self, response=None, error=None):
        self.response, self.error, self.calls = response, error, []

    def __call__(self, url, headers, payload):
        self.calls.append((url, dict(headers), payload))
        if self.error:
            raise self.error
        return self.response


OPENAI_OK = {"choices": [{"message": {"content": "  There are three plans.  "}}]}
ANTHROPIC_OK = {"content": [{"type": "text", "text": "There are three plans."}]}


def test_template_model_is_deterministic_and_uses_the_card_text():
    m = TemplateModel()
    assert m.generate(request()) == CARD.text
    assert m.generate(request()) == m.generate(request())


def test_template_model_adds_a_close_second_card_only_if_it_fits():
    second = CardView("seats", "Add seats any time.", 3.5)
    assert TemplateModel().generate(request(cards=(CARD, second))) == f"{CARD.text} {second.text}"
    assert TemplateModel().generate(request(cards=(CARD, second), max_chars=60)) == CARD.text
    far = CardView("x", "Other.", 1.0)
    assert TemplateModel().generate(request(cards=(CARD, far))) == CARD.text


def test_template_model_without_cards_says_no_answer():
    assert TemplateModel().generate(request(cards=())) == NO_ANSWER


def test_openai_style_request_and_response():
    t = FakeTransport(OPENAI_OK)
    model = HTTPModel("openai", "https://llm.example.com/v1/chat/completions", "demo-model", api_key="k", transport=t)
    assert model.generate(request()) == "There are three plans."
    url, headers, payload = t.calls[0]
    assert url == "https://llm.example.com/v1/chat/completions"
    assert headers == {"Authorization": "Bearer k"}
    assert payload["model"] == "demo-model" and payload["messages"][0]["role"] == "system"
    assert payload["messages"][-1] == {"role": "user", "content": "How much?"}
    assert "three plans" in payload["messages"][0]["content"]


def test_anthropic_style_request_and_response():
    t = FakeTransport(ANTHROPIC_OK)
    model = HTTPModel("anthropic", "https://llm.example.com/v1/messages", "demo-model", api_key="k", transport=t)
    assert model.generate(request(lang="fr")) == "There are three plans."
    _, headers, payload = t.calls[0]
    assert headers["x-api-key"] == "k" and "anthropic-version" in headers
    assert payload["system"].startswith("You are the customer chat assistant")
    assert "French" in payload["system"]
    assert payload["messages"] == [{"role": "user", "content": "How much?"}]


def test_history_is_sent_with_alternating_roles():
    hist = (Turn("bot", "hi"), Turn("user", "a"), Turn("user", "b"), Turn("bot", "c"))
    msgs = build_messages(request(history=hist))
    assert [m["role"] for m in msgs] == ["user", "assistant", "user"]
    assert msgs[0]["content"] == "a\nb"


def test_system_prompt_tells_the_model_to_stay_inside_the_cards():
    prompt = build_system_prompt(request())
    assert "ONLY the facts" in prompt and NO_ANSWER in prompt and "[pricing]" in prompt


def test_from_env_reads_four_variables_and_never_exposes_the_key():
    env = {"CHATBOT_MODEL_PROVIDER": "Anthropic", "CHATBOT_MODEL_URL": "https://llm.example.com/v1/messages",
           "CHATBOT_MODEL_NAME": "demo", "CHATBOT_MODEL_API_KEY": "secret-value"}
    model = HTTPModel.from_env(env, transport=FakeTransport(ANTHROPIC_OK))
    assert model.provider == "anthropic"
    assert "secret-value" not in repr(model)


def test_from_env_lists_what_is_missing():
    with pytest.raises(ModelConfigError) as exc:
        HTTPModel.from_env({"CHATBOT_MODEL_PROVIDER": "openai"})
    assert "CHATBOT_MODEL_URL" in str(exc.value) and "CHATBOT_MODEL_API_KEY" in str(exc.value)


def test_unknown_provider_is_rejected():
    with pytest.raises(ModelConfigError):
        HTTPModel("other", "https://x.example.com", "m")


def test_transport_and_shape_errors_become_model_errors():
    with pytest.raises(ModelError):
        HTTPModel("openai", "https://x.example.com", "m", transport=FakeTransport(error=TransportError("down"))).generate(request())
    with pytest.raises(ModelError):
        HTTPModel("openai", "https://x.example.com", "m", transport=FakeTransport({"oops": 1})).generate(request())


# ------------------------------------------------ the bot around a model

def http_bot(response=None, error=None, **kw):
    t = FakeTransport(response, error)
    return Bot(model=HTTPModel("openai", "https://x.example.com", "m", api_key="k", transport=t), **kw), t


def test_bot_uses_the_http_model_reply():
    bot, t = http_bot({"choices": [{"message": {"content": "We have three plans and a free trial."}}]})
    out = bot.handle(Inbound("a", "+15550100060", "How much does it cost?"))
    assert out.reply == "We have three plans and a free trial."
    assert len(t.calls) == 1


def test_model_error_falls_back_to_the_template_reply():
    bot, _ = http_bot(error=TransportError("down"))
    out = bot.handle(Inbound("a", "+15550100061", "How much does it cost?"))
    assert "model_error" in out.flags
    assert out.reply == bot.kb.get("pricing").text_for("en")


def test_no_answer_from_the_model_becomes_a_handoff():
    bot, _ = http_bot({"choices": [{"message": {"content": NO_ANSWER}}]})
    out = bot.handle(Inbound("a", "+15550100062", "How much does it cost?"))
    assert out.action == "handoff" and out.reply == message("handoff", "en")


def test_ungrounded_model_reply_is_replaced_by_the_card_text():
    bot, _ = http_bot({"choices": [{"message": {"content": "The Team plan costs 49 dollars, see https://acme.example.org/deal"}}]})
    out = bot.handle(Inbound("a", "+15550100063", "How much does it cost?"))
    assert "ungrounded_model_reply" in out.flags
    assert out.reply == bot.kb.get("pricing").text_for("en")


def test_grounding_allows_numbers_that_the_customer_wrote():
    req = request(question="We have 60 creators")
    assert is_grounded("Yes, 60 creators are fine.", req)
    assert not is_grounded("That costs 99.", req)
    assert not is_grounded("Write to sales@acme.example.org", req)


def test_trim_reply_cuts_at_a_sentence_boundary():
    text = "First sentence here. Second sentence is much longer and will not fit in the limit."
    assert trim_reply(text, 40) == "First sentence here."
    assert trim_reply("short", 40) == "short"
