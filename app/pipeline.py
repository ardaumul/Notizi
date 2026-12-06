"""Uçtan uca istek akışı (backend servisleri).

Referans mimari: Bileşen 3 – Backend servisleri ve "İstek akışı: baştan sona"
  Kullanıcı → Arayüz → API + Backend → Prompt + Bağlam → Model Gateway →
  LLM → Çıktı kontrolü → Yanıt biçimlendirme

Bu dosya yalnızca adımları SIRAYLA çağırır; her adımın işi kendi modülündedir.
Sunumda "mimari kodda nerede?" sorusunun cevabı bu dosyadır.
"""
from __future__ import annotations

import hashlib
import json
import time
from collections import OrderedDict
from dataclasses import dataclass, replace
from typing import Any, Sequence

from .config import Settings
from .context.manager import ContextManager, Document
from .gateway.base import LLMProvider
from .gateway.gateway import ModelGateway
from .modes import MODES
from .orchestrator.orchestrator import PromptOrchestrator
from .tracing import Trace
from .validation.validator import SCHEMAS, OutputValidator

RETRY_NOTE = ("\n\nÖNCEKİ ÇIKTIN İSTENENE UYMADI: {err}\n"
              "Aynı görevi yeniden yap; istenen sayı ve türe uy ve YALNIZCA şemaya uyan geçerli JSON döndür.")


CACHED_MODES = ("map", "summary")     # aynı nottan aynı harita/özet beklenir; quiz ve kartlar her seferinde yenilenir


class ResponseCache:
    """Bellek içi, süreli cevap önbelleği. Aynı not + mod + girdi + seçenek + prompt sürümü
    için modeli tekrar çağırmaz: kota ve sağlayıcı yoğunluğuna (HTTP 503) daha az maruz kalınır."""

    def __init__(self, minutes: int, size: int = 64):
        self.ttl, self.size = minutes * 60, size
        self._items: OrderedDict[str, tuple[float, "PipelineResult"]] = OrderedDict()

    @staticmethod
    def key(*parts: Any) -> str:
        return hashlib.sha256(json.dumps(parts, ensure_ascii=False, sort_keys=True, default=str).encode()).hexdigest()

    def get(self, key: str) -> "PipelineResult | None":
        hit = self._items.get(key)
        if not hit or time.time() - hit[0] > self.ttl:
            self._items.pop(key, None)
            return None
        self._items.move_to_end(key)
        return hit[1]

    def put(self, key: str, value: "PipelineResult") -> None:
        if self.ttl <= 0:
            return
        self._items[key] = (time.time(), value)
        self._items.move_to_end(key)
        while len(self._items) > self.size:
            self._items.popitem(last=False)


def context_query(mode: str, user_input: str, opts: Any) -> str:
    """Retrieval sorgusu: soru/kavram/odak konu; öğretmen modunda son soru ve cevap."""
    if mode == "tutor":
        recent = [t.text for t in getattr(opts, "history", [])[-2:]]
        return " ".join([getattr(opts, "topic", ""), user_input, *recent]).strip()
    return user_input


@dataclass
class PipelineResult:
    output: str
    data: Any
    warnings: list[str]
    meta: dict[str, Any]
    citations: list[dict]
    sources: list[dict]
    answered: bool


