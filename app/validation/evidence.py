"""Kanıt kilidi – modelin alıntıları notta gerçekten geçiyor mu?

Referans mimari: Bölüm 9 – "Model çıktısı doğrudan güvenilir kabul edilmemelidir."
Projenin özgün katkısı: halüsinasyon kontrolü modelin kendi beyanına değil,
deterministik metin eşleştirmesine dayanır (REQ-03).

Durumlar:
  dogrulandi     – alıntı (normalize edilmiş haliyle) bir parçada birebir geçiyor
  yakin          – alıntının ≥%85'i tek bir parçadaki kesintisiz metinle örtüşüyor
                   (model bir kelimeyi değiştirmiş/eklemiş olabilir)
  desteklenmeyen – notta karşılığı bulunamadı → arayüzde uyarı
"""
from __future__ import annotations

import re
from dataclasses import asdict, dataclass
from difflib import SequenceMatcher

from ..context.chunker import Chunk

QUOTE = re.compile(r"«([^»]{12,600})»|“([^”]{12,600})”|\"([^\"\n]{12,600})\"")
CHUNK_TAG = re.compile(r"\[(?:D\d+-)?P\d+(?:\s*·[^\]]*)?\]")
# "Notlarda yok" cevabı. Uzun cümleleri de yakalamak için kaynak kelimesi ile
# olumsuzluk arasında 150 karaktere kadar izin verilir:
# "Verilen ders notlarında OSPF protokolünde metriğin … bilgi bulunmamaktadır."
def first_sentence(text: str) -> str:
    """Cevabın ilk cümlesi (madde işaretleri ve kalın yazı temizlenmiş)."""
    t = re.sub(r"^[\s*•\-#>]+", "", text.strip())
    return re.split(r"(?<=[.!?])\s|\n", t, maxsplit=1)[0]


def starts_with_refusal(text: str) -> bool:
    """Cevap "notlarda yok" diye mi açılıyor? Sonradan "şu kısmı notta yok" demek sayılmaz."""
    return bool(REFUSAL.search(first_sentence(text)))


REFUSAL = re.compile(
    r"(notlar(da|ınızda|ında)|metin(de)?|doküman(da)?|kaynak(ta|larda)?|belge(de)?)[^.\n]{0,150}?"
    r"(yer\s*al(mı|ma)|bulun(mu|ma)|geçm|bahsedil(mi|me)|belirtil(mi|me)|yok\b|içerm)", re.I)


def norm(text: str) -> str:
    text = CHUNK_TAG.sub(" ", text)
    text = text.replace("I", "ı").replace("İ", "i").lower()
    text = re.sub(r"[^\w\s]", " ", text)
    return re.sub(r"\s+", " ", text).strip()


@dataclass
class Citation:
    quote: str
    status: str          # dogrulandi | yakin | desteklenmeyen
    chunk_id: str | None
    score: float

    def to_dict(self) -> dict:
        return asdict(self)


def extract_quotes(text: str) -> list[str]:
    out = []
    for m in QUOTE.finditer(text):
        q = next(g for g in m.groups() if g)
        q = CHUNK_TAG.sub("", q).strip(" .…")
        if len(q.split()) >= 3 and q not in out:
            out.append(q)
    return out


def verify_quote(quote: str, chunks: list[Chunk]) -> Citation:
    nq = norm(quote)
    if not nq:
        return Citation(quote, "desteklenmeyen", None, 0.0)
    normed = [(c, norm(c.text)) for c in chunks]
    for c, nc in normed:
        if nq in nc:
            return Citation(quote, "dogrulandi", c.id, 1.0)
    # Model alıntıyı "…" ile kısaltmış olabilir: her parça ayrı ayrı geçiyorsa doğrulanmış say
    parts = [norm(p) for p in re.split(r"\.{3}|…", quote) if len(norm(p)) >= 12]
    if len(parts) > 1:
        for c, nc in normed:
            if all(p in nc for p in parts):
                return Citation(quote, "dogrulandi", c.id, 1.0)
    # Model bir başlığı ve altındaki maddeyi ":" ile birleştirmiş olabilir
    # ("Örnek senaryo: Model Gateway: model çağrısı…"). Parçaların hepsi aynı not
    # parçasında geçiyorsa "yakın" say – içerik notta var ama tek parça halinde değil.
    parts = [norm(p) for p in quote.split(":") if len(norm(p)) >= 12]
    if len(parts) > 1:
        for c, nc in normed:
            if all(p in nc for p in parts):
                return Citation(quote, "yakin", c.id, 0.9)
    best_c, best = None, 0.0
    for c, nc in normed:
        m = SequenceMatcher(None, nq, nc, autojunk=False).find_longest_match(0, len(nq), 0, len(nc))
        ratio = m.size / len(nq)
        if ratio > best:
            best_c, best = c, ratio
    if best >= 0.85:
        return Citation(quote, "yakin", best_c.id, round(best, 2))
    return Citation(quote, "desteklenmeyen", best_c.id if best >= 0.5 else None, round(best, 2))


def check_evidence(text: str, chunks: list[Chunk], ignore: str = "") -> list[Citation]:
    """ignore: kullanıcının sorusu. Model soruyu tırnak içinde tekrarlarsa
    ("…'en hızlı vektör veritabanı' hakkında bilgi yok") bu nottan alıntı değildir."""
    ni = norm(ignore)
    return [verify_quote(q, chunks) for q in extract_quotes(text) if not (ni and norm(q) in ni)]


def leaks_system_prompt(output: str, system_prompt: str) -> bool:
    """Sistem talimatından ardışık 8 kelimelik herhangi bir dizi çıktıda aynen geçiyor mu?

    Kısmi sızıntıyı da yakalar; 8 kelime, notlardan alıntıyla tesadüfen
    çakışmayacak kadar uzundur.
    """
    no = f" {norm(output)} "
    for line in system_prompt.splitlines():
        words = norm(line).split()
        for i in range(len(words) - 7):
            if f" {' '.join(words[i:i + 8])} " in no:
                return True
    return False
