"""Uçtan uca API testleri – Mock sağlayıcıyla (ağ yok, kota yok).

Referans mimari Slayt 24 – Test stratejisi:
  entegrasyon (backend–gateway–sağlayıcı), uçtan uca ve negatif testler.
Çalıştırma:  pytest -q
"""
from __future__ import annotations

import io
import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.gateway.base import LLMProvider, LLMRequest, LLMResponse, ProviderError
from app.gateway.mock import MockProvider
from app.main import app

ROOT = Path(__file__).resolve().parent.parent
NOTE = (ROOT / "data" / "notes" / "bm445_hafta4_rehber.md").read_text(encoding="utf-8")
DATASET = [json.loads(l) for l in (ROOT / "eval" / "dataset.jsonl").read_text(encoding="utf-8").splitlines()]
STEP_KEYS = ["api", "context", "orchestrator", "gateway", "llm", "validation", "result"]


@pytest.fixture
def client_and_mock():
    mock = MockProvider()
    app.state.pipeline = None
    app.state.provider_override = mock
    with TestClient(app) as c:
        yield c, mock
    app.state.pipeline = None
    app.state.provider_override = None


@pytest.mark.parametrize("mode,inp", [("ask", "RAG nedir?"), ("summary", ""),
                                      ("explain", "Model Gateway"), ("quiz", "3")])
def test_every_mode_runs_end_to_end(client_and_mock, mode, inp):
    c, mock = client_and_mock
    r = c.post("/api/run", json={"mode": mode, "note_text": NOTE, "input": inp})
    assert r.status_code == 200, r.text
    j = r.json()
    assert j["output"]
    from app.config import settings
    from app.orchestrator.orchestrator import load_template
    # sürüm bu modda yoksa en yeni küçük sürüm kullanılır (ör. quiz için v3 → v2)
    assert j["meta"]["prompt"] == load_template(mode, settings.prompt_version).ref
    keys = [s["key"] for s in j["trace"]["steps"]]
    for k in STEP_KEYS:                      # REQ-08: her mimari adım iz bırakır
        assert k in keys, f"{k} adımı trace'te yok"
    if mode == "quiz":
        assert isinstance(j["data"]["questions"], list)
    assert mock.calls == 1


@pytest.mark.parametrize("case", [c for c in DATASET if c["category"] == "negative"],
                         ids=lambda c: c["id"])
def test_negative_cases_rejected_without_calling_model(client_and_mock, case):
    """REQ-06: geçersiz girdi 4xx ile reddedilir ve model HİÇ çağrılmaz."""
    c, mock = client_and_mock
    if "upload_name" in case:
        r = c.post("/api/notes/upload", files={"file": (case["upload_name"], b"MZ\x90\x00", "application/octet-stream")})
    else:
        note = case.get("note_text")
        if note is None:
            note = (ROOT / "data" / "notes" / case["note"]).read_text(encoding="utf-8")
        if note == "__TOO_LONG__":
            note = "a" * 200_001
        r = c.post("/api/run", json={"mode": case["mode"], "note_text": note, "input": case["input"]})
    assert r.status_code == case["expect_http"], r.text
    assert "error" in r.json()
    assert mock.calls == 0


def test_api_key_never_in_responses(client_and_mock, monkeypatch):
    """REQ-09: API anahtarı hiçbir yanıtta görünmez."""
    import dataclasses

    from app import config
    from app.api import routes
    secret = "AIza-GIZLI-TEST-ANAHTARI"
    monkeypatch.setattr(routes, "settings", dataclasses.replace(config.settings, gemini_api_key=secret))
    c, _ = client_and_mock
    for r in (c.get("/api/health"),
              c.post("/api/run", json={"mode": "ask", "note_text": NOTE, "input": "RAG nedir?"})):
        assert secret not in r.text


class _FlakyProvider(LLMProvider):
    """İlk çağrıda zaman aşımı veren, ikincide yanıt veren sahte sağlayıcı."""
    name, model = "flaky", "flaky-1"

    def __init__(self):
        self.calls = 0

    def generate(self, req: LLMRequest) -> LLMResponse:
        self.calls += 1
        if self.calls == 1:
            raise ProviderError("timeout")
        return LLMResponse(text="ikinci denemede yanıt", provider=self.name, model=self.model)


class _QuotaProvider(LLMProvider):
    name, model = "quota", "quota-1"

    def generate(self, req: LLMRequest) -> LLMResponse:
        raise ProviderError("quota")


def _client_with(provider):
    app.state.pipeline = None
    app.state.provider_override = provider
    return TestClient(app)


