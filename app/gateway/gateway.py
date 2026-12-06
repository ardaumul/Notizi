"""Model Gateway – sağlayıcıya tek giriş noktası.

Referans mimari: Bileşen 4 / Bölüm 5.5 – Model Gateway
  "Model sağlayıcısına erişimi tek bir arayüzde toplar; model seçimi, zaman
   aşımı, yeniden deneme, kota, maliyet ve telemetri politikalarını uygular."

Uygulanan politikalar:
  - Sağlayıcı seçimi (.env: LLM_PROVIDER) ve yedek zinciri (LLM_FALLBACK)
  - Zaman aşımı (adaptörlere aktarılır)
  - Sınırlı yeniden deneme + artan bekleme (yalnızca geçici hatalarda; maliyeti
    sınırlamak için – Slayt 23 "yeniden deneme döngüleri sınırlandırılmalıdır")
  - Yedek sağlayıcıya / yedek modele geçiş (kota, yoğunluk, erişilemezlik, kimlik hatası)
  - Token sayımı ve tahmini maliyet → trace (telemetri)
"""
from __future__ import annotations

import random
from datetime import datetime, timezone
import time

from ..config import PRICES_PER_MTOK, Settings
from ..tracing import Trace
from .base import LLMProvider, LLMRequest, LLMResponse, ProviderError
from .mock import MockProvider

PROVIDER_NAMES = ("gemini", "claude", "ollama", "mock")


def _parse(spec: str) -> tuple[str, str | None]:
    """'gemini' → ('gemini', None);  'gemini:gemini-3.5-flash-lite' → ('gemini', 'gemini-3.5-flash-lite')"""
    name, _, model = spec.partition(":")
    return name.strip().lower(), (model.strip() or None)


def build_one(spec: str, s: Settings) -> LLMProvider:
    name, model = _parse(spec)
    if name == "mock":
        return MockProvider()
    if name == "gemini":
        from .gemini import GeminiProvider   # SDK'yı yalnızca gerektiğinde yükle
        return GeminiProvider(s.gemini_api_key, model or s.gemini_model, s.llm_timeout_s,
                              s.gemini_thinking_level, s.thinking_headroom_tokens)
    if name == "claude":
        from .claude import ClaudeProvider
        return ClaudeProvider(s.anthropic_api_key, model or s.claude_model, s.llm_timeout_s,
                              cache_ttl=s.claude_cache_ttl, thinking=s.claude_thinking)
    if name == "ollama":
        from .ollama import OllamaProvider
        return OllamaProvider(s.ollama_base_url, model or s.ollama_model, s.ollama_timeout_s,
                              num_ctx=s.ollama_num_ctx, think=s.ollama_think, keep_alive=s.ollama_keep_alive)
    raise ValueError(f"Bilinmeyen sağlayıcı: {name} (geçerli: {', '.join(PROVIDER_NAMES)})")


def build_provider(s: Settings) -> LLMProvider:
    """Geriye dönük uyumluluk: yalnızca ana sağlayıcı."""
    return build_one(s.llm_provider, s)


def build_providers(s: Settings) -> tuple[list[LLMProvider], list[str]]:
    """Ana sağlayıcı + kurulabilen yedekler. Kurulamayanların nedeni döner.

    Yedek, başka bir sağlayıcı ("ollama") veya aynı sağlayıcının başka bir modeli
    ("gemini:gemini-3.5-flash-lite") olabilir. İkincisi, bir model yoğunken
    (HTTP 503) aynı API anahtarıyla daha hafif modele geçmeyi sağlar.
    """
    providers, skipped, seen = [], [], set()
    for spec in (s.llm_provider, *s.llm_fallback):
        try:
            p = build_one(spec, s)
        except ProviderError as err:
            skipped.append(f"{spec}: {err.kind}")
            if spec == s.llm_provider and not s.llm_fallback:
                raise
            continue
        key = (p.name, p.model)
        if key not in seen:
            seen.add(key)
            providers.append(p)
    if not providers:
        raise ProviderError("missing_key", "; ".join(skipped))
    return providers, skipped


