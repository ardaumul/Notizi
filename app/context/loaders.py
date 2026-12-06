"""Doküman yükleyiciler – dosyadan düz metin çıkarma.

Referans mimari: Bölüm 7 – RAG akışı, adım 2
  "Dokümanları çıkar, temizle ve uygun parçalara ayır."

Desteklenen türler:
  .txt / .md   UTF-8 metin
  .pdf         pypdf ile sayfa metni; metni olmayan (taranmış) sayfalar OCR ile okunur
  .pptx        python-pptx ile slayt başlıkları, metin kutuları, tablolar ve
               konuşmacı notları. Her slayt "## Slayt N: Başlık" bölümü olur;
               chunker bu başlıkları tanır, böylece kaynak panelinde alıntının
               hangi slayttan geldiği görünür. Metni az olan slaytlardaki
               resimler OCR ile okunur (bkz. ocr.py).
  .docx        Word belgesi. Ek paket gerekmez: .docx bir zip arşividir, metin
               word/document.xml içindedir ve standart kütüphaneyle okunur.
               Word başlıkları "#" başlıklara, madde işaretleri "- " satırlarına,
               tablolar "a | b | c" satırlarına dönüşür; chunker başlıkları tanır.
Eski ikili biçimler (.ppt, .doc) desteklenmez: "Farklı Kaydet" ile .pptx / .docx yap.
"""
from __future__ import annotations

import hashlib
import io
import json
import re
import zipfile
from collections import Counter
from xml.etree import ElementTree as ET
from pathlib import Path
from typing import NamedTuple

from ..config import settings
from . import ocr

SUPPORTED = {".txt", ".md", ".pdf", ".pptx", ".docx"}


class LoaderError(Exception):
    def __init__(self, status: int, message: str, kind: str):
        super().__init__(message)
        self.status, self.message, self.kind = status, message, kind


def extract_text(ext: str, raw: bytes) -> str:
    return extract_with_info(ext, raw).text


class Extracted(NamedTuple):
    text: str
    warning: str | None = None     # metnin çoğu okunamadıysa kullanıcıya açıklama
    ocr: str | None = None         # OCR kullanıldıysa kısa özet ("53 görsel · 41 sn")


LOADER_VERSION = "5"               # çıkarma mantığı değişince önbelleği geçersiz kılmak için


def extract_with_info(ext: str, raw: bytes, use_ocr: bool = True) -> Extracted:
    """Metni çıkarır; PDF ve PowerPoint sonuçları diskte önbelleğe alınır.

    Önbellek anahtarı dosyanın SHA-256 özetidir: aynı dosya tekrar yüklense de,
    sunucu yeniden başlasa da OCR (dakikalar sürebilir) bir kez yapılır.
    """
    ext = ext.lower()
    if ext in (".txt", ".md"):
        try:
            return Extracted(raw.decode("utf-8"))
        except UnicodeDecodeError:
            raise LoaderError(400, "Dosya UTF-8 metin olarak okunamadı.", "bad_encoding") from None
    if ext == ".ppt":
        raise LoaderError(415, "Eski .ppt biçimi desteklenmiyor. PowerPoint'te 'Farklı Kaydet' ile .pptx yap.", "unsupported_type")
    if ext == ".doc":
        raise LoaderError(415, "Eski .doc biçimi desteklenmiyor. Word'de 'Farklı Kaydet' ile .docx yap.", "unsupported_type")
    if ext == ".docx":
        return _docx(raw)                               # hızlı; önbelleğe gerek yok
    if ext not in (".pdf", ".pptx"):
        raise LoaderError(415, f"Desteklenmeyen dosya türü ({ext or 'uzantısız'}). "
                               f"Desteklenenler: {', '.join(sorted(SUPPORTED))}", "unsupported_type")

    ocr_on = use_ocr and ocr.status().ok
    path = cache_path(raw, ocr_on)
    if path.exists():
        try:
            return Extracted(**json.loads(path.read_text(encoding="utf-8")))
        except Exception:
            pass                                        # bozuk önbellek → yeniden çıkar
    result = _pdf(raw, ocr_on) if ext == ".pdf" else _pptx(raw, ocr_on)
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(result._asdict(), ensure_ascii=False), encoding="utf-8")
    except OSError:
        pass                                            # önbellek yazılamazsa da çalışmaya devam
    return result


def cache_path(raw: bytes, ocr_on: bool) -> Path:
    digest = hashlib.sha256(raw).hexdigest()[:32]
    return settings.cache_dir / "notes" / f"{digest}-v{LOADER_VERSION}-{'ocr' if ocr_on else 'noocr'}.json"