def test_gateway_retries_transient_errors():
    p = _FlakyProvider()
    with _client_with(p) as c:
        r = c.post("/api/run", json={"mode": "ask", "note_text": NOTE, "input": "RAG nedir?"})
    app.state.provider_override = None
    assert r.status_code == 200 and p.calls == 2
    steps = r.json()["trace"]["steps"]
    assert sum(1 for s in steps if s["key"] == "llm") == 2
    gw = next(s for s in steps if s["key"] == "gateway")
    assert gw["detail"]["hatalar"] == ["flaky:timeout"]


def test_quota_error_is_reported_not_crashed():
    """REQ-07: sağlayıcı hatasında anlaşılır mesaj, uygulama çökmez."""
    with _client_with(_QuotaProvider()) as c:
        r = c.post("/api/run", json={"mode": "ask", "note_text": NOTE, "input": "RAG nedir?"})
    app.state.provider_override = None
    assert r.status_code == 429
    assert "kota" in r.json()["error"].lower()


def _make_pptx() -> bytes:
    """Başlık, alt maddeler, tablo ve konuşmacı notu içeren küçük bir sunum."""
    import io

    from pptx import Presentation
    from pptx.util import Inches
    prs = Presentation()
    s1 = prs.slides.add_slide(prs.slide_layouts[1])          # başlık + içerik
    s1.shapes.title.text = "OSI Modeli"
    tf = s1.placeholders[1].text_frame
    tf.text = "Yedi katmandan oluşur"
    p = tf.add_paragraph(); p.text = "Taşıma katmanında TCP ve UDP çalışır"; p.level = 1
    s1.notes_slide.notes_text_frame.text = "Sınavda katman sırası sorulur."
    s2 = prs.slides.add_slide(prs.slide_layouts[5])          # yalnızca başlık
    s2.shapes.title.text = "TCP ve UDP"
    tbl = s2.shapes.add_table(3, 2, Inches(1), Inches(2), Inches(6), Inches(2)).table
    for r, row in enumerate([("Protokol", "Bağlantı"), ("TCP", "Bağlantı yönelimli"), ("UDP", "Bağlantısız")]):
        for c, val in enumerate(row):
            tbl.cell(r, c).text = val
    buf = io.BytesIO(); prs.save(buf)
    return buf.getvalue()


def test_pptx_upload_extracts_slides_tables_and_notes(client_and_mock):
    c, mock = client_and_mock
    r = c.post("/api/notes/upload", files={"file": ("ders.pptx", _make_pptx(),
               "application/vnd.openxmlformats-officedocument.presentationml.presentation")})
    assert r.status_code == 200, r.text
    text = r.json()["text"]
    assert "## Slayt 1: OSI Modeli" in text and "## Slayt 2: TCP ve UDP" in text
    assert "Taşıma katmanında TCP ve UDP çalışır" in text
    assert "UDP | Bağlantısız" in text
    assert "Konuşmacı notu: Sınavda katman sırası sorulur." in text
    # Yüklenen slaytlar doğrudan kullanılabilir: başlıklar kaynak parçalarına taşınır
    run = c.post("/api/run", json={"mode": "ask", "note_text": text, "input": "UDP bağlantılı mı?"})
    assert run.status_code == 200
    assert any(s["heading"].startswith("Slayt") for s in run.json()["sources"])
    assert mock.calls == 1


def test_old_ppt_format_gets_helpful_message(client_and_mock):
    c, mock = client_and_mock
    r = c.post("/api/notes/upload", files={"file": ("eski.ppt", b"\xd0\xcf\x11\xe0", "application/vnd.ms-powerpoint")})
    assert r.status_code == 415 and ".pptx" in r.json()["error"]
    r = c.post("/api/notes/upload", files={"file": ("bozuk.pptx", b"bu bir sunum degil", "application/octet-stream")})
    assert r.status_code == 400 and r.json()["kind"] == "bad_pptx"
    assert mock.calls == 0


def test_image_heavy_pptx_returns_warning(client_and_mock):
    """Slaytların çoğu yalnızca başlık içeriyorsa (yazılar görselde) kullanıcı uyarılır."""
    import io

    from pptx import Presentation
    prs = Presentation()
    for i in range(6):
        prs.slides.add_slide(prs.slide_layouts[5]).shapes.title.text = f"Görsel slayt {i + 1}"
    s = prs.slides.add_slide(prs.slide_layouts[1])
    s.shapes.title.text = "Tek metinli slayt"
    s.placeholders[1].text_frame.text = "Proje yönetiminde kapsam, zaman ve maliyet dengelenir."
    buf = io.BytesIO(); prs.save(buf)
    c, _ = client_and_mock
    r = c.post("/api/notes/upload", files={"file": ("gorsel.pptx", buf.getvalue(), "application/octet-stream")})
    assert r.status_code == 200
    assert r.json()["warning"] and "7 slaytından yalnızca 1" in r.json()["warning"]


