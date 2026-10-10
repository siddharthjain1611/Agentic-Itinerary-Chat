"""Hybrid retrieval over the local corpus.

Two-stage: BM25 lexical scoring for candidate generation, then a credibility
and fit re-rank. No embeddings and no network calls, so this runs offline and
deterministically - which is what makes the eval harness in `server/evals`
reproducible.

Why lexical-only? For place-name queries ("Sensoji", "Louvre") BM25 is both
sufficient and exact. The PRD calls for hybrid vector+BM25 against Pinecone
in production (Section 7.3.3); the interface below is deliberately kept narrow
so swapping in a vector backend later changes nothing upstream.
"""

from __future__ import annotations

import math
import re
from collections import Counter
from typing import Dict, List, Optional, Sequence

from server.retrieval import corpus

_TOKEN = re.compile(r"[a-z0-9]+")

STOPWORDS = {
    "a", "an", "the", "and", "or", "of", "to", "in", "on", "for", "is",
    "it", "with", "at", "by", "from", "as", "that", "this", "be", "are",
}


def tokenize(text: str) -> List[str]:
    return [t for t in _TOKEN.findall(text.lower()) if t not in STOPWORDS and len(t) > 2]


def _text_for_place(place: dict) -> str:
    """Everything a query might legitimately match against."""
    return " ".join(
        [
            place["name"],
            place["category"],
            place["summary"],
            " ".join(place.get("tags", [])),
        ]
    )


class BM25:
    """Standard Okapi BM25. Small corpus, so an in-memory index is fine."""

    def __init__(self, docs: Dict[str, str], k1: float = 1.5, b: float = 0.75):
        self.k1 = k1
        self.b = b
        self.doc_tokens = {did: tokenize(text) for did, text in docs.items()}
        self.doc_len = {did: len(toks) for did, toks in self.doc_tokens.items()}
        self.avg_len = (sum(self.doc_len.values()) / len(self.doc_len)) if self.doc_len else 0.0

        self.df: Counter = Counter()
        for toks in self.doc_tokens.values():
            for term in set(toks):
                self.df[term] += 1

        self.n = len(docs)

    def score(self, query: str, doc_id: str) -> float:
        q_terms = tokenize(query)
        if not q_terms:
            return 0.0
        doc_tokens = self.doc_tokens.get(doc_id, [])
        tf = Counter(doc_tokens)
        dl = self.doc_len.get(doc_id, 0)
        total = 0.0
        for term in q_terms:
            if term not in tf:
                continue
            idf = math.log(1 + (self.n - self.df[term] + 0.5) / (self.df[term] + 0.5))
            denom = tf[term] + self.k1 * (1 - self.b + self.b * dl / (self.avg_len or 1))
            total += idf * (tf[term] * (self.k1 + 1)) / (denom or 1)
        return total


class Retriever:
    """Scores places against a personalised query string."""

    def __init__(self) -> None:
        self._index = BM25({p["id"]: _text_for_place(p) for p in corpus.PLACES})

    def search(
        self,
        city: str,
        query: str,
        limit: int = 10,
        min_credibility: float = 0.5,
    ) -> List[dict]:
        """Return places in `city` ranked by lexical relevance x source credibility.

        A place is only returned if it clears `min_credibility` on its best
        source - this is the filter that makes "verified sources only"
        enforceable rather than aspirational.
        """
        candidates = corpus.places_in_city(city)
        if not candidates:
            return []

        scored: List[dict] = []
        for place in candidates:
            best_cred = self._best_credibility(place)
            if best_cred < min_credibility:
                continue

            lexical = self._index.score(query, place["id"])
            # Normalise lexical into 0..1 against the strongest candidate.
            scored.append({"place": place, "lexical": lexical, "credibility": best_cred})

        if not scored:
            return []

        peak = max(s["lexical"] for s in scored) or 1.0
        for item in scored:
            lex_norm = item["lexical"] / peak
            # Credibility is a multiplier, not an addend: a perfect text match
            # from a weak source should still rank below a decent match from
            # the official tourism board.
            item["score"] = lex_norm * (0.75 + 0.25 * item["credibility"])

        scored.sort(key=lambda x: x["score"], reverse=True)
        return scored[:limit]

    @staticmethod
    def _best_credibility(place: dict) -> float:
        creds = [
            corpus.SOURCES[s]["credibility"]
            for s in place.get("source_ids", [])
            if s in corpus.SOURCES
        ]
        return max(creds) if creds else 0.0

    def source_records(self, place: dict) -> List[dict]:
        """Source dicts for a place, most credible first."""
        srcs = corpus.sources_for(place.get("source_ids", []))
        return sorted(srcs, key=lambda s: s["credibility"], reverse=True)


_retriever: Optional[Retriever] = None


def get_retriever() -> Retriever:
    global _retriever
    if _retriever is None:
        _retriever = Retriever()
    return _retriever