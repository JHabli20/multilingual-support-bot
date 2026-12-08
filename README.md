<p align="center">
  <img src="assets/banner.svg" alt="multilingual-chatbot-starter" width="100%">
</p>

<p align="center">
  <a href="https://github.com/JHabli20/multilingual-chatbot-starter/actions/workflows/tests.yml"><img src="https://img.shields.io/github/actions/workflow/status/JHabli20/multilingual-chatbot-starter/tests.yml?branch=main&style=flat-square&label=tests" alt="tests"></a>
  <img src="https://img.shields.io/badge/python-3.11%2B-3776AB?style=flat-square&logo=python&logoColor=white" alt="Python 3.11+">
  <img src="https://img.shields.io/badge/core%20dependencies-none-3FB950?style=flat-square" alt="No core dependencies">
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-58A6FF?style=flat-square" alt="MIT license"></a>
</p>

<p align="center">
  <a href="#quick-start">Quick start</a> ·
  <a href="#architecture">Architecture</a> ·
  <a href="#the-rules">The rules</a> ·
  <a href="#demo-run">Demo run</a> ·
  <a href="#extending-it">Extending it</a>
</p>

A small chatbot core that answers customer messages in the customer's own language, using only facts from a short knowledge base. When it is not sure, it hands the chat to a person instead of guessing. It runs fully offline with the standard library, and it can call an HTTP language model when you want more fluent wording.

The company in the demo, "Acme Streaming Agency Tools", is fictional, and so is every phone number.

<p align="center">
  <img src="assets/demo.svg" alt="Terminal: replayed conversations in English, Arabic and Spanish" width="100%">
</p>

What is inside:

- Language detection by script and common words for English, Arabic, Spanish, French and Turkish.
- BM25 keyword retrieval written from scratch over knowledge cards, with a light stemmer per language.
- A `Model` interface with a deterministic offline `TemplateModel` and a pluggable `HTTPModel` (OpenAI-compatible or Anthropic-style, configured by environment variables).
- Conversation memory per phone number, with a reply budget.
- A rules engine: hot-lead flag, human handoff, no invented features, opt-out words, media-only replies and a duplicate-reply guard.
- Pluggable notifiers: stdout, file, webhook and an ntfy-style HTTP sink.
- A small webhook demo that replays WhatsApp-style conversations from JSON files.

## Architecture

```mermaid
flowchart TD
    W["Inbound message<br/>id, phone, text, media"] --> G{"Duplicate guard<br/>same id or same text in window"}
    G -- duplicate --> X[No send]
    G -- new --> M["Conversation memory<br/>per phone number"]
    M --> L["Language detection<br/>script + common words"]
    L --> O{Opt-out word?}
    O -- yes --> C[Close chat, confirm once]
    O -- no --> ME{Media only?}
    ME -- yes --> MR[Ask for text]
    ME -- no --> B{Reply budget left?}
    B -- no --> BH[Hand off, then stay quiet]
    B -- yes --> H[Hot-lead scoring]
    H -- hot --> N[("Notifier<br/>stdout, file, webhook, ntfy")]
    H --> T{Technical or status question?}
    T -- yes --> HO[Standard handoff + flag]
    T -- no --> R["BM25 retrieval over knowledge cards"]
    R --> F{"Top card strong enough<br/>and every feature term known?"}
    F -- no --> HO
    F -- yes --> MO["Model<br/>TemplateModel or HTTPModel"]
    MO --> GR{"Grounding check<br/>numbers and links come from cards"}
    GR -- fails --> TM[Fall back to card text]
    GR -- passes --> S[Reply, one send]
    TM --> S
    HO -.-> N

    classDef stop fill:#FEE2E2,stroke:#EF4444,color:#0B1220
    classDef ok fill:#DCFCE7,stroke:#22C55E,color:#0B1220
    classDef human fill:#FEF3C7,stroke:#D97706,color:#0B1220
    class X,C,BH stop
    class S,TM ok
    class HO,N human
```