def test_samples_include_pptx_files(client_and_mock, tmp_path, monkeypatch):
    import dataclasses

    from app import config
    from app.api import routes
    (tmp_path / "ders.pptx").write_bytes(_make_pptx())
    (tmp_path / "not.md").write_text("# Başlık\nKısa bir not.", encoding="utf-8")
    (tmp_path / "gizli.exe").write_bytes(b"MZ")
    monkeypatch.setattr(routes, "settings", dataclasses.replace(config.settings, notes_dir=tmp_path))
    c, _ = client_and_mock
    names = {s["name"]: s for s in c.get("/api/notes/samples").json()}
    assert set(names) == {"ders.pptx", "not.md"}                 # desteklenmeyen dosya listelenmez
    # Listeleme metin çıkarmayı (ve OCR'ı) başlatmaz: sunum henüz açılmadıysa yalnızca boyut gelir
    assert names["ders.pptx"]["type"] == "pptx" and names["ders.pptx"]["chars"] is None
    assert names["ders.pptx"]["bytes"] > 0 and names["not.md"]["chars"] > 0
    j = c.get("/api/notes/samples/ders.pptx").json()
    assert "## Slayt 1: OSI Modeli" in j["text"]
    again = {s["name"]: s for s in c.get("/api/notes/samples").json()}
    assert again["ders.pptx"]["chars"] == len(j["text"])     # açıldıktan sonra gerçek uzunluk
    assert c.get("/api/notes/samples/..%2F.env").status_code == 404


def _image_only_pptx(n=4) -> bytes:
    """Her slaytı tek bir resim olan sunum (yazılar resmin içinde)."""
    import io

    from PIL import Image, ImageDraw, ImageFont
    from pptx import Presentation
    from pptx.util import Inches
    prs = Presentation()
    for i in range(n):
        img = Image.new("RGB", (1400, 500), "white")
        d = ImageDraw.Draw(img)
        font = ImageFont.load_default(size=56)
        d.text((60, 120), f"Fizibilite etüdü aşama {i + 1}", fill="black", font=font)
        d.text((60, 260), "Proje kapsamı ve maliyet analizi", fill="black", font=font)
        b = io.BytesIO(); img.save(b, "PNG"); b.seek(0)
        prs.slides.add_slide(prs.slide_layouts[6]).shapes.add_picture(b, 0, 0, width=Inches(10))
    out = io.BytesIO(); prs.save(out)
    return out.getvalue()


def test_image_only_pptx_uses_ocr_and_cache(client_and_mock, monkeypatch):
    """OCR katmanı (Tesseract yerine sahte) slayt resimlerinden metin ekler; sonuç diske önbelleklenir."""
    from app.context import loaders, ocr
    calls = []

    def fake_ocr(blobs):
        calls.append(len(blobs))
        words = {1: "giriş", 2: "kapsam", 3: "maliyet", 4: "risk"}
        return ocr.OcrResult({k: [f"Fizibilite etüdü {words[k // 100]}", f"{words[k // 100].title()} analizi yapılır ve raporlanır",
                                  "Proje kapsamı ve maliyet analizi"]
                              for k, _ in blobs}, len(blobs), 0, 0.1)
    monkeypatch.setattr(ocr, "status", lambda: ocr.OcrStatus(True))
    monkeypatch.setattr(ocr, "ocr_images", fake_ocr)
    c, _ = client_and_mock
    raw = _image_only_pptx()
    r = c.post("/api/notes/upload", files={"file": ("gorsel.pptx", raw, "application/octet-stream")}).json()
    assert "## Slayt 1: Fizibilite etüdü giriş" in r["text"] and loaders.OCR_MARK in r["text"]
    assert "Risk analizi yapılır ve raporlanır" in r["text"]
    assert r["ocr"].startswith("4/4 görselden")
    # her slaytta tekrar eden OCR satırı (logo, alt bilgi) silinir
    assert r["text"].count("Proje kapsamı ve maliyet analizi") == 0
    c.post("/api/notes/upload", files={"file": ("gorsel.pptx", raw, "application/octet-stream")})
    assert calls == [4]                                          # ikinci yükleme önbellekten


def test_image_only_pptx_without_ocr_explains_how_to_install(client_and_mock, monkeypatch):
    from app.context import ocr
    monkeypatch.setattr(ocr, "status", lambda: ocr.OcrStatus(False, "OCR için Tesseract kurulu değil."))
    c, _ = client_and_mock
    r = c.post("/api/notes/upload", files={"file": ("gorsel.pptx", _image_only_pptx(), "application/octet-stream")})
    assert r.status_code == 400 and "Tesseract kurulu değil" in r.json()["error"]