def _ocr_note(res: "ocr.OcrResult | None") -> str | None:
    if not res or not res.images:
        return None
    read = sum(1 for t in res.texts.values() if t)
    return f"{read}/{res.images} görselden metin okundu · {res.seconds:g} sn"


OCR_MARK = "(görselden okundu, OCR)"


def _pdf(raw: bytes, ocr_on: bool) -> Extracted:
    try:
        from pypdf import PdfReader
    except ImportError:
        raise LoaderError(415, "PDF desteği için 'pip install pypdf' gerekli.", "pdf_unavailable") from None
    try:
        reader = PdfReader(io.BytesIO(raw))
        pages = [(p.extract_text() or "").strip() for p in reader.pages]
    except Exception:
        raise LoaderError(400, "PDF okunamadı (bozuk veya şifreli olabilir).", "bad_pdf") from None

    # Metni çok az olan sayfalar taranmış görüntü olabilir → o sayfaların görsellerini OCR'la
    weak = [i for i, t in enumerate(pages) if len(t) < 100]
    res = None
    if ocr_on and weak:
        blobs = []
        for i in weak:
            try:
                blobs += [(i * 1000 + j, im.data) for j, im in enumerate(reader.pages[i].images)]
            except Exception:
                continue
        res = ocr.ocr_images(blobs)
        for i in weak:
            lines = [l for j in range(1000) if (t := res.texts.get(i * 1000 + j)) for l in t]
            if lines:
                pages[i] = (pages[i] + "\n" + OCR_MARK + "\n" + "\n".join(lines)).strip()

    text = "\n\n".join(f"## Sayfa {i + 1}\n{t}" for i, t in enumerate(pages) if t)
    if len(text.strip()) < 20:
        reason = "" if ocr_on else f" {ocr.status().reason}"
        raise LoaderError(400, "PDF'ten metin çıkarılamadı (taranmış görüntü olabilir)." + reason, "empty_pdf")
    readable = sum(1 for t in pages if len(t) >= 100)
    warning = None
    if readable < len(pages) / 2:
        warning = (f"PDF'in {len(pages)} sayfasından yalnızca {readable} tanesinde yeterli metin var; "
                   "sayfalar taranmış görüntü olabilir.")
        warning += " OCR ile okunanlar eklendi, hatalar olabilir." if res else f" {ocr.status().reason}"
    return Extracted(text, warning, _ocr_note(res))


BULLETS = "•●▪◦‣–-*"


def _shape_lines(shape) -> list[str]:
    """Bir şekilden (grup, metin kutusu, tablo) okunabilir satırlar."""
    from pptx.enum.shapes import MSO_SHAPE_TYPE
    lines: list[str] = []
    if shape.shape_type == MSO_SHAPE_TYPE.GROUP:
        for sub in shape.shapes:
            lines += _shape_lines(sub)
    elif getattr(shape, "has_table", False) and shape.has_table:
        for row in shape.table.rows:
            cells = [c.text.strip().replace("\n", " ") for c in row.cells]
            if any(cells):
                lines.append(" | ".join(cells))
    elif getattr(shape, "has_text_frame", False) and shape.has_text_frame:
        for p in shape.text_frame.paragraphs:
            t = "".join(r.text for r in p.runs).strip()
            if not t:
                continue
            if t[0] in BULLETS:                       # metin kendi madde işaretini taşıyorsa ikinciyi ekleme
                t = "• " + t[1:].lstrip()
            elif p.level or len(shape.text_frame.paragraphs) > 1:
                t = "• " + t
            lines.append(("  " * p.level) + t)
    return lines


def _pictures(shapes) -> list[bytes]:
    """Slayttaki resimler (gruplar ve resim yer tutucuları dahil)."""
    from pptx.enum.shapes import MSO_SHAPE_TYPE
    out = []
    for sh in shapes:
        if sh.shape_type == MSO_SHAPE_TYPE.GROUP:
            out += _pictures(sh.shapes)
            continue
        try:
            out.append(sh.image.blob)
        except Exception:                       # resmi olmayan şekil
            pass
    return out