The order matters. Opt-out is checked before everything else, so it always works, even when the reply budget is used up. A reply is only ever composed from knowledge cards, and a model's wording is accepted only if it adds no number, link or email that is not in those cards.

## Quick start

Python 3.11 or newer. The core has no dependencies. Only pytest is needed for the tests.

```bash
git clone https://github.com/JHabli20/multilingual-chatbot-starter.git
cd multilingual-chatbot-starter
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"

pytest -q                          # run the tests
python -m chatbot_starter.demo     # replay examples/conversations/*.json
```

Optional webhook server (FastAPI is imported only when you ask for it):

```bash
pip install -e ".[webhook]"
python -m chatbot_starter.demo --serve --port 8000
curl -s -X POST localhost:8000/webhook -H 'content-type: application/json' \
  -d '{"id":"s1","from":"+15550100099","text":"Merhaba, fiyatlar nedir?"}'
```

Use it from your own code:

```python
from chatbot_starter import Bot, Inbound, StdoutNotifier

bot = Bot(notifier=StdoutNotifier())
out = bot.handle(Inbound("msg-1", "+15550100001", "Hola, ¿cuánto cuesta el plan?"))
print(out.lang, out.action, out.reply)
```

### Using a language model

The default `TemplateModel` is deterministic and offline. To let a model phrase the answer, set four environment variables. There are no defaults for the URL or the key.

```bash
export CHATBOT_MODEL_PROVIDER=openai        # or: anthropic
export CHATBOT_MODEL_URL=https://llm.example.com/v1/chat/completions
export CHATBOT_MODEL_NAME=your-model-name
export CHATBOT_MODEL_API_KEY=...            # never commit this
```

```python
from chatbot_starter import Bot, HTTPModel

bot = Bot(model=HTTPModel.from_env())
```

The model receives the question, the matching cards and the last few turns. Its system prompt says to use only the cards and to answer `NO_ANSWER` otherwise, which becomes a handoff. If the call fails, or the reply contains a number, link or email that is not in the cards, the bot falls back to the card text and records a flag (`model_error` or `ungrounded_model_reply`).

## The rules

| Rule | Behaviour | Flag or action |
| --- | --- | --- |
| Hot lead | Points for a seat or creator count (1 point from 5, 2 from 10, 3 from 25), several markets (2), or readiness to pay (3). Points add up across the chat. At 3 points a notification is sent, once per chat. | `hot_lead`, notifier call |
| Handoff | Technical questions, status questions, anything retrieval cannot support, and "do you have X" questions that mention a term the knowledge base has never seen. The customer gets one standard message in their language. Later handoffs in the same chat are flagged but silent. | `handoff:technical`, `handoff:status`, `handoff:unknown`, `handoff:unverified_feature` |
| No invented features | Replies are built from knowledge cards. A feature question with an unknown term goes to a human instead of getting a yes. | `handoff:unverified_feature` |
| Opt-out | Short messages containing STOP, unsubscribe and equivalents end the chat. Nothing more is sent until the customer writes START. | `opt_out`, `closed` |
| Media only | An image or voice note with no text gets a polite "send text" reply. | `media_only` |
| Duplicate guard | The same message id, or the same phone repeating the same text inside a short window, produces no second send. | `duplicate` |
| Reply budget | After a set number of replies per chat, the bot says a teammate will take over, then stays quiet. Reply length is capped too. | `handoff:budget`, `budget_exhausted` |

## Demo run

This is the real output of `python -m chatbot_starter.demo` on the included example conversations. The clock is fixed, so the output is the same on every run.

<details>
<summary>Show the full transcript (English, Arabic, Spanish, French and Turkish)</summary>

