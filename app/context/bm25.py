"""BM25 ile parça sıralama – küçük, bağımlılıksız uygulama.

Neden vektör veritabanı / embedding değil?
  - Koleksiyon küçük (tek bir ders notu, onlarca parça); BM25 burada yeterli.
  - Ek API çağrısı ve maliyet yok; sonuç deterministik ve açıklanabilir
    ("bu parça seçildi çünkü 'gateway', 'yeniden deneme' kelimelerini içeriyor").
  - Rehber Bölüm 7: "Her bağlam ekleme işlemi vektör tabanlı RAG değildir."
Türkçe eklemeli bir dil olduğu için kelimeler ilk 5 harfle kabaca köklenir
("politikalarını" → "polit", "politika" → "polit").
"""
from __future__ import annotations

import math
import re
from collections import Counter

STOP = set("""ve veya ile ama fakat için gibi bu şu o bir da de ki mi mı mu mü ne
nedir neler hangi nasıl olarak olan olur olabilir değil yalnızca sadece daha en çok
her tüm göre kadar sonra önce ise ya yani dir dır nelerdir midir mıdır""".split())


def tokenize(text: str) -> list[str]:
    text = text.replace("I", "ı").replace("İ", "i").lower()
    words = re.findall(r"\w+", text)
    return [w[:5] for w in words if len(w) > 1 and w not in STOP]


class BM25:
    def __init__(self, docs: list[str], k1: float = 1.5, b: float = 0.75):
        self.k1, self.b = k1, b
        self.docs = [tokenize(d) for d in docs]
        self.tf = [Counter(d) for d in self.docs]
        self.avgdl = sum(len(d) for d in self.docs) / max(1, len(self.docs))
        df = Counter(t for d in self.docs for t in set(d))
        n = len(self.docs)
        self.idf = {t: math.log(1 + (n - f + 0.5) / (f + 0.5)) for t, f in df.items()}

    def scores(self, query: str) -> list[float]:
        q = tokenize(query)
        out = []
        for tf, doc in zip(self.tf, self.docs):
            s = 0.0
            for t in q:
                if t not in tf:
                    continue
                f = tf[t]
                s += self.idf[t] * f * (self.k1 + 1) / (f + self.k1 * (1 - self.b + self.b * len(doc) / self.avgdl))
            out.append(s)
        return out
