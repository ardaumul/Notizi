"""Notu numaralı parçalara (P1, P2, …) bölme.

Neden parçalama?
  - Kaynak gösterme: her alıntı hangi parçadan geldiğiyle birlikte gösterilir.
  - Retrieval: uzun notlarda yalnızca soruyla ilgili parçalar modele gönderilir
    (daha az token → daha düşük maliyet ve gecikme, daha az dikkat dağınıklığı).

Yöntem: paragraf sınırlarına saygı duyan basit birleştirme. Kısa paragraflar
~CHUNK_CHARS uzunluğuna kadar birleştirilir; çok uzun paragraflar cümle
sınırlarından bölünür. Parça metni notun orijinalinden birebir alınır ki
alıntı doğrulaması (kanıt kilidi) çalışsın.
"""
from __future__ import annotations

import re
from dataclasses import dataclass

_SENT = re.compile(r"(?<=[.!?…])\s+")
_HEADING = re.compile(r"^\s*(#{1,6}\s+.+|\*\*[^*]{3,80}\*\*\s*)$")


@dataclass(frozen=True)
class Chunk:
    id: str           # "P1"
    index: int        # 0 tabanlı sıra
    text: str
    heading: str      # parçanın içinde bulunduğu en yakın başlık (gösterim için)
    doc: str = ""     # birden fazla not seçildiğinde parçanın geldiği dosya


def _clean_heading(line: str) -> str:
    return line.strip().lstrip("#").strip().strip("*").strip()


def chunk_text(text: str, target: int = 900) -> list[Chunk]:
    paragraphs = [p.strip() for p in re.split(r"\n\s*\n", text) if p.strip()]
    pieces: list[tuple[str, str]] = []       # (metin, başlık)
    heading = ""
    for para in paragraphs:
        first = para.splitlines()[0]
        if _HEADING.match(first):
            heading = _clean_heading(first)
        if len(para) <= target * 1.5:
            pieces.append((para, heading))
            continue
        buf = ""
        for sent in _SENT.split(para):
            if buf and len(buf) + len(sent) + 1 > target:
                pieces.append((buf, heading))
                buf = sent
            else:
                buf = f"{buf} {sent}".strip()
        if buf:
            pieces.append((buf, heading))

    chunks: list[Chunk] = []
    buf, buf_heading = "", ""
    for piece, head in pieces:
        if buf and len(buf) + len(piece) + 2 > target:
            chunks.append(Chunk(f"P{len(chunks) + 1}", len(chunks), buf, buf_heading))
            buf, buf_heading = piece, head
        else:
            buf = f"{buf}\n\n{piece}" if buf else piece
            buf_heading = buf_heading or head
    if buf:
        chunks.append(Chunk(f"P{len(chunks) + 1}", len(chunks), buf, buf_heading))
    return chunks