```text
=== English: pricing questions, then a hot lead (+1 555 0100 101) ===
customer> Hi
bot     > Hello, and welcome to Acme Streaming Agency Tools. Ask me about plans, seats, scheduling, reports or billing. Write STOP at any time to opt out.
          [greeting, en]
customer> How much does it cost?
bot     > Acme Streaming Agency Tools has three plans: Starter, Team and Agency. Every plan starts with a free trial. Current prices are on the pricing page, and a teammate can send a quote for larger rosters.
          [answered, en, cards=pricing]
customer> Can we pay by bank transfer?
bot     > You can pay by card or by bank transfer. Invoices are issued every month and can be downloaded from the billing page.
          [answered, en, cards=payments]
customer> We run an agency with 60 creators across 4 markets and we are ready to pay. Please send the invoice.
  [notify] HOT lead from +15550100101 (en): seats:60, markets:4, ready_to_pay
bot     > Thank you, that is very helpful. I have passed your details to a teammate who will contact you here soon.
          [hot_ack, en, hot_lead, handoff:unknown]
customer> Thanks
bot     > You are welcome. Write here any time.
          [thanks, en, hot_lead]

=== Arabic: the reply comes back in Arabic (+1 555 0100 102) ===
customer> مرحبا
bot     > مرحبا بك في Acme Streaming Agency Tools. اسألني عن الخطط والمقاعد والجدولة والتقارير والفواتير. اكتب توقف في أي وقت لإيقاف الرسائل.
          [greeting, ar]
customer> هل تدعمون الجدولة والتقارير؟
bot     > يتم إنشاء تقارير أداء أسبوعية لكل منشئ ويمكن تصديرها بصيغة CSV أو PDF. خطط للعروض المباشرة على تقويم مشترك. يتلقى المضيفون تذكيرات قبل كل عرض، ويمكن ضبط العروض المتكررة لتتكرر أسبوعيا.
          [answered, ar, cards=reports+scheduling]
customer> كم سعر الخطة؟
bot     > تقدم Acme Streaming Agency Tools ثلاث خطط: المبتدئ والفريق والوكالة. تبدأ كل خطة بتجربة مجانية. الأسعار الحالية في صفحة الأسعار، ويمكن لأحد زملائنا إرسال عرض سعر للقوائم الأكبر.
          [answered, ar, cards=pricing]
customer> شكرا
bot     > على الرحب والسعة. اكتب لنا في أي وقت.
          [thanks, ar]

=== Spanish: an unverified feature and a status question go to a human (+1 555 0100 103) ===
customer> Hola, ¿tienen informes de TikTok?
  [notify] Needs a human from +15550100103 (es): unverified_feature
bot     > Gracias por tu mensaje. No puedo responder eso con seguridad, así que se lo paso a una persona del equipo que te responderá aquí lo antes posible.
          [handoff, es, handoff:unverified_feature]
customer> ¿Cuál es el estado de mi factura?
  [notify] Needs a human from +15550100103 (es): status
bot     > (no reply)
          [handoff_quiet, es, handoff:status]
customer> ¿En qué idiomas funciona el asistente?
bot     > El panel y este asistente funcionan en inglés, árabe, español, francés y turco.
          [answered, es, cards=languages]

=== French: a duplicate delivery, then STOP (+1 555 0100 104) ===
customer> Bonjour
bot     > Bonjour, et bienvenue chez Acme Streaming Agency Tools. Posez-moi vos questions sur les offres, les places, la planification, les rapports ou la facturation. Écrivez STOP à tout moment pour vous désinscrire.
          [greeting, fr]
customer> Comment puis-je ajouter des créateurs ?
bot     > Chaque offre inclut un nombre défini de places de créateur. Vous pouvez ajouter des places à tout moment depuis la page de facturation.
          [answered, fr, cards=seats]
customer> Comment puis-je ajouter des créateurs ?
bot     > (no reply)
          [duplicate, fr]
customer> STOP
bot     > Vous êtes désinscrit et ne recevrez plus de messages. Écrivez START si vous changez d'avis.
          [opt_out, fr]
customer> Bonjour encore
bot     > (no reply)
          [closed, fr]

=== Turkish: media only, a pricing question, a technical question (+1 555 0100 105) ===
customer> [media message]
bot     > Thanks. I can only read text messages, so please send your question as text.
          [media, en, media_only]
customer> Fiyatlar nedir?
bot     > Acme Streaming Agency Tools'un üç planı var: Starter, Team ve Agency. Her plan ücretsiz bir denemeyle başlar. Güncel fiyatlar fiyat sayfasındadır ve ekip arkadaşımız büyük kadrolar için teklif gönderebilir.
          [answered, tr, cards=pricing]
customer> API hatası alıyoruz, çalışmıyor.
  [notify] Needs a human from +15550100105 (tr): technical
bot     > Mesajınız için teşekkürler. Buna güvenilir bir cevap veremem, bu yüzden ekip arkadaşımıza iletiyorum. En kısa sürede burada yanıt verecek.
          [handoff, tr, handoff:technical]
customer> Mobil uygulama var mı?
bot     > Sunucular ve yöneticiler programlarını görmek için iOS ve Android mobil uygulamasını kullanabilir.
          [answered, tr, cards=mobile]

--- summary ---
inbound messages:    21
replies sent:        18
duplicates dropped:  1
hot leads flagged:   1
chats handed off:    3
```

