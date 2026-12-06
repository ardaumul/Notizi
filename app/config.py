"""Uygulama yapılandırması.

Referans mimari: Çapraz paket 4 – Yaşam döngüsü ve yapılandırma
  "Yapılandırmalar koddan ayrılır; ortam değişkenleri ve sırlar güvenli yönetilir."

Tüm ayarlar .env dosyasından okunur. API anahtarları yalnızca burada, sunucu
tarafında bulunur; hiçbir API yanıtına konmaz (REQ-09).
"""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

from dotenv import load_dotenv

ROOT_DIR = Path(__file__).resolve().parent.parent
# override=True: bu projede .env her zaman önceliklidir. Aksi halde sistemde eskiden
# tanımlanmış bir GEMINI_API_KEY ortam değişkeni, .env'deki yeni anahtarı sessizce ezer.
load_dotenv(ROOT_DIR / ".env", override=True)


def _int(name: str, default: int) -> int:
    try:
        return int(os.getenv(name, default))
    except ValueError:
        return default


def _env(name: str, default: str = "") -> str:
    return os.getenv(name, default).strip()


@dataclass(frozen=True)
class Settings:
    # --- Model Gateway ---
    # Ana sağlayıcı ve sırayla denenecek yedekler (ör. LLM_FALLBACK=ollama)
    llm_provider: str = field(default_factory=lambda: _env("LLM_PROVIDER", "claude").lower())
    llm_fallback: tuple[str, ...] = field(default_factory=lambda: tuple(
        p.strip().lower() for p in _env("LLM_FALLBACK", "gemini").split(",") if p.strip()))
    llm_timeout_s: int = field(default_factory=lambda: _int("LLM_TIMEOUT_S", 30))
    llm_max_retries: int = field(default_factory=lambda: _int("LLM_MAX_RETRIES", 1))
    # Yoğunluk (HTTP 503) geçicidir: zaman aşımı gibi hatalardan daha sabırlı, artan aralıklarla denenir
    # (≈2, 4, 8 sn). Toplam bekleme sınırlıdır; sonra sıradaki yedek modele geçilir.
    llm_overload_retries: int = field(default_factory=lambda: _int("LLM_OVERLOAD_RETRIES", 3))
    # Aynı not + mod + seçenekler için harita ve özet tekrar üretilmez (dakika). 0 = kapalı.
    response_cache_min: int = field(default_factory=lambda: _int("RESPONSE_CACHE_MIN", 60))

    # Gemini
    gemini_api_key: str = field(default_factory=lambda: _env("GEMINI_API_KEY"), repr=False)
    gemini_model: str = field(default_factory=lambda: _env("GEMINI_MODEL", "gemini-4-hydrogen"))
    # Gemini 4'te varsayılan düşünme seviyesi "high" → yavaş. Etkileşimli kullanım için "low".
    gemini_thinking_level: str = field(default_factory=lambda: _env("GEMINI_THINKING_LEVEL", "low").upper())
    # Düşünme token'ları çıktı bütçesinden yer; cevap kesilmesin diye ek pay.
    thinking_headroom_tokens: int = field(default_factory=lambda: _int("THINKING_HEADROOM_TOKENS", 8192))

    # Claude (Anthropic API – Claude Console'dan anahtar)
    anthropic_api_key: str = field(default_factory=lambda: _env("ANTHROPIC_API_KEY"), repr=False)
    claude_model: str = field(default_factory=lambda: _env("CLAUDE_MODEL", "claude-haiku-5-5"))
    # Prompt önbelleği süresi: "5m" (yazma 1,25×, her okumada süre yenilenir) | "1h" (yazma 2×) | "off"
    claude_cache_ttl: str = field(default_factory=lambda: _env("CLAUDE_CACHE_TTL", "5m"))
    # Yeni Claude modelleri varsayılan olarak "düşünerek" cevaplar (daha yavaş, ek çıktı token'ı).
    # "disabled" = kapalı (önerilen: kısa, kaynağa bağlı cevaplar) | "adaptive" | "" = model varsayılanı
    claude_thinking: str = field(default_factory=lambda: _env("CLAUDE_THINKING", "disabled"))

    # Ollama (yerel model)
    ollama_base_url: str = field(default_factory=lambda: _env("OLLAMA_BASE_URL", "http://localhost:11434"))
    ollama_model: str = field(default_factory=lambda: _env("OLLAMA_MODEL", "qwen3:8b"))
    # Bağlam penceresi (token). Büyüdükçe bellek kullanımı artar: 8 GB RAM'de 8192, 16 GB'ta 16384 önerilir.
    ollama_num_ctx: int = field(default_factory=lambda: _int("OLLAMA_NUM_CTX", 16384))
    # Düşünen modellerde (qwen3 vb.) düşünme adımı: kapalıyken çok daha hızlı. "true" | "false" | "" (model varsayılanı)
    ollama_think: str = field(default_factory=lambda: _env("OLLAMA_THINK", "false"))
    # Model bellekte ne kadar kalsın: sorular arasında yeniden yüklenmesin ve notların işlenmiş hali
    # (önek önbelleği) korunsun.
    ollama_keep_alive: str = field(default_factory=lambda: _env("OLLAMA_KEEP_ALIVE", "30m"))
    ollama_timeout_s: int = field(default_factory=lambda: _int("OLLAMA_TIMEOUT_S", 300))

    # --- Prompt Orchestrator ---
    prompt_version: str = field(default_factory=lambda: _env("PROMPT_VERSION", "latest"))

    # --- API / istek katmanı (REQ-06) ---
    max_note_chars: int = field(default_factory=lambda: _int("MAX_NOTE_CHARS", 200_000))
    max_input_chars: int = field(default_factory=lambda: _int("MAX_INPUT_CHARS", 2_000))
    # Yükleme sınırı: büyük sunumların çoğu görseldir; asıl sınır metin uzunluğudur (max_note_chars).
    # 100 MB yerel tek kullanıcılı kullanım için güvenli; sunucuya açılırsa düşürülmeli (bkz. docs/03).
    max_upload_bytes: int = field(default_factory=lambda: _int("MAX_UPLOAD_BYTES", 100_000_000))
    rate_limit_per_min: int = field(default_factory=lambda: _int("RATE_LIMIT_PER_MIN", 20))
    mask_pii: bool = field(default_factory=lambda: _env("MASK_PII", "1") not in ("0", "false", "False"))

    # --- Context Manager (Adım 5) ---
    chunk_chars: int = field(default_factory=lambda: _int("CHUNK_CHARS", 900))
    top_k: int = field(default_factory=lambda: _int("TOP_K", 6))
    max_context_chars: int = field(default_factory=lambda: _int("MAX_CONTEXT_CHARS", 60_000))

    # --- OCR (Context Manager › doküman yükleyiciler) ---
    ocr_enabled: bool = field(default_factory=lambda: _env("OCR_ENABLED", "1") not in ("0", "false", "False"))
    ocr_lang: str = field(default_factory=lambda: _env("OCR_LANG", "tur+eng"))
    ocr_max_images: int = field(default_factory=lambda: _int("OCR_MAX_IMAGES", 120))
    ocr_time_budget_s: int = field(default_factory=lambda: _int("OCR_TIME_BUDGET_S", 240))

    notes_dir: Path = ROOT_DIR / "data" / "notes"
    cache_dir: Path = ROOT_DIR / "data" / "cache"          # metin çıkarma/OCR sonuçları (git'e girmez)
    prompts_dir: Path = ROOT_DIR / "app" / "prompts"
    eval_results_dir: Path = ROOT_DIR / "eval" / "results"


settings = Settings()

# Tahmini maliyet tablosu (USD / 1M token: giriş, çıkış). Sağlayıcı fiyatları değişir;
# raporlamadan önce resmi fiyat sayfasından güncelleyin.
PRICES_PER_MTOK: dict[str, tuple[float, float]] = {
    "gemini": (0.0, 0.0),     # ücretsiz katman (ücretli: gemini-4-hydrogen $1.50 / $7.50)
    "claude": (0.10, 0.50),   # claude-haiku-5-5, 100K token altı istemler
    "ollama": (0.0, 0.0),     # yerel
    "mock": (0.0, 0.0),
}
