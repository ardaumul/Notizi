"""API / istek katmanı.

Referans mimari: Bileşen 2 / Bölüm 5.2 – API Gateway / istek katmanı
  "Kimlik doğrulama, istek boyutu kontrolü, hız sınırlama ve istek
   doğrulamasını yönetir."
  Slayt 7: "Küçük bir prototipte bu işlevler backend içinde olabilir."
  → Bu projede API Gateway ayrı bir servis değil, bu modüldür (gerekçe: tek
    kullanıcılı yerel prototip; ayrı servis ek karmaşıklık getirir).

Model çağrılmadan ÖNCE uygulananlar:
  - Boş / aşırı uzun girdi, dosya türü (.txt .md .pdf .pptx .docx) ve boyut kontrolü (REQ-06)
  - Hız sınırlama (dakikada RATE_LIMIT_PER_MIN istek)
  - Kişisel veri maskeleme: e-posta, telefon, TC kimlik no (REQ-10)
"""
from __future__ import annotations

import json
from pathlib import Path

from fastapi import APIRouter, File, HTTPException, Request, UploadFile
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import JSONResponse

from pydantic import ValidationError

from ..config import settings
from ..context import ocr
from ..context.loaders import SUPPORTED, Extracted, LoaderError, cache_path, extract_text, extract_with_info
from ..context.manager import Document
from ..gateway.base import ProviderError
from ..gateway.gateway import build_providers
from ..modes import MODES, parse_options
from ..orchestrator.orchestrator import available_versions, load_template
from ..pipeline import StudyPipeline
from ..security.pii import mask_pii
from ..security.ratelimit import RateLimiter
from ..tracing import Trace
from .schemas import RunRequest, RunResponse

router = APIRouter(prefix="/api")

ALLOWED_UPLOAD_EXT = SUPPORTED
PROVIDER_ERROR_STATUS = {"timeout": 504, "quota": 429, "auth": 503, "missing_key": 503,
                         "overloaded": 503, "unavailable": 503, "bad_request": 502, "empty": 502}
limiter = RateLimiter(settings.rate_limit_per_min)


def _error(status: int, message: str, kind: str, trace: Trace | None = None,
           detail: str = "", info: dict | None = None) -> JSONResponse:
    body = {"error": message, "kind": kind}
    if detail:
        body["detail"] = detail
    if info:
        body["info"] = info
    if trace is not None:
        body["trace"] = trace.to_dict()
    return JSONResponse(status_code=status, content=body)


def get_pipeline(request: Request) -> StudyPipeline:
    """Sağlayıcıları ilk istekte kurar ve uygulama boyunca yeniden kullanır."""
    app = request.app
    if getattr(app.state, "pipeline", None) is None:
        override = getattr(app.state, "provider_override", None)
        if override is not None:
            app.state.pipeline = StudyPipeline(settings, override)
        else:
            providers, skipped = build_providers(settings)
            app.state.pipeline = StudyPipeline(settings, providers, skipped)
    return app.state.pipeline


def _model_name(spec: str) -> str:
    name, _, model = spec.partition(":")
    return model or {"gemini": settings.gemini_model, "claude": settings.claude_model,
                     "ollama": settings.ollama_model}.get(name, name)


