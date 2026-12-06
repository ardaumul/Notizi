"""Claude adaptörü (Anthropic Messages API, httpx ile).

Referans mimari: Bileşen 4 – Model Gateway › sağlayıcı adaptörü
Neden SDK yerine httpx? Tek bir uç nokta kullanıyoruz; ek bağımlılık gerekmiyor
ve isteğin tam olarak ne gönderdiği kodda açıkça görünüyor (sunumda anlatması kolay).

Gemini'den farkı: Claude'un "JSON modu" bayrağı yok; JSON isteği sistem
talimatıyla verilir, doğrulama katmanı (Adım 6) çıktıyı şemaya göre kontrol eder.
API anahtarı Claude Console'dan alınır (claude.ai Pro aboneliği API'yi kapsamaz).

Prompt önbelleği (maliyet): Kullanıcı mesajı iki bloğa bölünür. İlk blok notlardır ve
`cache_control` ile işaretlenir; ikinci blok soru/odak konu/öğretmen geçmişidir. Aynı notlarla
gelen sonraki istekler sistem talimatı + notları önbellekten, normal girdi fiyatının 0,1 katına
okur (Haiku 5.5: 0,10 $ → 0,01 $ / milyon token). Önbellek 5 dakika yaşar ve her kullanımda
süresi yenilenir. 512 token'dan kısa metinler önbelleğe alınmaz (API hata vermez, normal işler).
Önbellek mod başınadır: her modun sistem talimatı farklı olduğu için önek de farklıdır.

Akış (stream): Cevap parça parça (SSE) okunur. Zaman aşımı "toplam süre" değil "iki parça arası
sessizlik" olarak işler: uzun bir quiz 40 sn sürse de kelimeler aktıkça bekler; bağlantı gerçekten
takılırsa (hiç veri gelmiyorsa) erken fark eder. Ayrıca toplam süre üst sınırı vardır.
"""
from __future__ import annotations

import json
import logging
import time

import httpx

from .base import LLMProvider, LLMRequest, LLMResponse, ProviderError

API_URL = "https://api.anthropic.com/v1/messages"
API_VERSION = "2023-06-01"
log = logging.getLogger("notizi")


