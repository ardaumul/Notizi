"""Ollama adaptörü – modeli kendi bilgisayarında çalıştırır.

Referans mimari: Bileşen 4 – Model Gateway › sağlayıcı adaptörü
Neden var?
- Gizlilik: notlar bilgisayardan hiç çıkmaz (Gemini ücretsiz katmanının aksine).
- Ücretsiz, kotasız ve internetsiz (demo yedeği).
- Bulut sağlayıcı kota/erişim hatası verdiğinde yedek (fallback) olarak kullanılabilir.
Kurulum: https://ollama.com → `ollama pull <model>` → adı .env'ye OLLAMA_MODEL olarak yaz.
Kontrol: python scripts/check_ollama.py

Küçük yerel modeller için yapılan ayarlar:
- think=false: düşünen modellerde (qwen3 vb.) uzun "düşünme" adımını kapatır → çok daha hızlı.
  Model yine de <think>…</think> yazarsa metinden ayıklanır.
- format=JSON şeması: Quiz/Kartlar/Harita/Öğretmen modlarında Pydantic şeması gönderilir; Ollama çıktıyı
  bu yapıya zorlar. Desteklenmezse düz "json" moduna düşülür.
- keep_alive: model sorular arasında bellekte kalır; notlarla başlayan istemlerin işlenmiş hali
  (önek önbelleği) yeniden kullanılır, ikinci soru çok daha hızlı başlar.
- num_ctx: bağlam penceresi; bellek kullanımını doğrudan belirler.
"""
from __future__ import annotations

import re

import httpx

from .base import LLMProvider, LLMRequest, LLMResponse, ProviderError

_THINK = re.compile(r"<think>.*?</think>", re.S)


class OllamaProvider(LLMProvider):
    name = "ollama"

    def __init__(self, base_url: str, model: str, timeout_s: int,
                 client: httpx.Client | None = None, num_ctx: int = 16384,
                 think: str = "false", keep_alive: str = "30m"):
        self.model = model
        self._url = base_url.rstrip("/") + "/api/chat"
        self.num_ctx, self.keep_alive = num_ctx, keep_alive
        self.think = {"true": True, "false": False}.get(str(think).lower())   # None → model varsayılanı
        # Yerel modeller ilk çağrıda belleğe yüklenir ve dizüstünde yavaş üretir; süre cömert tutulur.
        self._client = client or httpx.Client(timeout=max(timeout_s, 60))

    def _body(self, req: LLMRequest, use_think: bool, use_schema: bool) -> dict:
        body = {
            "model": self.model,
            "stream": False,
            "keep_alive": self.keep_alive,
            "messages": [{"role": "system", "content": req.system},
                         {"role": "user", "content": req.user}],
            "options": {"temperature": req.temperature, "num_predict": req.max_tokens,
                        "num_ctx": self.num_ctx},
        }
        if use_think and self.think is not None:
            body["think"] = self.think
        if req.json_mode:
            body["format"] = req.json_schema if (use_schema and req.json_schema) else "json"
        return body

    def generate(self, req: LLMRequest) -> LLMResponse:
        use_think, use_schema = True, True
        for _ in range(3):                        # desteklenmeyen ayarı çıkarıp yeniden dene
            try:
                r = self._client.post(self._url, json=self._body(req, use_think, use_schema))
            except httpx.TimeoutException:
                raise ProviderError("timeout", f"{self.model} {int(self._client.timeout.read or 0)} sn içinde "
                                               "cevap vermedi (dizüstünde uzun çıktılar yavaş olabilir)") from None
            except httpx.HTTPError as exc:
                raise ProviderError("unavailable", f"Ollama çalışmıyor olabilir ({type(exc).__name__}). "
                                                   "Ollama uygulamasını aç veya terminalde 'ollama serve' çalıştır.") from None
            err = r.text[:300] if r.status_code != 200 else ""
            if r.status_code == 404 or "not found" in err.lower() and "model" in err.lower():
                raise ProviderError("bad_request", f"Model bulunamadı: {self.model}. Terminalde: ollama pull {self.model}")
            if r.status_code != 200 and "think" in err.lower() and use_think and "think" in self._body(req, True, use_schema):
                use_think = False
                continue
            if r.status_code != 200 and "format" in err.lower() and use_schema and req.json_schema:
                use_schema = False
                continue
            break
        if r.status_code != 200:
            kind = "overloaded" if r.status_code == 503 else "unavailable"
            raise ProviderError(kind, f"HTTP {r.status_code}: {err}")
        data = r.json()
        text = _THINK.sub("", data.get("message", {}).get("content") or "").strip()
        if not text:
            raise ProviderError("empty", "Model boş cevap döndü (num_predict veya num_ctx küçük olabilir).")
        return LLMResponse(text=text, provider=self.name, model=self.model,
                           input_tokens=data.get("prompt_eval_count", 0),
                           output_tokens=data.get("eval_count", 0))