class ModelGateway:
    def __init__(self, providers: LLMProvider | list[LLMProvider], max_retries: int = 1,
                 skipped: list[str] | None = None, backoff_s: float = 0.5, overload_retries: int = 3,
                 max_wait_s: float = 16.0):
        self.providers = providers if isinstance(providers, list) else [providers]
        self.max_retries = max_retries
        self.overload_retries = overload_retries
        self.skipped = skipped or []
        self.backoff_s = backoff_s
        self.max_wait_s = max_wait_s          # bir istekte yoğunluk için toplam bekleme üst sınırı
        # Günlük kotası dolan model, kota yenilenene kadar denenmez (her istekte boşuna bir çağrı
        # ve gecikme harcamamak için). Anahtar: "sağlayıcı/model", değer: yenilenme zamanı (UTC).
        self.exhausted: dict[str, datetime] = {}

    @property
    def provider(self) -> LLMProvider:          # ana sağlayıcı
        return self.providers[0]

    def generate(self, req: LLMRequest, trace: Trace) -> LLMResponse:
        with trace.step("gateway") as gw:
            gw.detail.update(zincir=[f"{p.name}/{p.model}" for p in self.providers],
                             max_retries=self.max_retries)
            if self.skipped:
                gw.detail["kurulamayan"] = self.skipped
            last_err: ProviderError | None = None
            waited = 0.0
            failures: list[dict] = []
            now = datetime.now(timezone.utc)
            for idx, provider in enumerate(self.providers):
                key = f"{provider.name}/{provider.model}"
                until = self.exhausted.get(key)
                if until and until > now:
                    gw.detail.setdefault("atlanan", []).append(f"{key}: günlük kota dolu")
                    failures.append({"model": provider.model, "kind": "quota", "scope": "day", "skipped": True,
                                     "reset_utc": until.isoformat()})
                    last_err = last_err or ProviderError("quota", f"{key} günlük kotası dolu",
                                                         {"scope": "day", "model": provider.model,
                                                          "reset_utc": until.isoformat()},
                                                         f"{provider.model} modelinin günlük ücretsiz kotası dolu.")
                    continue
                attempt = 0
                while True:
                    attempt += 1
                    try:
                        with trace.step("llm") as llm:
                            llm.detail.update(saglayici=provider.name, model=provider.model, deneme=attempt)
                            resp = provider.generate(req)
                            llm.detail.update(input_tokens=resp.input_tokens,
                                              output_tokens=resp.output_tokens)
                            if resp.cache_read_tokens or resp.cache_write_tokens:
                                llm.detail.update(onbellekten_okunan=resp.cache_read_tokens,
                                                  onbellege_yazilan=resp.cache_write_tokens)
                        gw.detail.update(kullanilan=f"{resp.provider}/{resp.model}",
                                         yedege_gecildi=idx > 0,
                                         tahmini_maliyet_usd=self.estimate_cost(resp))
                        return resp
                    except ProviderError as err:
                        last_err = err
                        if err.kind == "quota" and err.info.get("scope") == "day" and err.info.get("reset_utc"):
                            self.exhausted[key] = datetime.fromisoformat(err.info["reset_utc"])
                        scope = err.info.get("scope")
                        gw.detail.setdefault("hatalar", []).append(
                            f"{provider.name}:{err.kind}" + (f"/{scope}" if scope and scope != "unknown" else ""))
                        # Dakikalık kota birkaç saniyede açılacaksa bekle; günlük kotada bekleme anlamsız → yedeğe geç.
                        ra = err.info.get("retry_after_s") or 0
                        if (err.kind == "quota" and scope == "minute" and 0 < ra <= 8 and attempt == 1
                                and waited + ra <= self.max_wait_s):
                            time.sleep(ra)
                            waited += ra
                            gw.detail["bekleme_sn"] = round(waited, 1)
                            continue
                        # Yoğunlukta sabır yalnızca zincirin son modeline: arkada yedek varsa 1 kısa denemeden
                        # sonra hemen ona geçilir (kullanıcı 15 sn beklemesin); son model tam sabırla denenir.
                        last = idx == len(self.providers) - 1
                        overload_limit = self.overload_retries if last else min(1, self.overload_retries)
                        limit = overload_limit if err.kind == "overloaded" else self.max_retries
                        if err.retryable and attempt <= limit:
                            # Üstel bekleme + rastgelelik: yoğunlukta herkes aynı anda tekrar denemesin.
                            base = self.backoff_s * (4 if err.kind == "overloaded" else 1)
                            delay = base * (2 ** (attempt - 1)) * random.uniform(0.75, 1.25)
                            if waited + delay <= self.max_wait_s:
                                time.sleep(delay)
                                waited += delay
                                gw.detail["bekleme_sn"] = round(waited, 1)
                                continue
                        failures.append({"model": provider.model, "kind": err.kind,
                                         **{k: err.info[k] for k in ("scope", "limit", "reset_utc", "retry_after_s")
                                            if k in err.info}})
                        break   # bu sağlayıcıdan vazgeç → sıradaki yedeğe geç
            assert last_err is not None
            if len(failures) > 1:          # kullanıcı her modelin neden başarısız olduğunu görsün
                last_err.info = {**last_err.info, "chain": failures}
            raise last_err

    @staticmethod
    def estimate_cost(resp: LLMResponse) -> float:
        """Önbellek dahil maliyet: okunan kısım 0,1×, yazılan kısım 1,25× (5 dk) / 2× (1 saat) girdi fiyatı."""
        p_in, p_out = PRICES_PER_MTOK.get(resp.provider, (0.0, 0.0))
        plain = max(0, resp.input_tokens - resp.cache_read_tokens - resp.cache_write_tokens)
        cost_in = (plain + resp.cache_read_tokens * 0.1 + resp.cache_write_tokens * resp.cache_write_mult) * p_in
        return round((cost_in + resp.output_tokens * p_out) / 1e6, 6)