class ClaudeProvider(LLMProvider):
    name = "claude"

    def __init__(self, api_key: str, model: str, timeout_s: int,
                 client: httpx.Client | None = None, cache_ttl: str = "5m", thinking: str = "disabled"):
        if not api_key.strip():
            raise ProviderError("missing_key", "ANTHROPIC_API_KEY boş veya tanımlı değil")
        self.model = model
        self._key = api_key.strip()
        self.read_s = max(int(timeout_s), 45)          # iki veri parçası arasında en fazla bekleme
        self.connect_s = 10
        self.total_s = max(120, 3 * self.read_s)       # tek isteğin toplam üst sınırı
        self._own_client = client is None
        # IPv4 ile başlanır: bazı ev ağlarında IPv6 yolu bozuktur (ölçüldü: IPv4 0,05 sn, IPv6 10 sn'de
        # zaman aşımı) ve httpx IPv4'e kendiliğinden geçmez. IPv4 de kurulamazsa bir kez çift yığına geçilir.
        self.ipv4_only = True
        self._switched = False
        self._client = client or self._make_client(ipv4=self.ipv4_only)
        self.cache_ttl = cache_ttl if cache_ttl in ("5m", "1h") else None   # "off" → önbellek yok
        self.thinking = thinking if thinking in ("disabled", "adaptive") else None   # boş → model varsayılanı
        self._rejected: set[str] = set()      # modelin kabul etmediği parametreler (bir kez öğrenilir)

    def generate(self, req: LLMRequest) -> LLMResponse:
        system = req.system
        if req.json_mode:
            system += "\n\nYalnızca geçerli JSON döndür; başka metin, açıklama veya kod bloğu ekleme."
        headers = {"x-api-key": self._key, "anthropic-version": API_VERSION,
                   "content-type": "application/json"}
        for _ in range(3):
            body = {
                "model": self.model,
                "max_tokens": req.max_tokens,
                "system": system,
                "messages": [{"role": "user", "content": self._content(req)}],
            }
            # Yeni modeller (ör. Haiku 5.5) sıcaklık gibi örnekleme ayarlarını kabul etmiyor (400).
            # Model reddederse bir daha gönderilmez; model varsayılan örneklemeyle çalışır.
            if "temperature" not in self._rejected:
                body["temperature"] = req.temperature
            # Yeni modeller thinking alanı yoksa kendiliğinden düşünür (yavaş, ek token). Kısa ve
            # kaynağa bağlı cevaplar için kapatılır; model bu ayarı tanımıyorsa gönderilmez.
            if self.thinking and "thinking" not in self._rejected:
                body["thinking"] = {"type": self.thinking}
            body["stream"] = True
            t0 = time.monotonic()
            try:
                r, data = self._send(headers, body, t0)
            except (httpx.ConnectTimeout, httpx.ConnectError) as exc:
                # Kurulamayan bağlantı bir kez diğer adres ailesiyle denenir (IPv4 ↔ IPv4+IPv6).
                if self._own_client and not self._switched:
                    self._switched = True
                    self.ipv4_only = not self.ipv4_only
                    log.warning("Claude: bağlantı kurulamadı (%s); %s ile yeniden deneniyor", type(exc).__name__,
                                "yalnızca IPv4" if self.ipv4_only else "IPv4+IPv6")
                    self._client = self._make_client(ipv4=self.ipv4_only)
                    continue
                if isinstance(exc, httpx.ConnectTimeout):
                    raise ProviderError("timeout", f"Anthropic sunucusuna {self.connect_s} sn içinde bağlanılamadı "
                                        "(IPv4 ve IPv6 denendi)") from None
                raise ProviderError("unavailable", f"bağlantı hatası: {type(exc).__name__}") from None
            except httpx.TimeoutException:
                raise ProviderError("timeout", f"model {self.read_s} sn boyunca hiç veri göndermedi "
                                    f"({time.monotonic() - t0:.0f} sn sonra kesildi)") from None
            except httpx.HTTPError as exc:
                raise ProviderError("unavailable", type(exc).__name__) from None
            if r.status_code == 400:
                bad = _rejected_param(r)
                if bad and bad not in self._rejected:
                    self._rejected.add(bad)
                    continue
            break

        if r.status_code != 200:
            try:
                msg = r.json().get("error", {}).get("message", "")
            except ValueError:
                msg = r.text[:200]
            detail = f"HTTP {r.status_code}: {msg}"[:300]
            kind = {401: "auth", 403: "auth", 429: "quota", 400: "bad_request",
                    404: "bad_request", 529: "overloaded", 503: "overloaded"}.get(r.status_code, "unavailable")
            if r.status_code == 400 and "credit balance" in msg.lower():
                raise ProviderError("quota", detail, {"scope": "credit", "model": self.model},
                                    "Claude API hesabında kredi kalmadı. Console › Billing'den kredi ekle.")
            info = None
            if r.status_code == 429:                  # Anthropic hız sınırı: bekleme süresi başlıkta
                ra = r.headers.get("retry-after", "")
                info = {"scope": "minute", "model": self.model,
                        **({"retry_after_s": round(float(ra))} if ra.replace(".", "", 1).isdigit() else {})}
            raise ProviderError(kind, detail, info)

        text = "".join(b.get("text", "") for b in data.get("content", []) if b.get("type") == "text").strip()
        if not text:
            raise ProviderError("empty")
        usage = data.get("usage", {})
        read = usage.get("cache_read_input_tokens", 0) or 0
        write = usage.get("cache_creation_input_tokens", 0) or 0
        return LLMResponse(text=text, provider=self.name, model=data.get("model", self.model),
                           # API'nin input_tokens alanı yalnızca önbellek dışı kısımdır; toplamı tutuyoruz
                           input_tokens=(usage.get("input_tokens", 0) or 0) + read + write,
                           output_tokens=usage.get("output_tokens", 0),
                           cache_read_tokens=read, cache_write_tokens=write,
                           cache_write_mult=2.0 if self.cache_ttl == "1h" else 1.25)

    def _make_client(self, ipv4: bool = False) -> httpx.Client:
        # retries=1: bağlantı kurma hatası (TCP/TLS) taşıma katmanında bir kez sessizce tekrarlanır.
        # keepalive 30 sn: arka arkaya gelen isteklerde yeni bağlantı kurma ihtiyacı azalır.
        transport = httpx.HTTPTransport(retries=1, local_address="0.0.0.0" if ipv4 else None)
        return httpx.Client(timeout=httpx.Timeout(self.read_s, connect=self.connect_s), transport=transport,
                            limits=httpx.Limits(keepalive_expiry=30))

    def _send(self, headers: dict, body: dict, t0: float) -> tuple[httpx.Response, dict | None]:
        """İsteği akışla gönderir. Hata cevabında gövde okunur ve (r, None) döner."""
        with self._client.stream("POST", API_URL, headers=headers, json=body) as r:
            if r.status_code != 200:
                r.read()
                return r, None
            if "text/event-stream" not in r.headers.get("content-type", ""):
                r.read()                                  # akışsız JSON cevap (ör. testler)
                return r, r.json()
            return r, self._collect(r, t0)

    def _collect(self, r: httpx.Response, t0: float) -> dict:
        """SSE olaylarını tek bir Messages cevabına toplar."""
        parts: list[str] = []
        usage: dict = {}
        model = self.model
        for line in r.iter_lines():
            if time.monotonic() - t0 > self.total_s:
                raise ProviderError("timeout", f"cevap {self.total_s} sn içinde tamamlanmadı")
            if not line.startswith("data:"):
                continue
            try:
                ev = json.loads(line[5:].strip() or "{}")
            except ValueError:
                continue
            t = ev.get("type")
            if t == "message_start":
                msg = ev.get("message", {})
                model = msg.get("model", model)
                usage.update(msg.get("usage", {}) or {})
            elif t == "content_block_delta" and ev.get("delta", {}).get("type") == "text_delta":
                parts.append(ev["delta"].get("text", ""))
            elif t == "message_delta":
                usage.update({k: v for k, v in (ev.get("usage") or {}).items() if v is not None})
            elif t == "error":                        # akış ortasında hata (ör. overloaded_error)
                err = ev.get("error", {})
                kind = "overloaded" if err.get("type") == "overloaded_error" else "unavailable"
                raise ProviderError(kind, f"akış hatası: {err.get('message', '')}"[:300])
        return {"model": model, "usage": usage, "content": [{"type": "text", "text": "".join(parts)}]}

    def _content(self, req: LLMRequest) -> str | list[dict]:
        """Notlar varsa iki blok: [notlar + önbellek işareti] + [soru]. Önbellek kapalıysa düz metin."""
        prefix = req.cache_prefix
        if not self.cache_ttl or not prefix or not req.user.startswith(prefix):
            return req.user
        cc = {"type": "ephemeral"} if self.cache_ttl == "5m" else {"type": "ephemeral", "ttl": "1h"}
        rest = req.user[len(prefix):].strip() or "(boş)"
        return [{"type": "text", "text": prefix, "cache_control": cc}, {"type": "text", "text": rest}]


def _rejected_param(r: httpx.Response) -> str | None:
    """400 cevabı desteklenmeyen bir parametreden mi? ("`temperature` is deprecated for this model.")"""
    try:
        msg = r.json().get("error", {}).get("message", "").lower()
    except ValueError:
        msg = r.text.lower()
    for name in ("temperature", "thinking"):
        if name in msg and any(w in msg for w in ("deprecated", "not supported", "unsupported", "not allowed", "invalid")):
            return name
    return None
