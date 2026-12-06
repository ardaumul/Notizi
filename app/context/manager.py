"""Context Manager.

Referans mimari: Bölüm 5.4 / Bölüm 7 – Context Manager, retrieval ve RAG
  "Gerektiğinde konuşma geçmişini, kullanıcı tarafından sağlanan dosyaları veya
   kurumsal kaynakları seçer, özetler ve model bağlamına uygun biçimde hazırlar."
  "Az miktarda metin ve basit görevlerde RAG gereksiz karmaşıklık yaratabilir."

Strateji mod ve not uzunluğuna göre seçilir (bkz. app/modes.py → context):
  | Strateji  | Modlar             | Kısa not (≤ FULL_LIMIT) | Uzun not                                      |
  |-----------|--------------------|-------------------------|-----------------------------------------------|
  | query     | Sor, Açıkla        | tüm not                 | BM25 ile en ilgili TOP_K parça                |
  | whole     | Özet               | tüm not                 | tüm not (bağlam sınırına kadar)               |
  | generate  | Quiz, Kartlar      | tüm not                 | odak konu varsa BM25 (2×TOP_K), yoksa notun   |
  |           |                    |                         | her yerinden eşit aralıklı örnek (GEN_LIMIT)  |
  | outline   | Kavram haritası    | tüm not                 | her parçanın başlığı + ilk satırları (iskelet)|
  | dialog    | Öğretmen           | tüm not                 | son soru + cevap (veya konu) ile BM25         |

Birden fazla not seçildiğinde her dosya ayrı parçalanır; parça kimlikleri
"D1-P3" biçimini alır ve modele "[D1-P3 · dosya adı]" diye verilir. Böylece
kaynak panelinde alıntının hangi dosyadan geldiği görünür.
"""
from __future__ import annotations

import random
from dataclasses import dataclass, field, replace
from typing import Sequence

from ..config import settings
from ..tracing import Trace
from .bm25 import BM25
from .chunker import Chunk, chunk_text

FULL_LIMIT = 6_000      # bu boyutun altındaki notlarda retrieval yapılmaz (rehber Bölüm 7)
GEN_LIMIT = 24_000      # quiz/kart üretirken bağlam üst sınırı (~6-7 bin token; dakikalık token kotası)
OUTLINE_LINE = 220      # iskelet bağlamında parça başına karakter


@dataclass
class Document:
    name: str
    text: str


@dataclass
class PreparedContext:
    text: str                                   # modele giden bağlam
    chunks: list[Chunk]                         # notun tüm parçaları
    selected: list[Chunk]                       # bağlama giren parçalar
    ranking: list[tuple[str, float]] = field(default_factory=list)   # (parça, BM25 skoru)
    method: str = ""


def _label(c: Chunk) -> str:
    return f"[{c.id} · {c.doc}]" if c.doc else f"[{c.id}]"


def format_chunks(chunks: Sequence[Chunk]) -> str:
    return "\n\n".join(f"{_label(c)}\n{c.text}" for c in chunks)


def chunk_documents(docs: Sequence[Document], target: int) -> list[Chunk]:
    if len(docs) == 1:
        return chunk_text(docs[0].text.strip(), target)
    out: list[Chunk] = []
    for d, doc in enumerate(docs, 1):
        for c in chunk_text(doc.text.strip(), target):
            out.append(replace(c, id=f"D{d}-{c.id}", index=len(out), doc=doc.name))
    return out


def _even_sample(chunks: list[Chunk], limit: int, rng: random.Random | None = None) -> list[Chunk]:
    """Notun her yerinden eşit aralıklı parçalar: uzun bir sunumun yalnızca ilk
    slaytlarından değil, tamamından soru üretilsin. rng verilirse başlangıç noktası
    rastgele kayar (öğretmen modunda her oturum farklı yerden başlasın)."""
    avg = max(1, sum(len(c.text) for c in chunks) // len(chunks))
    n = max(1, min(len(chunks), limit // avg))
    step = len(chunks) / n
    offset = rng.random() * step if rng else step / 2
    picked = sorted({min(len(chunks) - 1, int(offset + i * step)) for i in range(n)})
    return [chunks[i] for i in picked]


class ContextManager:
    def __init__(self, max_chars: int = settings.max_context_chars,
                 chunk_chars: int = settings.chunk_chars, top_k: int = settings.top_k,
                 full_limit: int = FULL_LIMIT):
        self.max_chars, self.chunk_chars = max_chars, chunk_chars
        self.top_k, self.full_limit = top_k, full_limit

    def prepare(self, note: str | Sequence[Document], mode: str, query: str, trace: Trace,
                strategy: str = "query") -> PreparedContext:
        docs = [Document("", note)] if isinstance(note, str) else list(note)
        with trace.step("context") as st:
            chunks = chunk_documents(docs, self.chunk_chars)
            total_len = sum(len(d.text) for d in docs)
            long = total_len > self.full_limit
            ranking: list[tuple[str, float]] = []
            order: list[int] = []
            if query.strip() and strategy in ("query", "generate", "dialog", "outline"):
                scores = BM25([f"{c.heading} {c.text}" for c in chunks]).scores(query)
                order = sorted(range(len(chunks)), key=lambda i: -scores[i])
                ranking = [(chunks[i].id, round(scores[i], 2)) for i in order if scores[i] > 0]

            outline = False
            if not long or strategy == "whole":
                selected = chunks
                method = "tüm not (kısa not, retrieval gereksiz)" if strategy == "query" else \
                         "tüm not (özet notun bütününü ister)" if strategy == "whole" else "tüm not"
            elif ranking:
                k = self.top_k * (2 if strategy in ("generate", "outline") else 1)
                top = [i for i in order[:k] if scores[i] > 0] or order[:k]
                selected = [chunks[i] for i in sorted(top)]          # notun orijinal sırası
                method = f"BM25 · en ilgili {len(selected)}/{len(chunks)} parça"
            elif strategy == "outline":
                selected, outline = chunks, True
                method = f"iskelet · {len(chunks)} parçanın başlığı ve ilk satırları"
            elif strategy in ("generate", "dialog"):
                rng = random.Random() if strategy == "dialog" else None
                selected = _even_sample(chunks, GEN_LIMIT, rng)
                method = f"notun geneli · eşit aralıklı {len(selected)}/{len(chunks)} parça"
            else:                                                     # query stratejisi, boş sorgu
                selected = chunks
                method = "tüm not"

            if outline:
                kept = [replace(c, text=c.text[:OUTLINE_LINE].rsplit(" ", 1)[0]) for c in selected]
                total = sum(len(c.text) for c in kept)
                text = format_chunks(kept)
            else:
                # Bağlam sınırı: sığmayan parçalar sondan atılır
                kept, total = [], 0
                for c in selected:
                    if total + len(c.text) > self.max_chars:
                        break
                    kept.append(c)
                    total += len(c.text)
                text = format_chunks(kept)
            st.detail.update(yontem=method, parca_sayisi=len(chunks), secilen=[c.id for c in kept],
                             baglam_karakter=total, kirpildi=len(kept) < len(selected))
            if len(docs) > 1:
                st.detail["dosyalar"] = [d.name for d in docs]
            if ranking:
                st.detail["bm25_ilk5"] = ranking[:5]
            # Kaynak paneli için tam parçalar (iskelette de alıntı doğrulaması tam parçaya göre yapılır)
            full_selected = [next(c for c in chunks if c.id == k.id) for k in kept] if outline else kept
            return PreparedContext(text, chunks, full_selected, ranking, method)
