"""İstek izi (trace).

Referans mimari: Çapraz paket 2 – İzleme ve gözlemlenebilirlik
  "İstek takibi: bir kullanıcı isteğinin API'den model yanıtına kadar izlenebilmesi."

Her istek bir `Trace` nesnesi taşır. Mimarinin her adımı bu nesneye süresini ve
kısa bir açıklamasını yazar. Yanıtla birlikte arayüze döner ve "Mimari izi"
panelinde gösterilir (REQ-08). Loglara not metni YAZILMAZ; yalnızca boyutlar
ve süreler yazılır (gizlilik).
"""
from __future__ import annotations

import json
import logging
import time
import uuid
from contextlib import contextmanager
from dataclasses import dataclass, field
from typing import Any, Iterator

logger = logging.getLogger("notizi")

# Referans mimarideki 8 adım. Anahtarlar kodda, etiketler arayüzde kullanılır.
STEPS: list[tuple[str, str]] = [
    ("ui", "1 · Kullanıcı arayüzü"),
    ("api", "2 · API / istek katmanı"),
    ("orchestrator", "3 · Prompt orchestrator"),
    ("context", "4 · Context manager"),
    ("gateway", "5 · Model gateway"),
    ("llm", "6 · LLM servisi"),
    ("validation", "7 · Çıktı doğrulama"),
    ("result", "8 · Sonuç ve kaynaklar"),
]
STEP_LABELS = dict(STEPS)


@dataclass
class StepRecord:
    key: str
    label: str
    status: str = "ok"          # ok | error | skipped
    ms: float = 0.0
    detail: dict[str, Any] = field(default_factory=dict)


@dataclass
class Trace:
    trace_id: str = field(default_factory=lambda: uuid.uuid4().hex[:12])
    steps: list[StepRecord] = field(default_factory=list)
    _t0: float = field(default_factory=time.perf_counter)

    @contextmanager
    def step(self, key: str) -> Iterator[StepRecord]:
        rec = StepRecord(key=key, label=STEP_LABELS[key])
        t = time.perf_counter()
        try:
            yield rec
        except Exception as exc:
            rec.status = "error"
            rec.detail.setdefault("hata", getattr(exc, "kind", type(exc).__name__))
            raise
        finally:
            rec.ms = round((time.perf_counter() - t) * 1000, 1)
            self.steps.append(rec)
            logger.info(json.dumps({"trace_id": self.trace_id, "step": key,
                                    "status": rec.status, "ms": rec.ms,
                                    "detail": rec.detail}, ensure_ascii=False))

    def skip(self, key: str, reason: str) -> None:
        self.steps.append(StepRecord(key=key, label=STEP_LABELS[key],
                                     status="skipped", detail={"neden": reason}))

    def to_dict(self) -> dict[str, Any]:
        return {
            "trace_id": self.trace_id,
            "total_ms": round((time.perf_counter() - self._t0) * 1000, 1),
            "steps": [s.__dict__ for s in self.steps],
        }
