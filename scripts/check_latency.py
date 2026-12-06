"""Her modun gerçekte ne kadar sürdüğünü ölçer (arayüzdeki zaman aşımlarını teşhis için).

Çalıştırma:  python scripts/check_latency.py            (her mod 1 kez)
             python scripts/check_latency.py --n 2      (her mod 2 kez)

.env'deki ana sağlayıcıyla (LLM_PROVIDER) çalışır, örnek rehber notunu kullanır.
Her istek için süre, token ve maliyet yazar; zaman aşımı olursa ayrıntısını gösterir.
Maliyet (Claude Haiku 5.5): tur başına yaklaşık 0,005 $.
"""
from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app.config import settings  # noqa: E402
from app.gateway.base import ProviderError  # noqa: E402
from app.gateway.gateway import build_providers  # noqa: E402
from app.modes import parse_options  # noqa: E402
from app.pipeline import StudyPipeline  # noqa: E402
from app.tracing import Trace  # noqa: E402

CASES = [
    ("ask", "Model Gateway hangi politikaları uygular?", None),
    ("explain", "Model Gateway", {"style": "benzetme"}),
    ("quiz", "", {"count": 3, "difficulty": "zor", "types": ["dogru_yanlis", "bosluk"]}),
    ("cards", "", {"count": 6}),
    ("map", "", None),
    ("tutor", "", {"topic": "Model Gateway", "history": []}),
]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=1)
    a = ap.parse_args()
    provs, skipped = build_providers(settings)
    print(f"Sağlayıcı: {', '.join(f'{p.name}:{p.model}' for p in provs)} · LLM_TIMEOUT_S={settings.llm_timeout_s}"
          + (f" · kurulamayan: {skipped}" if skipped else ""))
    pipe = StudyPipeline(settings, provs, skipped)
    note = (ROOT / "data" / "notes" / "bm445_hafta4_rehber.md").read_text(encoding="utf-8")
    total, fails = 0.0, 0
    for i in range(a.n):
        for mode, q, opts in CASES:
            t = time.time()
            try:
                r = pipe.run(mode, note, q, Trace(), options=parse_options(mode, opts) if opts else None)
                m = r.meta
                cost = m.get("estimated_cost_usd") or 0
                total += cost
                print(f"{mode:8} {time.time() - t:5.1f} sn · çıktı {m.get('output_tokens')} token · "
                      f"önbellekten {m.get('cache_read_tokens', 0)} · ~${cost}"
                      + (" · (yanıt önbelleği)" if m.get("cached") else ""))
            except ProviderError as e:
                fails += 1
                print(f"{mode:8} {time.time() - t:5.1f} sn · HATA {e.kind}: {e.detail or e}")
    print(f"\nToplam ~${total:.4f} · hata {fails}/{a.n * len(CASES)}")
    return 1 if fails else 0


if __name__ == "__main__":
    raise SystemExit(main())
