"""Small BM25 index over accent-folded unigrams + bigrams (no external deps).

At ~30 tours (a few hundred chunks) lexical BM25 is fast, explainable and works
for Vietnamese written with or without diacritics. A dense/multilingual
embedding model would help paraphrases; see report "Hạn chế".
"""
from __future__ import annotations

import math
from collections import Counter
from dataclasses import dataclass

from .textnorm import tokens_with_bigrams


@dataclass
class Chunk:
    id: str
    text: str
    source: str
    tour_code: str | None = None
    kind: str = ""


class BM25:
    def __init__(self, chunks: list[Chunk], k1: float = 1.4, b: float = 0.75):
        self.chunks = chunks
        self.k1, self.b = k1, b
        self.docs = [Counter(tokens_with_bigrams(c.text)) for c in chunks]
        self.lens = [sum(d.values()) for d in self.docs]
        self.avg = sum(self.lens) / max(len(self.lens), 1)
        df = Counter()
        for d in self.docs:
            df.update(d.keys())
        n = len(chunks)
        self.idf = {t: math.log(1 + (n - f + 0.5) / (f + 0.5)) for t, f in df.items()}

    def search(self, query: str, k: int = 5, tour_codes: set[str] | None = None) -> list[tuple[float, Chunk]]:
        q = tokens_with_bigrams(query)
        out = []
        for i, (d, ln) in enumerate(zip(self.docs, self.lens)):
            c = self.chunks[i]
            if tour_codes is not None and c.tour_code not in tour_codes:
                continue
            s = 0.0
            for t in q:
                f = d.get(t)
                if f:
                    s += self.idf[t] * f * (self.k1 + 1) / (f + self.k1 * (1 - self.b + self.b * ln / self.avg))
            if s > 0:
                out.append((s, c))
        out.sort(key=lambda x: -x[0])
        return out[:k]
