# Değerlendirme Ölçütleri → Projede Nerede?

BM 445 proje değerlendirme ölçütlerinin (20 × 5 puan) her biri için kanıtın yeri.
**Durum** sütunu: ✅ hazır · 🟡 gerçek modelle çalıştırılıp sonuç eklenmeli.

| # | Kriter | Projede karşılığı | Durum |
|---|---|---|---|
| 1 | Problem tanımı | `docs/01-problem.md` §1.1 – kaynaktan kopma ve doğrulanamama problemi | ✅ |
| 2 | Amaç ve hedef | `docs/01-problem.md` §1.2 – H1–H5 hedefleri | ✅ |
| 3 | Kullanım senaryosu | `docs/01-problem.md` §1.4 – S1–S5 senaryoları, hedef kullanıcı, girdi/çıktı | ✅ |
| 4 | LLM seçimi | `docs/02-mimari.md` §2.5 – Claude Haiku 5.5 ana, Gemini Flash-Lite yedek; gerekçe ve aynı vakalarla karşılaştırma (`eval/compare.py`, `docs/04-degerlendirme.md`) | ✅ |
| 5 | Prompt tasarımı | `app/prompts/<mod>/v*.yaml` – rol, kurallar, sınırlayıcılar (`<notlar>`), çıktı biçimi, JSON şeması; 7 mod; seçenek kuralları (`option_rules`: açıklama tarzı, quiz zorluğu/türü) sabit listeden sistem talimatına girer, serbest metin girmez | ✅ |
| 6 | LLM API kullanımı | `app/gateway/` – Gemini SDK, Claude Messages API, Ollama; timeout, retry, yedek sağlayıcı, token/maliyet | ✅ |
| 7 | Girdi tasarımı | `app/api/routes.py` (doğrulama, PII maskeleme, moda özel seçenek şeması `app/modes.py`), `app/context/` (parçalama + BM25, `[P3]` / çoklu notta `[D2-P3 · dosya]` etiketleri; moda göre 5 bağlam stratejisi) | ✅ |
| 8 | Çıktı kalitesi | `app/validation/` – kanıt kilidi (metin ve JSON alanlarında), quiz/kart/harita/öğretmen şemaları + yeniden üretim, ağaç doğrulaması (tek kök, döngü yok), sızıntı kontrolü; arayüzde vurgulu alıntılar, modelin kendi örneği ayrı renkte | ✅ |
| 9 | Prompt iyileştirme | v1 → v2 → v3 → v4 (her YAML'daki `changelog`; v3 yanlış ret regresyonunu ölçümle düzeltti), `eval/run_eval.py --version …`, `eval/compare.py` | ✅ v1–v3 ölçüldü |
| 10 | Uygulama geliştirme | Çalışan FastAPI + web arayüzü; 7 mod (Öğren: Sor, Açıkla, Özetle, Harita · Kendini sına: Quiz, Kartlar, Öğretmen); çoklu not; OCR; `uvicorn app.main:app` | ✅ |
| 11 | Test senaryoları | `eval/dataset.jsonl` – 68 vaka, 14 kategori (12 zor vaka, 16 yeni özellik vakası); `tests/` – 82 otomatik birim ve entegrasyon testi | ✅ |
| 12 | Doğruluk | `eval/run_eval.py` – cevaplanabilir 19 soruda terim örtüşmesi + CSV ile elle puanlama | 🟡 |
| 13 | Tutarlılık | C01–C03 vakaları – aynı istek 3 kez, terim Jaccard; tarza göre sıcaklık (sade 0.2, örnek 0.5, benzetme 0.7); `--temperature` ile sıcaklık deneyi | 🟡 sıcaklık deneyi çalıştırılmalı |
| 14 | Hata/halüsinasyon analizi | Cevaplanamaz 5 soru, kanıt kilidi "desteklenmeyen" alıntılar, `docs/04-degerlendirme.md` §4 örnek tablosu | 🟡 örnekler eklenmeli |
| 15 | Kullanılabilirlik | `frontend/` – iki gruplu mod kartları, aranabilir çoklu not seçici, sürükle-bırak yükleme, hata ipuçları, etkileşimli quiz, kart tekrar döngüsü (klavye: Boşluk/1/2), tıklanabilir kavram haritası, öğretmen sohbeti, mobil uyum | ✅ |
| 16 | Teknik açıklama | `docs/02-mimari.md`, arayüzdeki "Bu cevap nasıl üretildi?" metro hattı (her adımın ölçümü) | ✅ |
| 17 | Etik ve güvenlik | `docs/03-guvenlik-etik.md`; PII maskeleme (notlar, cevaplar, öğretmen geçmişi), injection savunması (öğrenci cevabıyla puan istemek dahil – T05), anahtar yönetimi, telif notu, sorumluluk uyarısı | ✅ |
| 18 | Dokümantasyon | `README.md` (kurulum, kullanım, örnekler), `docs/`, koddaki modül açıklamaları | ✅ |
| 19 | Sunum ve demo | Slaytlar (16 slayt, konuşmacı notlarıyla; 2. slayt ölçüt → slayt haritası) + `docs/05-demo-senaryosu.md` – 4 dakikalık canlı demo, yedek plan (Gemini yedeği, Mock) | ✅ |
| 20 | Sonuç ve değerlendirme | `docs/04-degerlendirme.md` §5–6 – sonuçlar, sınırlılıklar, geliştirme önerileri | 🟡 sayılar eklenmeli |

## 🟡 olanları tamamlamak için (≈15 dakika)

```bash
source .venv/bin/activate
python eval/run_eval.py --version v1
python eval/run_eval.py --version v2
python eval/compare.py          # → eval/results/karsilastirma.md
```

Sonra `eval/results/karsilastirma.md` tablosunu `docs/04-degerlendirme.md` §3'e kopyala ve
CSV dosyalarından 3–4 başarısız örneği §4'e yaz.
