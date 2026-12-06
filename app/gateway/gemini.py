"""Gemini adaptörü (google-genai SDK).

Referans mimari: Bileşen 4 – Model Gateway › sağlayıcı adaptörü
Neden Gemini ile başlıyoruz? Ücretsiz katmanı var ve anahtar hazır. Son
değerlendirmede Claude ile kalite / gecikme / maliyet karşılaştırması yapılacak.

Not: Ücretsiz katmanda gönderilen veriler Google tarafından ürün geliştirmede
kullanılabilir. Bu yüzden kişisel veri maskeleme (Adım 6) önemlidir.
"""
from __future__ import annotations

import re

import httpx
from google import genai
from google.genai import errors as genai_errors
from google.genai import types

from .base import LLMProvider, LLMRequest, LLMResponse, ProviderError


class GeminiProvider(LLMProvider):
    name = "gemini"

    def __init__(self, api_key: str, model: str, timeout_s: int,
                 thinking_level: str = "LOW", thinking_headroom: int = 8192):
        if not api_key.strip():
            raise ProviderError("missing_key", "GEMINI_API_KEY boş veya tanımlı değil")
        self.model = model
        # Düşünme seviyesi gecikmeyi ve token harcamasını belirler (AI Studio
        # "Choosing a model" rehberi: kalite eşiğini geçen EN DÜŞÜK seviyeyi seç).
        self.thinking_level = thinking_level
        self.thinking_headroom = thinking_headroom
        # SDK'nın kendi yeniden deneme mekanizmasını kullanmıyoruz; yeniden deneme
        # politikası Gateway'de tek yerde tutulur.
        self._client = genai.Client(
            api_key=api_key,
            http_options=types.HttpOptions(timeout=timeout_s * 1000),
        )

    def generate(self, req: LLMRequest) -> LLMResponse:
        config = types.GenerateContentConfig(
            system_instruction=req.system,
            temperature=req.temperature,
            # Düşünme token'ları da çıktı sınırına sayılır; ek pay verilmezse
            # cevap yarıda kesilebilir veya boş dönebilir.
            max_output_tokens=req.max_tokens + self.thinking_headroom,
            response_mime_type="application/json" if req.json_mode else "text/plain",
            thinking_config=types.ThinkingConfig(thinking_level=self.thinking_level),
        )
        try:
            resp = self._client.models.generate_content(
                model=self.model, contents=req.user, config=config)
        except genai_errors.APIError as exc:
            code = getattr(exc, "code", 0) or 0
            # Google'ın hata mesajı teşhis için gösterilir; anahtarın kendisini içermez.
            detail = f"HTTP {code} {getattr(exc, 'status', '') or ''}: {getattr(exc, 'message', '') or ''}"[:300]
            if code == 429:
                info = parse_quota(getattr(exc, "details", None), self.model)
                raise ProviderError("quota", quota_detail(info) or detail, info, quota_message(info)) from None
            if code in (401, 403) or (code == 400 and "API key" in detail):
                raise ProviderError("auth", detail) from None
            if code in (400, 404):
                raise ProviderError("bad_request", detail) from None
            if code == 503:   # "model is currently experiencing high demand" – Google tarafında yoğunluk
                raise ProviderError("overloaded", detail) from None
            raise ProviderError("unavailable", detail) from None
        except httpx.TimeoutException:
            raise ProviderError("timeout") from None
        except httpx.HTTPError as exc:
            raise ProviderError("unavailable", type(exc).__name__) from None

        text = (resp.text or "").strip()
        if not text:
            raise ProviderError("empty")
        usage = resp.usage_metadata
        return LLMResponse(
            text=text,
            provider=self.name,
            model=self.model,
            input_tokens=(usage.prompt_token_count or 0) if usage else 0,
            # Gemini 2.5+ aynı öneki kendiliğinden önbelleğe alır (örtük önbellek); okunan miktarı kaydet
            cache_read_tokens=(getattr(usage, "cached_content_token_count", 0) or 0) if usage else 0,
            # Düşünme token'ları da çıktı olarak faturalanır → maliyete dahil.
            output_tokens=((usage.candidates_token_count or 0) + (usage.thoughts_token_count or 0))
            if usage else 0,
        )


# ---------------------------------------------------------------- kota hatalarını anlaşılır kılma
# Google 429 cevabında hangi sınırın aşıldığını (dakikalık / günlük / token) ve ne kadar
# beklenmesi gerektiğini ayrı alanlarda gönderir. Kullanıcıya "kota doldu" demek yerine
# hangisi olduğunu ve ne zaman yenileneceğini söylemek için bu alanlar okunur.
def parse_quota(details, model: str) -> dict:
    info: dict = {"scope": "unknown", "model": model}
    try:
        items = (details or {}).get("error", {}).get("details", []) or []
    except AttributeError:
        return info
    for d in items:
        t = d.get("@type", "")
        if t.endswith("QuotaFailure"):
            for v in d.get("violations", []) or []:
                qid = (v.get("quotaId") or "") + " " + (v.get("quotaMetric") or "")
                info["scope"] = ("tokens" if "Token" in qid or "token" in qid else
                                 "day" if "PerDay" in qid else "minute" if "PerMinute" in qid else info["scope"])
                info["model"] = (v.get("quotaDimensions") or {}).get("model", model)
                if str(v.get("quotaValue", "")).isdigit():
                    info["limit"] = int(v["quotaValue"])
                if info["scope"] == "day":
                    break                                  # günlük sınır en belirleyicisidir
        elif t.endswith("RetryInfo"):
            m = re.match(r"([\d.]+)s", str(d.get("retryDelay", "")))
            if m:
                info["retry_after_s"] = round(float(m.group(1)))
    if info["scope"] == "day":
        info["reset_utc"] = next_pacific_midnight_utc()
    return info


def next_pacific_midnight_utc() -> str:
    """Günlük kota Pasifik saatiyle gece yarısı yenilenir (yaz saati dahil doğru hesap)."""
    from datetime import datetime, timedelta, timezone
    from zoneinfo import ZoneInfo
    pt = ZoneInfo("America/Los_Angeles")
    now = datetime.now(pt)
    reset = (now + timedelta(days=1)).replace(hour=0, minute=0, second=0, microsecond=0)
    return reset.astimezone(timezone.utc).isoformat()


def quota_message(info: dict) -> str | None:
    model, limit = info.get("model", "model"), info.get("limit")
    if info["scope"] == "day":
        return f"{model} modelinin günlük ücretsiz kotası doldu" + (f" ({limit} istek/gün)." if limit else ".")
    if info["scope"] == "minute":
        wait = info.get("retry_after_s")
        return (f"{model} modelinin dakikalık istek sınırına ulaşıldı" + (f" ({limit} istek/dk)" if limit else "")
                + (f". {wait} sn sonra tekrar dene." if wait else ". Bir dakika sonra tekrar dene."))
    if info["scope"] == "tokens":
        return (f"{model} modelinin dakikalık token sınırına ulaşıldı. Çok uzun notlar veya art arda istekler "
                "buna yol açar; biraz bekle veya daha az not seç.")
    return None


def quota_detail(info: dict) -> str:
    if info["scope"] == "unknown":
        return ""
    parts = [f"HTTP 429 · {info['model']}", {"day": "günlük", "minute": "dakikalık", "tokens": "token"}[info["scope"]] + " sınır"]
    if info.get("limit"):
        parts.append(f"sınır {info['limit']}")
    if info.get("retry_after_s"):
        parts.append(f"bekleme {info['retry_after_s']} sn")
    return " · ".join(parts)