@router.get("/health")
def health() -> dict:
    # API anahtarları ASLA yanıtta yer almaz; yalnızca tanımlı olup olmadıkları söylenir.
    keys = {"gemini": bool(settings.gemini_api_key), "claude": bool(settings.anthropic_api_key),
            "ollama": True, "mock": True}
    return {"status": "ok", "provider": settings.llm_provider,
            "model": _model_name(settings.llm_provider),
            "fallback": [f"{p.partition(':')[0]}/{_model_name(p)}" for p in settings.llm_fallback],
            "prompt_version": settings.prompt_version,
            "api_key_configured": keys.get(settings.llm_provider, False),
            "prompt_versions": {m: available_versions(m) for m in MODES},
            "limits": {"max_note_chars": settings.max_note_chars,
                       "max_upload_mb": settings.max_upload_bytes // 1_000_000},
            "ocr": {"ok": ocr.status().ok, "reason": ocr.status().reason}}


def _note_files() -> dict[str, Path]:
    """data/notes içindeki desteklenen dosyalar (yol geçişine karşı beyaz liste)."""
    return {p.name: p for p in sorted(settings.notes_dir.iterdir())
            if p.is_file() and p.suffix.lower() in SUPPORTED and not p.name.startswith((".", "~$"))}


_extracted: dict[tuple[str, float], Extracted] = {}


def load_note(p: Path) -> Extracted:
    """Metin çıkarma sonucu dosya değişmedikçe bellekte tutulur (mtime anahtarın parçası);
    PDF/PowerPoint sonuçları ayrıca diskte önbelleklenir (loaders.extract_with_info)."""
    k = (str(p), p.stat().st_mtime)
    if k not in _extracted:
        _extracted[k] = extract_with_info(p.suffix.lower(), p.read_bytes())
    return _extracted[k]


def _peek(p: Path) -> Extracted | None:
    """Listeleme için: yalnızca hazır olan sonucu döndür, OCR'ı listeleme sırasında başlatma."""
    k = (str(p), p.stat().st_mtime)
    if k in _extracted:
        return _extracted[k]
    if p.suffix.lower() in (".md", ".txt"):
        return load_note(p)
    if cache_path(p.read_bytes(), ocr.status().ok).exists():
        return load_note(p)                          # disk önbelleğinden okunur, hızlı
    return None


@router.get("/notes/samples")
def list_samples() -> list[dict]:
    out = []
    for name, p in _note_files().items():
        item = {"name": name, "type": p.suffix.lower().lstrip("."), "bytes": p.stat().st_size,
                "chars": None, "warning": None, "ocr": None}
        try:
            ex = _peek(p)
        except LoaderError as e:
            item["warning"] = e.message
        else:
            if ex:
                item.update(chars=len(ex.text), warning=ex.warning, ocr=ex.ocr)
        out.append(item)
    return out


@router.get("/notes/samples/{name}")
def get_sample(name: str) -> dict:
    p = _note_files().get(name)
    if p is None:
        raise HTTPException(404, "Örnek not bulunamadı.")
    try:
        ex = load_note(p)
    except LoaderError as e:
        return _error(e.status, e.message, e.kind)
    return {"name": name, "text": ex.text, "warning": ex.warning, "ocr": ex.ocr}


@router.post("/notes/upload")
async def upload_note(file: UploadFile = File(...)):
    name = file.filename or ""
    ext = name[name.rfind("."):].lower() if "." in name else ""
    if ext not in ALLOWED_UPLOAD_EXT:
        try:
            extract_text(ext, b"")             # anlaşılır 415 mesajı (ör. eski .ppt için öneri)
        except LoaderError as e:
            return _error(e.status, e.message, e.kind)
    raw = await file.read(settings.max_upload_bytes + 1)
    if len(raw) > settings.max_upload_bytes:
        return _error(413, f"Dosya çok büyük (en fazla {settings.max_upload_bytes // 1_000_000} MB).", "too_large")
    try:
        # Context Manager › doküman yükleyiciler (+ OCR). OCR dakikalar sürebilir: iş parçacığında
        # çalıştırılır ki sunucu bu sırada başka isteklere (ör. /api/health) cevap verebilsin.
        ex = await run_in_threadpool(extract_with_info, ext, raw)
    except LoaderError as e:
        return _error(e.status, e.message, e.kind)
    return {"name": name, "text": ex.text, "chars": len(ex.text), "warning": ex.warning, "ocr": ex.ocr}


@router.get("/eval/results")
def eval_results() -> list[dict]:
    """eval/run_eval.py'nin ürettiği özetler (arayüzdeki Değerlendirme sekmesi için)."""
    out = []
    for p in sorted(settings.eval_results_dir.glob("*.summary.json"), reverse=True)[:30]:
        try:
            out.append(json.loads(p.read_text(encoding="utf-8")))
        except (OSError, ValueError):
            continue
    return out


@router.post("/run", response_model=RunResponse)
def run(body: RunRequest, request: Request):
    trace = Trace()

    # ---- 2 · API / istek katmanı: doğrulama ve koruma (model çağrılmadan önce) ----
    try:
        with trace.step("api") as st:
            ok, wait = limiter.allow(request.client.host if request.client else "local")
            if not ok:
                raise _Reject(429, f"Çok hızlı istek gönderiyorsun. {wait} sn sonra tekrar dene.", "rate_limited")
            docs = [(d.name.strip() or f"Not {i}", d.text) for i, d in enumerate(body.documents or [], 1)
                    if d.text.strip()] or [("", body.note_text or "")]
            user_input = (body.input or "").strip()
            total = sum(len(t) for _, t in docs)
            st.detail.update(mod=body.mode, not_karakter=total, girdi_karakter=len(user_input),
                             **({"not_sayisi": len(docs)} if len(docs) > 1 else {}))
            if not any(t.strip() for _, t in docs):
                raise _Reject(400, "Not metni boş. Bir not seç, yükle veya yapıştır.", "empty_note")
            if total > settings.max_note_chars:
                raise _Reject(413, f"Notlar çok uzun ({total:,} karakter). "
                                   f"Sınır: {settings.max_note_chars:,}. Daha az not seç.", "note_too_long")
            if len(user_input) > settings.max_input_chars:
                raise _Reject(413, "Soru/girdi çok uzun.", "input_too_long")
            spec = MODES[body.mode]
            if spec.input_required and not user_input:
                raise _Reject(400, "Bu mod için bir soru veya kavram yazmalısın.", "empty_input")
            raw_opts = dict(body.options)
            if body.mode == "quiz" and user_input.isdigit() and "count" not in raw_opts:
                raw_opts["count"], user_input = int(user_input), ""     # eski istemci: girdi = soru sayısı
            try:
                opts = parse_options(body.mode, raw_opts)
            except ValidationError as e:
                first = e.errors()[0]
                where = ".".join(map(str, first["loc"])) or "seçenekler"
                raise _Reject(400, f"Geçersiz seçenek ({where}): {first['msg']}", "bad_options") from None
            if body.mode == "tutor" and opts.history and opts.history[-1].role == "tutor" and not user_input:
                raise _Reject(400, "Cevabını yaz; bilmiyorsan \"bilmiyorum\" yazabilirsin.", "empty_input")
            st.detail["secenekler"] = opts.model_dump(exclude={"history"}) or "yok"
            if body.prompt_version:
                try:
                    load_template(body.mode, body.prompt_version)
                except FileNotFoundError:
                    raise _Reject(400, f"Prompt sürümü bulunamadı: {body.prompt_version}",
                                  "bad_prompt_version") from None
            if settings.mask_pii:
                masked: dict[str, int] = {}
                masked_docs = []
                for name, text in docs:
                    text, m = mask_pii(text)
                    masked_docs.append((name, text))
                    for k, v in m.items():
                        masked[k] = masked.get(k, 0) + v
                docs = masked_docs
                user_input, m = mask_pii(user_input)
                for k, v in m.items():
                    masked[k] = masked.get(k, 0) + v
                if getattr(opts, "topic", ""):
                    opts.topic, m = mask_pii(opts.topic)
                    for k, v in m.items():
                        masked[k] = masked.get(k, 0) + v
                for t in getattr(opts, "history", []):
                    t.text, m = mask_pii(t.text)
                    for k, v in m.items():
                        masked[k] = masked.get(k, 0) + v
                st.detail["maskelenen"] = masked or "yok"
            note = docs[0][1] if len(docs) == 1 and not docs[0][0] else [Document(n, t) for n, t in docs]
    except _Reject as r:
        return _error(r.status, r.message, r.kind, trace)

    # ---- 3–8 · Backend akışı ----
    try:
        pipeline = get_pipeline(request)
        result = pipeline.run(body.mode, note, user_input, trace, body.prompt_version, opts)
    except ProviderError as err:
        return _error(PROVIDER_ERROR_STATUS.get(err.kind, 502), str(err), err.kind, trace, err.detail, err.info)

    return RunResponse(mode=body.mode, output=result.output, data=result.data,
                       warnings=result.warnings, meta=result.meta, citations=result.citations,
                       sources=result.sources, answered=result.answered, trace=trace.to_dict())


class _Reject(Exception):
    def __init__(self, status: int, message: str, kind: str):
        self.status, self.message, self.kind = status, message, kind
