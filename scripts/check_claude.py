"""Claude bağlantısını ve prompt önbelleğini adım adım kontrol eder.

Çalıştırma:  python scripts/check_claude.py

1. .env okunuyor mu, ANTHROPIC_API_KEY var mı?
2. Model cevap veriyor mu?
3. Önbellek çalışıyor mu? Aynı notla iki istek gönderir: ilki notu önbelleğe YAZMALI,
   ikincisi önbellekten OKUMALI. Maliyet farkını da yazdırır.
Toplam maliyet: birkaç bin token, yaklaşık 0,001 $.
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app.config import settings  # noqa: E402
from app.gateway.base import ProviderError  # noqa: E402
from app.gateway.claude import ClaudeProvider  # noqa: E402
from app.gateway.gateway import ModelGateway  # noqa: E402
from app.orchestrator.orchestrator import PromptOrchestrator  # noqa: E402
from app.tracing import Trace  # noqa: E402


def main() -> int:
    print(f"1) .env: {'bulundu' if (ROOT / '.env').exists() else 'YOK'} · "
          f"ANTHROPIC_API_KEY: {'var' if settings.anthropic_api_key else 'YOK'} · "
          f"model: {settings.claude_model} · önbellek: {settings.claude_cache_ttl}")
    if not settings.anthropic_api_key:
        print("   → .env dosyasına ANTHROPIC_API_KEY=sk-ant-... satırını ekle (console.anthropic.com › API Keys).")
        return 1
    p = ClaudeProvider(settings.anthropic_api_key, settings.claude_model, settings.llm_timeout_s,
                       cache_ttl=settings.claude_cache_ttl, thinking=settings.claude_thinking)
    note = (ROOT / "data" / "notes" / "bm445_hafta4_rehber.md").read_text(encoding="utf-8")
    orch = PromptOrchestrator("latest")
    try:
        for i, q in enumerate(["Model Gateway hangi politikaları uygular?", "RAG akışının ilk adımı nedir?"], 1):
            req, _ = orch.build("ask", f"[P1]\n{note}", q, Trace())
            r = p.generate(req)
            cost = ModelGateway.estimate_cost(r)
            print(f"{i + 1}) {q}\n   girdi {r.input_tokens} token (önbelleğe yazılan {r.cache_write_tokens}, "
                  f"önbellekten okunan {r.cache_read_tokens}) · çıktı {r.output_tokens} · ~${cost:.5f}")
            print(f"   cevap: {r.text[:120].replace(chr(10), ' ')}…")
    except ProviderError as e:
        print(f"   HATA ({e.kind}): {e}\n   ayrıntı: {e.detail}")
        return 1
    if r.cache_read_tokens:
        print("\nÖnbellek çalışıyor: ikinci istekte notlar önbellekten okundu (normal fiyatın 0,1 katı).")
    else:
        print("\nİkinci istekte önbellekten okuma görünmüyor. 5 dakikadan uzun ara verildiyse veya not 512 "
              "token'dan kısaysa bu normaldir; CLAUDE_CACHE_TTL=off olmadığını da kontrol et.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
