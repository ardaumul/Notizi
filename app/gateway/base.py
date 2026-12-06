"""Model Gateway – ortak sözleşme.

Referans mimari: Bileşen 4 – Model Gateway
  "Model adı, parametreler ve sağlayıcı yanıtları ortak bir uygulama
   arayüzüyle soyutlanabilir."

Uygulamanın geri kalanı yalnızca `LLMRequest` / `LLMResponse` ile konuşur.
Gemini, Claude, Ollama gibi sağlayıcıların SDK ayrıntıları kendi adaptör
dosyalarında kalır. Sağlayıcı değiştirmek = yeni bir adaptör + .env ayarı.
"""
from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass


@dataclass(frozen=True)
class LLMRequest:
    system: str                 # güvenilir talimatlar (sistem promptu)
    user: str                   # görev + bağlam + kullanıcı girdisi
    temperature: float = 0.2
    max_tokens: int = 2048
    json_mode: bool = False     # quiz gibi yapılandırılmış çıktılar için
    task: str = ""              # mod adı (yalnızca iz kaydı ve mock sağlayıcı için)
    # Kullanıcı mesajının istekten isteğe değişmeyen baş kısmı (notlar). Destekleyen sağlayıcı
    # (Claude) bunu önbelleğe yazar; aynı notlarla gelen sonraki istekler onu ucuza okur.
    cache_prefix: str = ""
    # JSON modlarda beklenen şema (Pydantic'ten). Destekleyen sağlayıcı (Ollama) çıktıyı buna zorlar;
    # küçük yerel modellerde şema hatasını büyük ölçüde önler.
    json_schema: dict | None = None


@dataclass(frozen=True)
class LLMResponse:
    text: str
    provider: str
    model: str
    input_tokens: int = 0          # toplam girdi (önbellekten okunan ve yazılan dahil)
    output_tokens: int = 0
    cache_read_tokens: int = 0     # önbellekten okunan girdi (Claude: normal fiyatın 0,1 katı)
    cache_write_tokens: int = 0    # önbelleğe yazılan girdi (Claude 5 dk: 1,25 kat, 1 saat: 2 kat)
    cache_write_mult: float = 1.25


class ProviderError(Exception):
    """Sağlayıcı hatalarını tek tipe indirger.

    kind: timeout | quota | auth | missing_key | overloaded | unavailable | bad_request | empty
    retryable: Gateway'in yeniden denemesi anlamlı mı?
    Mesaj kullanıcıya gösterilebilecek Türkçe metindir; anahtar içermez.
    """

    USER_MESSAGES = {
        "timeout": "Model zamanında yanıt vermedi. Biraz sonra tekrar dene.",
        "quota": "Model sağlayıcısının kota/hız sınırına ulaşıldı. Bir dakika bekleyip tekrar dene.",
        "missing_key": ("Sunucu API anahtarını bulamadı. .env dosyası proje klasöründe mi, "
                        "adı tam olarak '.env' mi ve sunucuyu yeniden başlattın mı?"),
        "auth": "Model sağlayıcısı API anahtarını reddetti. Anahtarı ve projesini kontrol et.",
        "overloaded": "Model şu an çok yoğun (sağlayıcı tarafında geçici bir durum).",
        "unavailable": "Model sağlayıcısına şu an ulaşılamıyor.",
        "bad_request": "Model isteği reddetti (geçersiz istek veya model adı).",
        "empty": "Model boş yanıt döndürdü.",
    }

    def __init__(self, kind: str, detail: str = "", info: dict | None = None, message: str | None = None):
        self.kind = kind
        self.detail = detail
        self.info = info or {}     # ör. kota: {"scope": "day"|"minute"|"tokens", "limit", "model", "retry_after_s", "reset_utc"}
        super().__init__(message or self.USER_MESSAGES.get(kind, "Model hatası."))

    @property
    def retryable(self) -> bool:
        return self.kind in {"timeout", "overloaded", "unavailable", "empty"}


class LLMProvider(ABC):
    name: str = "base"
    model: str = ""

    @abstractmethod
    def generate(self, req: LLMRequest) -> LLMResponse: ...
