"""BM25 keyword retrieval over knowledge cards, written from scratch.

Per language, every card becomes one document made of its keywords (repeated
once more to give them extra weight) and its text. Query and documents go
through the same normaliser, stopword filter and light stemmer.
"""

from __future__ import annotations

import math
from collections import Counter
from dataclasses import dataclass, field

from .knowledge import Card, KnowledgeBase
from .text import normalize, stem, tokenize

_STOP_RAW = {
    "en": "a an the and or of to in on at for with is are was were be been am do does did can could will would "
          "should may might i you he she it we they me my your our us this that these those what which who how "
          "when where why much many some any there here about from by as if so than then also just please hi "
          "hello hey thanks thank not no yes ok okay want need like tell know get would s t "
          "have has had offer offers provide provides include includes".split(),
    "es": "un una unos unas el la los las de del al y o a en con por para es son esta estan ser que como cual "
          "quien cuanto cuantos cuantas donde cuando yo tu usted ustedes nosotros me mi mis su sus nuestro nuestra "
          "hay si no muy tambien hola gracias favor quiero necesito saber tienen tiene ofrecen incluye".split(),
    "fr": "un une des le la les de du au aux et ou a en avec pour par est sont etre que quoi comment quel quelle "
          "quels quelles combien qui ou quand je tu vous nous me mon ma mes votre vos notre nos il elle ils elles "
          "ce cette ces y a oui non tres aussi bonjour merci svp veux voulons besoin savoir avez avoir propose "
          "proposez offrez inclut".split(),
    "tr": "bir ve veya ile icin bu su o ne nasil kac hangi kim nerede ne zaman ben biz siz sen benim bizim sizin "
          "mi mu da de ki var yok evet hayir cok lutfen merhaba tesekkurler istiyorum istiyoruz bilmek ihtiyac "
          "olarak gibi daha en nedir musunuz misiniz mumkun".split(),
    "ar": "في من الى على عن مع هل ما ماذا كيف كم اين متى لماذا هذا هذه ذلك انا نحن انت انتم هو هي لدي لدينا "
          "عندكم لديكم يوجد هناك و او ثم لا نعم من فضلك شكرا مرحبا اريد نريد احتاج".split(),
}
STOPWORDS = {lang: {normalize(w) for w in words} for lang, words in _STOP_RAW.items()}

# Words that only turn a statement into a feature question; they are never
# evidence about a feature, so they are ignored when looking for unknown terms.
_FEATURE_VERBS_RAW = {
    "en": "support supports offer offers have has include includes provide provides integrate integrates "
          "feature features able work works".split(),
    "es": "soportan soporta admiten admite tienen tiene ofrecen ofrece incluye incluyen funciona funcionan".split(),
    "fr": "supportez supporte avez a propose proposez offrez inclut incluez fonctionne".split(),
    "tr": "destekliyor destekler destekliyormusunuz sunuyor sunuyormusunuz iceriyor".split(),
    "ar": "تدعم تدعمون يدعم توفر توفرون يوجد لديكم عندكم تقدمون".split(),
}
FEATURE_VERBS = {lang: {normalize(w) for w in words} for lang, words in _FEATURE_VERBS_RAW.items()}


def content_terms(text: str, lang: str) -> list[str]:
    """Stemmed query terms with stopwords removed, order kept, duplicates dropped."""
    stops = STOPWORDS.get(lang, set())
    seen: dict[str, None] = {}
    for tok in tokenize(text):
        if tok in stops or tok.isdigit():
            continue
        seen.setdefault(stem(tok, lang), None)
    return list(seen)


@dataclass(frozen=True)
class Hit:
    card: Card
    score: float
    matched: tuple[str, ...]


@dataclass(frozen=True)
class SearchResult:
    hits: tuple[Hit, ...]
    query_terms: tuple[str, ...]
    unknown_terms: tuple[str, ...]
    coverage: float  # share of query terms found in the best card

    @property
    def top(self) -> Hit | None:
        return self.hits[0] if self.hits else None


@dataclass
class _Index:
    docs: list[tuple[Card, Counter]]
    df: Counter
    avgdl: float
    vocab: set[str] = field(default_factory=set)


class Retriever:
    def __init__(self, kb: KnowledgeBase, k1: float = 1.5, b: float = 0.75) -> None:
        self.kb = kb
        self.k1 = k1
        self.b = b
        self._indexes: dict[str, _Index] = {}

    def _index(self, lang: str) -> _Index:
        if lang in self._indexes:
            return self._indexes[lang]
        docs: list[tuple[Card, Counter]] = []
        df: Counter = Counter()
        vocab: set[str] = set()
        for card in self.kb.cards:
            use = lang if card.has_lang(lang) else "en"
            raw = " ".join(card.keywords_for(use) * 2) + " " + card.text_for(use)
            terms = content_terms_all(raw, use)
            counts = Counter(terms)
            docs.append((card, counts))
            df.update(counts.keys())
            vocab.update(counts.keys())
        total = sum(sum(c.values()) for _, c in docs)
        avgdl = total / len(docs) if docs else 1.0
        idx = _Index(docs=docs, df=df, avgdl=avgdl or 1.0, vocab=vocab)
        self._indexes[lang] = idx
        return idx

    def search(self, query: str, lang: str, top_k: int = 3) -> SearchResult:
        lang = lang if lang in STOPWORDS else "en"
        idx = self._index(lang)
        terms = content_terms(query, lang)
        n = len(idx.docs)
        hits: list[Hit] = []
        for card, counts in idx.docs:
            dl = sum(counts.values())
            score = 0.0
            matched: list[str] = []
            for term in terms:
                tf = counts.get(term, 0)
                if not tf:
                    continue
                n_t = idx.df[term]
                idf = math.log(1 + (n - n_t + 0.5) / (n_t + 0.5))
                denom = tf + self.k1 * (1 - self.b + self.b * dl / idx.avgdl)
                score += idf * tf * (self.k1 + 1) / denom
                matched.append(term)
            if score > 0:
                hits.append(Hit(card, score, tuple(matched)))
        hits.sort(key=lambda h: (-h.score, h.card.id))
        verbs = {stem(v, lang) for v in FEATURE_VERBS.get(lang, set())}
        unknown = tuple(t for t in terms if t not in idx.vocab and t not in verbs and not t.isdigit())
        coverage = 0.0
        if hits and terms:
            # Terms found in any of the cards a reply would be built from. A feature
            # verb ("do you support ...") only counts against us if it matched nothing
            # to begin with, so it never lowers coverage on its own.
            relevant = [h for h in hits if h.score >= 0.5 * hits[0].score]
            matched = {t for h in relevant for t in h.matched}
            scored = [t for t in terms if t not in verbs or t in matched]
            coverage = len(matched & set(scored)) / len(scored) if scored else 0.0
        return SearchResult(tuple(hits[:top_k]), tuple(terms), unknown, coverage)


def content_terms_all(text: str, lang: str) -> list[str]:
    """Document-side tokens: stemmed, stopwords removed, duplicates kept (for tf)."""
    stops = STOPWORDS.get(lang, set())
    return [stem(t, lang) for t in tokenize(text) if t not in stops]