class StudyPipeline:
    def __init__(self, settings: Settings, providers: LLMProvider | list[LLMProvider],
                 skipped: list[str] | None = None):
        self.context = ContextManager(settings.max_context_chars, settings.chunk_chars, settings.top_k)
        self.orchestrator = PromptOrchestrator(settings.prompt_version)
        self.gateway = ModelGateway(providers, settings.llm_max_retries, skipped,
                                    overload_retries=settings.llm_overload_retries)
        self.cache = ResponseCache(settings.response_cache_min)
        self.validator = OutputValidator()

    def run(self, mode: str, note: str | Sequence[Document], user_input: str, trace: Trace,
            prompt_version: str | None = None, options: Any = None) -> PipelineResult:
        spec = MODES[mode]
        opts = options if options is not None else spec.options()
        cache_key = None
        if mode in CACHED_MODES:
            notes = note if isinstance(note, str) else [(d.name, d.text) for d in note]
            cache_key = ResponseCache.key(mode, notes, user_input, opts.model_dump(),
                                          prompt_version or self.orchestrator.version,
                                          [f"{p.name}/{p.model}" for p in self.gateway.providers],
                                          self.orchestrator.temperature_override)
            cached = self.cache.get(cache_key)
            if cached:
                with trace.step("gateway") as st:
                    st.detail.update(onbellek="aynı istek az önce cevaplandı; model çağrılmadı")
                return replace(cached, meta={**cached.meta, "cached": True, "input_tokens": 0, "output_tokens": 0,
                                             "estimated_cost_usd": 0})
        # 4 · Context manager: notu (veya notları) parçala, ilgili parçaları seç
        ctx = self.context.prepare(note, mode, context_query(mode, user_input, opts), trace, spec.context)
        # 3 · Prompt orchestrator: talimat + seçenek kuralları + bağlam + girdi birleşir
        req, tpl = self.orchestrator.build(mode, ctx.text, user_input, trace, prompt_version, opts)
        if req.json_mode and mode in SCHEMAS:
            req = replace(req, json_schema=SCHEMAS[mode].model_json_schema())
        # 5–6 · Model gateway → LLM servisi
        resp = self.gateway.generate(req, trace)
        # 7 · Çıktı doğrulama (kanıt kilidi, şema, sızıntı)
        validated = self.validator.validate(mode, resp.text, ctx.chunks, req.system, trace, user_input, opts)
        tokens_in, tokens_out = resp.input_tokens, resp.output_tokens
        c_read, c_write, cost = resp.cache_read_tokens, resp.cache_write_tokens, self.gateway.estimate_cost(resp)
        problem = validated.schema_error or validated.constraint_error
        if problem:                       # yalnızca 1 kez yeniden üretim (maliyet sınırı)
            req2 = replace(req, user=req.user + RETRY_NOTE.format(err=problem))
            resp = self.gateway.generate(req2, trace)
            retry = self.validator.validate(mode, resp.text, ctx.chunks, req.system, trace, user_input, opts)
            # İkinci deneme şemayı bozduysa ilk (şeması geçerli) çıktı korunur
            if not (retry.schema_error and not validated.schema_error):
                validated = retry
            tokens_in += resp.input_tokens
            tokens_out += resp.output_tokens
            c_read += resp.cache_read_tokens
            c_write += resp.cache_write_tokens
            cost += self.gateway.estimate_cost(resp)

        # 8 · Sonuç ve kaynaklar
        with trace.step("result") as st:
            cited = {c.chunk_id for c in validated.citations if c.chunk_id}
            sources = [{"id": c.id, "heading": c.heading, "text": c.text, "cited": c.id in cited,
                        "doc": c.doc} for c in ctx.selected]
            primary = self.gateway.providers[0]
            meta = {"provider": resp.provider, "model": resp.model, "prompt": tpl.ref,
                    "fallback_used": resp.provider != primary.name,
                    "input_tokens": tokens_in, "output_tokens": tokens_out,
                    "cache_read_tokens": c_read, "cache_write_tokens": c_write,
                    "estimated_cost_usd": round(cost, 6),
                    "context_method": ctx.method, "grounding": validated.grounding}
            st.detail.update(kaynak_parca=len(sources), atif_yapilan=sorted(cited),
                             dogrulama=validated.grounding, uyari=len(validated.warnings))
        result = PipelineResult(validated.text, validated.data, validated.warnings, meta,
                                [c.to_dict() for c in validated.citations], sources, validated.answered)
        if cache_key and not validated.warnings and not validated.schema_error:
            self.cache.put(cache_key, result)
        return result