def _pptx(raw: bytes, ocr_on: bool) -> Extracted:
    try:
        from pptx import Presentation
    except ImportError:
        raise LoaderError(415, "PowerPoint desteği için 'pip install python-pptx' gerekli.", "pptx_unavailable") from None
    try:
        prs = Presentation(io.BytesIO(raw))
    except Exception:
        raise LoaderError(400, "PowerPoint dosyası okunamadı (bozuk veya parola korumalı olabilir).", "bad_pptx") from None

    slides: list[tuple[int, str, list[str]]] = []
    pictures: list[tuple[int, bytes]] = []
    for i, slide in enumerate(prs.slides, 1):
        title_shape = slide.shapes.title
        title = title_shape.text.strip().replace("\n", " ") if title_shape is not None and title_shape.has_text_frame else ""
        body: list[str] = []
        for shape in slide.shapes:
            if title_shape is not None and shape.shape_id == title_shape.shape_id:
                continue
            body += _shape_lines(shape)
        notes = ""
        if slide.has_notes_slide:
            notes = slide.notes_slide.notes_text_frame.text.strip()
        slides.append((i, title, body + ([f"Konuşmacı notu: {notes}"] if notes else [])))
        # Metni az olan slaytlarda yazı büyük ihtimalle resmin içinde. Metni bol slaytlardaki
        # resimler genelde süsleme/fotoğraftır; onları OCR'lamak yalnızca gürültü ekler.
        if sum(len(l) for l in body) < 150:
            pictures += [(i * 100 + j, b) for j, b in enumerate(_pictures(slide.shapes))]

    res = ocr.ocr_images(pictures) if ocr_on and pictures else None
    ocr_lines = {i: [l for j in range(100) if res and (t := res.texts.get(i * 100 + j)) for l in t]
                 for i, _, _ in slides}

    # Alt bilgi temizliği: slaytların yarısından fazlasında tekrar eden satırlar (ders adı,
    # "01 / 30" sayfa numarası, OCR'da okunan logo yazısı vb.) parçaları kirletir ve retrieval'ı yanıltır.
    def key(line: str) -> str:
        return re.sub(r"\d+", "#", line.strip())
    freq = Counter(k for i, _, body in slides for k in {key(l) for l in body + ocr_lines[i]})
    repeated = {k for k, n in freq.items() if len(slides) >= 4 and n > len(slides) / 2}

    # OCR her slaytta köşedeki logoyu biraz farklı okur ("ANKARA BİLİM ilim," / "A ANKARA BİLİM"),
    # bu yüzden yukarıdaki birebir tekrar kontrolü onu yakalamaz. Logo genelde resimde okunan İLK
    # satırdır: ilk iki kelimesi en az 3 slaytta ilk satır olan kısa, büyük harfli OCR satırları atılır.
    def prefix(line: str) -> str:
        return " ".join(re.findall(r"[^\W\d_]{2,}", line.lower())[:2])
    firsts = Counter(prefix(ocr_lines[i][0]) for i, _, _ in slides if ocr_lines[i])
    noisy = {p for p, n in firsts.items() if p.count(" ") and n >= 3}

    def keep(l: str) -> bool:
        return key(l) not in repeated and not re.fullmatch(r"\s*\d{1,3}\s*/\s*\d{1,3}\s*", l)

    def shouty(l: str) -> bool:          # logolar genelde BÜYÜK HARF yazılır, başlıklar değil
        letters = [c for c in l if c.isalpha()]
        return bool(letters) and sum(c.isupper() for c in letters) / len(letters) >= 0.6

    def keep_ocr(l: str) -> bool:
        return keep(l) and not (prefix(l) in noisy and len(l.split()) <= 4 and shouty(l))

    sections, with_text, image_only = [], 0, 0
    for i, title, body in slides:
        body = [l for l in body if keep(l)]
        extra = [l for l in ocr_lines[i] if keep_ocr(l)]
        if not body:
            image_only += 1
        if not title:
            # Başlık yer tutucusu kullanılmamışsa ilk kısa satırı başlık say
            src = body or extra
            first = next((l for l in src if 0 < len(l.lstrip("• ").strip()) <= 90), "")
            if first:
                title = first.lstrip("• ").strip()
                src.remove(first)
        if extra:
            body = body + [OCR_MARK] + extra
        if body:
            with_text += 1
        if title or body:
            sections.append(f"## Slayt {i}: {title}".rstrip(": ") + "\n" + "\n".join(body))
    text = "\n\n".join(sections)
    total = len(slides)
    if len(text.strip()) < 20:
        reason = "" if ocr_on else f" {ocr.status().reason}"
        raise LoaderError(400, "Sunumda metin bulunamadı (slaytlar yalnızca görselden oluşuyor olabilir)." + reason,
                          "empty_pptx")
    warning = None
    if with_text < total / 2:
        warning = (f"Sunumun {total} slaytından yalnızca {with_text} tanesinde okunabilir metin var. "
                   "Slaytların çoğu görsel ağırlıklı; görsellerdeki yazılar okunamadı. ")
        warning += ocr.status().reason if not ocr_on else "OCR da bu görsellerden metin çıkaramadı."
    elif res and image_only >= total / 2:
        warning = ("Bu sunumun metninin çoğu görsellerden OCR ile okundu. Okuma hataları olabilir; "
                   "önemli bilgileri slayttan kontrol et.")
    return Extracted(text, warning, _ocr_note(res))


