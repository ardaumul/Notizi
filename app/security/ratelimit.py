"""Basit hız sınırlama (kayan pencere, bellek içi).

Referans mimari: Bileşen 2 – API Gateway / istek katmanı ("hız sınırlama")
Neden? Ücretsiz model kotası proje başınadır; bir döngü hatası veya art arda
basılan buton tüm günlük kotayı tüketebilir. Tek kullanıcılı yerel prototip
için bellek içi sayaç yeterlidir (dağıtık sistemde Redis vb. gerekirdi).
"""
from __future__ import annotations

import time
from collections import defaultdict, deque


class RateLimiter:
    def __init__(self, per_minute: int):
        self.per_minute = per_minute
        self._hits: dict[str, deque[float]] = defaultdict(deque)

    def allow(self, key: str) -> tuple[bool, int]:
        """(izin var mı, kaç saniye sonra tekrar denenebilir)"""
        if self.per_minute <= 0:
            return True, 0
        now = time.monotonic()
        q = self._hits[key]
        while q and now - q[0] > 60:
            q.popleft()
        if len(q) >= self.per_minute:
            return False, int(60 - (now - q[0])) + 1
        q.append(now)
        return True, 0
