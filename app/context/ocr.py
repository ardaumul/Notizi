"""OCR – görsellerin içindeki yazıları okuma (Context Manager › doküman yükleyiciler).

Neden: Bazı sunumlarda slaytın tamamı tek bir resimdir (ör. tasarım araçlarıyla
hazırlanmış infografik slaytlar), taranmış PDF'lerde de sayfa bir fotoğraftır.
python-pptx / pypdf bu yazıları göremez; OCR olmadan bu notlar boş kalır.

Neden Tesseract (yerel) ve bir LLM'in görsel yeteneği değil:
  * Ücretsiz ve kotasız: 50 slaytlık bir sunum 50 ayrı model çağrısı demek olurdu
    (ücretsiz katmanın dakikalık sınırı buna yetmez).
  * Gizlilik: görseller bilgisayardan çıkmaz.
  * Belirlenimci: aynı dosya her seferinde aynı metni verir, sonuç önbelleğe alınabilir.
  Bedeli: diyagramlardaki dağınık yazılarda hata yapar. Bu yüzden OCR satırları
  temizlenir ve notta "(görselden okundu)" diye işaretlenir; kanıt kilidi de
  alıntıları bu metne göre doğrular, yani model OCR'da olmayan bir şeyi "notta var" diyemez.

Kurulum (Mac):  brew install tesseract tesseract-lang   ·   pip install pytesseract
Tesseract yoksa uygulama çalışmaya devam eder; yalnızca kullanıcı uyarılır.
"""
from __future__ import annotations

import hashlib
import io
import os
import re
import shutil
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from functools import lru_cache

from ..config import settings

MIN_W, MIN_H = 300, 120          # logo, ikon gibi küçük görseller atlanır
MAX_SIDE = 2600                  # çok büyük görseller küçültülür (hız)


@dataclass
class OcrStatus:
    ok: bool
    reason: str = ""


@lru_cache(maxsize=1)
def status() -> OcrStatus:
    if not settings.ocr_enabled:
        return OcrStatus(False, "OCR ayarlardan kapalı (OCR_ENABLED=false).")
    try:
        import pytesseract
    except ImportError:
        return OcrStatus(False, "OCR için 'pip install pytesseract' gerekli.")
    cmd = find_tesseract()
    if not cmd:
        return OcrStatus(False, "OCR için Tesseract kurulu değil. Mac: 'brew install tesseract tesseract-lang'.")
    pytesseract.pytesseract.tesseract_cmd = cmd
    try:
        langs = set(pytesseract.get_languages(config=""))
    except Exception:
        return OcrStatus(False, "Tesseract çalıştırılamadı.")
    missing = [l for l in settings.ocr_lang.split("+") if l not in langs]
    if missing:
        return OcrStatus(False, f"Tesseract dil paketi eksik ({', '.join(missing)}). Mac: 'brew install tesseract-lang'.")
    return OcrStatus(True)


# PyCharm gibi arayüzden açılan uygulamalar terminalin PATH'ini görmeyebilir; Homebrew'un
# kurduğu yerlere ayrıca bakılır. TESSERACT_CMD ile elle de verilebilir.
COMMON_PATHS = ("/opt/homebrew/bin/tesseract", "/usr/local/bin/tesseract", "/usr/bin/tesseract",
                r"C:\Program Files\Tesseract-OCR\tesseract.exe")


def find_tesseract() -> str | None:
    explicit = os.environ.get("TESSERACT_CMD", "").strip()
    if explicit and os.path.isfile(explicit):
        return explicit
    return shutil.which("tesseract") or next((p for p in COMMON_PATHS if os.path.isfile(p)), None)


_WORD = re.compile(r"[A-Za-zÇĞİÖŞÜçğıöşüÂâÎîÛû]{3,}")


def clean(text: str) -> list[str]:
    """OCR gürültüsünü at: harf oranı düşük, anlamlı kelimesi olmayan satırlar."""
    out = []
    for line in text.splitlines():
        line = re.sub(r"\s+", " ", line).strip(" |>•*=~_-—»«©@®")
        if len(line) < 4:
            continue
        letters = sum(ch.isalpha() for ch in line)
        if letters / len(line) < 0.65 or len(_WORD.findall(line)) < 2 and len(line) < 15:
            continue
        out.append(line)
    return out


def _ocr_one(blob: bytes) -> list[str]:
    import pytesseract
    from PIL import Image, ImageOps
    img = Image.open(io.BytesIO(blob))
    if img.width < MIN_W or img.height < MIN_H:
        return []
    img = ImageOps.grayscale(img.convert("RGB"))
    if max(img.size) > MAX_SIDE:
        img.thumbnail((MAX_SIDE, MAX_SIDE))
    d = pytesseract.image_to_data(img, lang=settings.ocr_lang, config="--psm 3", timeout=60,
                                  output_type=pytesseract.Output.DICT)
    return clean("\n".join(confident_lines(d)))


WORD_CONF, LINE_CONF = 60, 70    # Tesseract güven puanı (0-100)


def confident_lines(d: dict) -> list[str]:
    """Kelime düzeyindeki güven puanıyla süz: diyagram/ikon kırıntıları genelde düşük puanlıdır."""
    lines: dict[tuple, list[tuple[str, float]]] = {}
    for i, w in enumerate(d["text"]):
        if w.strip():
            k = (d["block_num"][i], d["par_num"][i], d["line_num"][i])
            lines.setdefault(k, []).append((w, float(d["conf"][i])))
    out = []
    for words in lines.values():
        if sum(c for _, c in words) / len(words) >= LINE_CONF:
            good = [w for w, c in words if c >= WORD_CONF]
            if good:
                out.append(" ".join(good))
    return out


@dataclass
class OcrResult:
    texts: dict[int, list[str]]      # görsel sırası → okunan satırlar
    images: int                       # OCR'a giren görsel sayısı
    skipped: int                      # sınır/süre nedeniyle atlanan
    seconds: float


def ocr_images(blobs: list[tuple[int, bytes]]) -> OcrResult:
    """blobs: (anahtar, görsel baytları). Aynı görsel (ör. her slayttaki logo) bir kez okunur."""
    t0 = time.time()
    seen: dict[str, int] = {}
    todo: list[tuple[int, bytes]] = []
    for key, blob in blobs:
        h = hashlib.sha1(blob).hexdigest()
        if h in seen:
            continue
        seen[h] = key
        todo.append((key, blob))
    limit = settings.ocr_max_images
    skipped = max(0, len(todo) - limit)
    todo = todo[:limit]
    texts: dict[int, list[str]] = {}
    os.environ.setdefault("OMP_THREAD_LIMIT", "1")     # paralel tesseract süreçleri birbirini boğmasın
    workers = max(1, min(4, (os.cpu_count() or 2) // 2))
    with ThreadPoolExecutor(max_workers=workers) as ex:
        futures = {key: ex.submit(_ocr_one, blob) for key, blob in todo}
        for key, fut in futures.items():
            remaining = settings.ocr_time_budget_s - (time.time() - t0)
            try:
                texts[key] = fut.result(timeout=max(1.0, remaining))
            except Exception:
                skipped += 1
    return OcrResult(texts, len(todo), skipped, round(time.time() - t0, 1))