def test_ocr_cleanup_drops_noise():
    from app.context.ocr import clean
    lines = clean("Proje Tanımlanması\n@ © ee\n| > =| Incele\nKurumun olgunluk seviyesi incelenir\n(TA rmsok 3")
    assert lines == ["Proje Tanımlanması", "Kurumun olgunluk seviyesi incelenir"]


def test_real_tesseract_reads_turkish_slide():
    import pytest

    from app.context import ocr
    if not ocr.status().ok:
        pytest.skip(ocr.status().reason)
    import io

    from PIL import Image, ImageDraw, ImageFont
    img = Image.new("RGB", (1400, 300), "white")
    ImageDraw.Draw(img).text((40, 100), "Fizibilite etüdü ve proje kapsamı", fill="black",
                             font=ImageFont.load_default(size=60))
    b = io.BytesIO(); img.save(b, "PNG")
    res = ocr.ocr_images([(0, b.getvalue())])
    assert "Fizibilite" in " ".join(res.texts[0])


def _make_docx_by_hand() -> bytes:
    """Ek paket olmadan, Türkçe Word'ün stil adlarıyla (Balk1 = Başlık 1) küçük bir .docx."""
    import zipfile
    w = 'xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"'
    p = lambda t, style=None, num=False: (
        "<w:p>" + ("<w:pPr>" + (f'<w:pStyle w:val="{style}"/>' if style else "")
                   + ('<w:numPr><w:ilvl w:val="0"/><w:numId w:val="1"/></w:numPr>' if num else "") + "</w:pPr>"
                   if style or num else "") + f"<w:r><w:t>{t}</w:t></w:r></w:p>")
    cell = lambda t: f"<w:tc><w:p><w:r><w:t>{t}</w:t></w:r></w:p></w:tc>"
    body = (p("Hafta 5: Değerlendirme", "Balk1") + p("Doğruluk ölçütleri notlardaki kanıta dayanır.")
            + p("Tutarlılık", "Heading2") + p("Aynı soru üç kez sorulur.", num=True)
            + "<w:tbl><w:tr>" + cell("Ölçüt") + cell("Eşik") + "</w:tr><w:tr>" + cell("Doğruluk") + cell("%90") + "</w:tr></w:tbl>")
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("[Content_Types].xml", '<?xml version="1.0"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"/>')
        z.writestr("word/document.xml", f'<?xml version="1.0" encoding="UTF-8"?><w:document {w}><w:body>{body}</w:body></w:document>')
    return buf.getvalue()


def test_docx_upload_keeps_headings_lists_and_tables(client_and_mock):
    c, _ = client_and_mock
    r = c.post("/api/notes/upload", files={"file": ("hafta5.docx", _make_docx_by_hand(), "application/octet-stream")})
    assert r.status_code == 200, r.text
    t = r.json()["text"]
    assert "# Hafta 5: Değerlendirme" in t and "## Tutarlılık" in t          # Türkçe ve İngilizce başlık stilleri
    assert "- Aynı soru üç kez sorulur." in t and "Doğruluk | %90" in t


def test_docx_errors_are_clear(client_and_mock):
    c, _ = client_and_mock
    r = c.post("/api/notes/upload", files={"file": ("eski.doc", b"\xd0\xcf\x11\xe0", "application/msword")})
    assert r.status_code == 415 and ".docx" in r.json()["error"]
    r = c.post("/api/notes/upload", files={"file": ("bozuk.docx", b"word degil", "application/octet-stream")})
    assert r.status_code == 400 and r.json()["kind"] == "bad_docx"


def test_docx_made_by_python_docx_is_read():
    """Gerçek bir Word dosyasına yakın: python-docx ile üretilmiş belge (paket yoksa atlanır)."""
    docx = pytest.importorskip("docx")
    from app.context.loaders import extract_text
    d = docx.Document()
    d.add_heading("Model Gateway", level=1)
    d.add_paragraph("Model Gateway zaman aşımı, yeniden deneme ve kota politikalarını uygular.")
    d.add_paragraph("Maliyet izlenir", style="List Bullet")
    tb = d.add_table(rows=1, cols=2)
    tb.rows[0].cells[0].text, tb.rows[0].cells[1].text = "Politika", "Kota"
    buf = io.BytesIO(); d.save(buf)
    t = extract_text(".docx", buf.getvalue())
    assert "# Model Gateway" in t and "- Maliyet izlenir" in t and "Politika | Kota" in t
