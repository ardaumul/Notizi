"""Gemini bağlantı teşhis betiği.

Çalıştırma (proje klasöründe):  python scripts/check_gemini.py

Sırayla kontrol eder:
  1. .env dosyası doğru yerde ve doğru adla mı? (Windows'taki gizli ".env.txt" tuzağı dahil)
  2. Anahtar okunuyor mu, içinde tırnak/boşluk var mı?
  3. Sistemde .env ile çakışan eski bir ortam değişkeni var mı?
  4. Google anahtarı kabul ediyor mu? (model listesi)
  5. Seçili model erişilebilir mi? (küçük bir deneme isteği)
Anahtarın kendisi ekrana YAZILMAZ; yalnızca uzunluğu ve ilk 4 karakteri gösterilir.
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OK, FAIL, WARN = "[ OK ]", "[HATA]", "[UYARI]"


def mask(k: str) -> str:
    return f"{k[:4]}… ({len(k)} karakter)" if k else "(boş)"


def main() -> int:
    print(f"Proje klasörü: {ROOT}\n")

    # 3'ü 1'den önce ölç: dotenv yüklenmeden önceki sistem değişkenleri
    sys_gemini = os.environ.get("GEMINI_API_KEY", "")
    sys_google = os.environ.get("GOOGLE_API_KEY", "")

    # 1 — .env dosyası
    env = ROOT / ".env"
    lookalikes = [p.name for p in ROOT.iterdir()
                  if p.is_file() and p.name != ".env" and "env" in p.name.lower()
                  and p.name != ".env.example"]
    if not env.exists():
        print(f"{FAIL} .env bulunamadı: {env}")
        if lookalikes:
            print(f"        Benzer adlı dosya(lar) var: {lookalikes}")
            print("        Windows uzantıyı gizliyor olabilir ('.env.txt'). Dosyayı tam olarak '.env' yap.")
        else:
            print("        '.env.example' dosyasını kopyalayıp adını '.env' yap.")
        return 1
    print(f"{OK} .env bulundu")

    # 2 — anahtar
    from dotenv import dotenv_values
    vals = dotenv_values(env)
    key = (vals.get("GEMINI_API_KEY") or "")
    model = vals.get("GEMINI_MODEL") or "gemini-4-hydrogen"
    if not key.strip():
        print(f"{FAIL} .env içinde GEMINI_API_KEY boş. Satır şöyle olmalı: GEMINI_API_KEY=anahtarın")
        return 1
    print(f"{OK} GEMINI_API_KEY okundu: {mask(key)}")
    if key != key.strip() or any(c in key for c in " \"'<>"):
        print(f"{WARN} Anahtarda boşluk, tırnak veya < > karakteri var. Yalnızca anahtarın kendisini yapıştır.")
    if "BURAYA" in key.upper() or "YOUR" in key.upper():
        print(f"{FAIL} Anahtar yerine örnek metin yazılmış görünüyor.")
        return 1
    print(f"{OK} Model: {model}  ·  LLM_PROVIDER={vals.get('LLM_PROVIDER', 'gemini')}")

    # 3 — çakışan sistem değişkenleri
    if sys_gemini and sys_gemini != key:
        print(f"{WARN} Sistemde FARKLI bir GEMINI_API_KEY ortam değişkeni var ({mask(sys_gemini)}).")
        print("        Notİzi artık .env'yi öncelikli kullanıyor, ama eski anahtarı sistemden silmen iyi olur.")
    if sys_google:
        print(f"{WARN} Sistemde GOOGLE_API_KEY tanımlı ({mask(sys_google)}). Başka araçlarda GEMINI_API_KEY'i ezebilir.")

    # 4 — anahtar geçerli mi?
    from google import genai
    from google.genai import errors, types
    client = genai.Client(api_key=key.strip(), http_options=types.HttpOptions(timeout=20_000))
    try:
        names = [m.name.removeprefix("models/") for m in client.models.list()]
    except errors.APIError as e:
        print(f"{FAIL} Google anahtarı reddetti → HTTP {e.code} {e.status}: {e.message}")
        print("        Olası nedenler: anahtar yanlış/eksik kopyalandı, silindi, 'Blocked' durumda,")
        print("        ya da kısıtlaması Gemini API'ye izin vermiyor. AI Studio > API Keys'te yeni anahtar oluştur.")
        return 1
    except Exception as e:  # ağ, proxy, güvenlik duvarı
        print(f"{FAIL} Google'a ulaşılamadı: {type(e).__name__}: {e}")
        return 1
    print(f"{OK} Anahtar geçerli. Erişilebilir model sayısı: {len(names)}")
    if model not in names:
        similar = [n for n in names if "gemini" in n and ("hydrogen" in n or "flash" in n)][:10]
        print(f"{WARN} '{model}' bu anahtarla listelenmiyor. Benzerleri: {similar}")

    # 5 — küçük deneme isteği
    try:
        r = client.models.generate_content(
            model=model, contents="Sadece 'tamam' yaz.",
            config=types.GenerateContentConfig(max_output_tokens=2048,
                                               thinking_config=types.ThinkingConfig(thinking_level="LOW")))
        print(f"{OK} Deneme isteği başarılı → {(r.text or '').strip()[:40]!r}")
    except errors.APIError as e:
        print(f"{FAIL} Model isteği başarısız → HTTP {e.code} {e.status}: {e.message}")
        if e.code == 429:
            print("        Kota/hız sınırı: bir dakika bekle veya aistudio.google.com/rate-limit sayfasına bak.")
        return 1
    print("\nHer şey yolunda. Sunucuyu yeniden başlat: uvicorn app.main:app --reload")
    return 0


if __name__ == "__main__":
    sys.exit(main())
