"""Ollama kurulumunu adım adım kontrol eder ve modelin bu bilgisayardaki hızını ölçer.

Çalıştırma:  python scripts/check_ollama.py

1. Ollama çalışıyor mu? (http://localhost:11434)
2. .env'deki model indirilmiş mi? İndirilmiş modeller hangileri?
3. Kısa bir soru: ilk cevap süresi (model belleğe yüklenir) ve ikinci cevap süresi
   (model bellekte, notların işlenmiş hali önbellekte → daha hızlı olmalı).
4. Kısa bir quiz: JSON şemasına uyan çıktı veriyor mu?
"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app.config import settings  # noqa: E402
from app.gateway.base import ProviderError  # noqa: E402
from app.gateway.ollama import OllamaProvider  # noqa: E402
from app.orchestrator.orchestrator import PromptOrchestrator  # noqa: E402
from app.modes import QuizOptions  # noqa: E402
from app.tracing import Trace  # noqa: E402
from app.validation.validator import QuizOutput  # noqa: E402


def main() -> int:
    base, model = settings.ollama_base_url, settings.ollama_model
    try:
        tags = httpx.get(base.rstrip("/") + "/api/tags", timeout=5).json()
    except httpx.HTTPError:
        print(f"1) Ollama'ya ulaşılamadı ({base}).\n   → Ollama uygulamasını aç (menü çubuğunda lama simgesi) "
              "veya terminalde: ollama serve")
        return 1
    names = [m["name"] for m in tags.get("models", [])]
    print(f"1) Ollama çalışıyor · indirilmiş modeller: {', '.join(names) or 'yok'}")
    if model not in names and f"{model}:latest" not in names:
        print(f"2) .env'deki model ({model}) indirilmemiş.\n   → Terminalde: ollama pull {model}")
        return 1
    print(f"2) Model hazır: {model} · num_ctx {settings.ollama_num_ctx} · düşünme {settings.ollama_think}")

    p = OllamaProvider(base, model, settings.ollama_timeout_s, num_ctx=settings.ollama_num_ctx,
                       think=settings.ollama_think, keep_alive=settings.ollama_keep_alive)
    note = (ROOT / "data" / "notes" / "bm445_hafta4_rehber.md").read_text(encoding="utf-8")
    orch = PromptOrchestrator("latest")
    try:
        for i, q in enumerate(["Model Gateway hangi politikaları uygular?", "RAG akışının ilk adımı nedir?"], 1):
            req, _ = orch.build("ask", f"[P1]\n{note}", q, Trace())
            t0 = time.perf_counter()
            r = p.generate(req)
            dt = time.perf_counter() - t0
            speed = r.output_tokens / dt if dt else 0
            print(f"{i + 2}) {q}\n   {dt:.1f} sn · girdi {r.input_tokens} · çıktı {r.output_tokens} token "
                  f"(~{speed:.0f} token/sn)\n   cevap: {r.text[:140].replace(chr(10), ' ')}…")
        req, _ = orch.build("quiz", f"[P1]\n{note}", "", Trace(), None, QuizOptions(count=2))
        req = req.__class__(**{**req.__dict__, "json_schema": QuizOutput.model_json_schema()})
        t0 = time.perf_counter()
        r = p.generate(req)
        try:
            QuizOutput.model_validate(json.loads(r.text))
            ok = "şemaya uygun"
        except Exception as e:  # noqa: BLE001
            ok = f"şemaya UYMADI ({type(e).__name__}) – uygulama bir kez yeniden üretmeyi dener"
        print(f"5) 2 soruluk quiz: {time.perf_counter() - t0:.1f} sn · JSON {ok}")
    except ProviderError as e:
        print(f"   HATA ({e.kind}): {e}\n   ayrıntı: {e.detail}")
        return 1
    print("\nİkinci soru birincisinden belirgin hızlıysa model bellekte kalıyor ve önek önbelleği çalışıyor.\n"
          "Cevaplar 30 sn'yi geçiyorsa daha küçük bir model (ör. 4B) veya OLLAMA_NUM_CTX=8192 dene.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