</details>

Test run from the same checkout (core only, without the optional FastAPI extra installed):

```text
..............................................s......................... [ 53%]
...............................................................          [100%]
134 passed, 1 skipped in 0.46s
```

With the webhook extra installed, the one skipped test also runs and the result is 135 passed.

## Project layout

```text
src/chatbot_starter/
  language.py     script and common-word language detection
  text.py         normalisation, tokenising, light stemmers
  retrieval.py    BM25 over knowledge cards
  knowledge.py    card loading and validation
  rules.py        opt-out, hot-lead, status, technical, feature-question rules
  messages.py     every fixed sentence the bot can say, in five languages
  models.py       Model interface, TemplateModel, HTTPModel
  notifier.py     stdout, file, webhook and ntfy-style sinks
  memory.py       per-phone conversations, optional JSON persistence
  bot.py          the pipeline, duplicate guard, grounding check
  webhook.py      payload handler and optional FastAPI app
  demo.py         conversation replay and --serve
  data/acme_cards.json   the fictional knowledge base
examples/conversations/  five replayable conversations
tests/                   pytest suite
```

## Extending it

- **Knowledge base.** Add cards to `data/acme_cards.json` or pass your own `KnowledgeBase.from_json(path)`. Each card needs English text, which is the fallback, plus text and keywords in any other languages you support.
- **Languages.** Add stopwords, common words, stemmer rules and message templates for the new language, then add its text to the cards.
- **Model.** Implement `generate(request) -> str` and pass it as `Bot(model=...)`. `HTTPModel` takes a `transport` callable, so you can plug in your own client, retries or a proxy.
- **Notifier.** Anything with `notify(notification)` works. `MultiNotifier` fans out to several sinks and survives a broken one.
- **Sender.** Pass an object with `send(phone, text)` to deliver replies through your messaging provider.
- **Rules.** Every rule is a plain function in `rules.py` over normalised text, so each one can be changed and tested on its own.
- **Storage.** `ConversationStore` keeps conversations in memory and can write one JSON file. Replace it with your own store that offers the same `get`, `peek` and `save`.

## What I would add for production

- A real message queue between the webhook and the bot, so deliveries are acknowledged fast and retried safely.
- A shared database for conversations and a shared store for the duplicate guard, so several workers agree on what was already handled.
- Webhook signature verification and rate limiting at the edge.
- Encryption and a retention policy for stored phone numbers and message text, plus a deletion path for opted-out customers.
- Provider-specific adapters for the messaging API, including delivery receipts and template-message rules for chats outside the support window.
- Evaluation sets per language with expected outcomes, run on every change to the knowledge base or the rules. The [llm-judge-eval-harness](https://github.com/JHabli20/llm-judge-eval-harness) is built for that.
- Embedding or hybrid retrieval if the knowledge base grows beyond a few dozen cards.
- Structured logging and metrics for handoff rate, opt-outs, model errors and grounding failures, with alerts when the sink fails.
- A review queue where a person can see handoffs, edit cards and approve new wording.

<p align="center">
  <sub>MIT licensed · Built by <a href="https://www.linkedin.com/in/jad-habli/">Jad Habli</a> · <a href="https://github.com/JHabli20">More work</a></sub>
</p>