# ---------- Word (.docx) ----------
W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
DOCX_XML_LIMIT = 60 * 1024 * 1024        # açılmış document.xml üst sınırı (zip bombasına karşı)
# Başlık stil kimlikleri dile göre değişir: "Heading1" (İngilizce Word), "Balk1" (Türkçe Word)
HEADING_STYLE = re.compile(r"^(?:heading|balk|başlık|baslik|titre|überschrift)\s*(\d)$", re.I)


def _w_text(el) -> str:
    """Bir paragraf ya da hücredeki görünen metin (silinmiş izlenen değişiklikler hariç)."""
    out = []
    for n in el.iter():
        if n.tag == W + "t" and n.text:
            out.append(n.text)
        elif n.tag in (W + "tab",):
            out.append(" ")
        elif n.tag in (W + "br", W + "cr"):
            out.append("\n")
    return re.sub(r"[ \t]+", " ", "".join(out)).strip()


def _heading_level(p) -> int:
    ppr = p.find(W + "pPr")
    if ppr is None:
        return 0
    style = ppr.find(W + "pStyle")
    if style is not None:
        val = style.get(W + "val", "")
        if val.lower() == "title":
            return 1
        m = HEADING_STYLE.match(val)
        if m:
            return min(int(m.group(1)), 3)
    lvl = ppr.find(W + "outlineLvl")
    if lvl is not None and (lvl.get(W + "val") or "").isdigit() and int(lvl.get(W + "val")) < 9:
        return min(int(lvl.get(W + "val")) + 1, 3)
    return 0


def _is_list_style(ppr) -> bool:
    """Madde stili paragrafın kendisinde değil stilde tanımlı olabilir (ListBullet, ListeParagraf…)."""
    style = ppr.find(W + "pStyle")
    return style is not None and re.match(r"^(list|liste|madde)", style.get(W + "val", ""), re.I) is not None


def _docx(raw: bytes) -> Extracted:
    try:
        with zipfile.ZipFile(io.BytesIO(raw)) as z:
            info = z.getinfo("word/document.xml")
            if info.file_size > DOCX_XML_LIMIT:
                raise LoaderError(413, "Word belgesinin metni çok büyük.", "too_large")
            root = ET.fromstring(z.read(info))
    except LoaderError:
        raise
    except (zipfile.BadZipFile, KeyError, ET.ParseError):
        raise LoaderError(400, "Word dosyası okunamadı (bozuk veya parola korumalı olabilir).", "bad_docx") from None
    body = root.find(W + "body")
    lines: list[str] = []
    for el in (body if body is not None else []):
        if el.tag == W + "p":
            text = _w_text(el)
            if not text:
                continue
            level = _heading_level(el)
            ppr = el.find(W + "pPr")
            if level:
                lines.append("\n" + "#" * level + " " + text.replace("\n", " "))
            elif ppr is not None and (ppr.find(W + "numPr") is not None or _is_list_style(ppr)):
                lines.append("- " + text)
            else:
                lines.append(text)
        elif el.tag == W + "tbl":
            for tr in el.iter(W + "tr"):
                cells = [_w_text(tc).replace("\n", " ") for tc in tr.findall(W + "tc")]
                if any(cells):
                    lines.append(" | ".join(cells))
            lines.append("")
    text = re.sub(r"\n{3,}", "\n\n", "\n".join(lines)).strip()
    if len(text) < 20:
        raise LoaderError(400, "Word belgesinde metin bulunamadı (yalnızca görsel içeriyor olabilir).", "empty_docx")
    has_images = any(n.startswith("word/media/") for n in zipfile.ZipFile(io.BytesIO(raw)).namelist())
    warning = ("Belgedeki görsellerin içindeki yazılar okunmadı; yalnızca Word metni kullanılıyor."
               if has_images and len(text) < 400 else None)
    return Extracted(text, warning)
