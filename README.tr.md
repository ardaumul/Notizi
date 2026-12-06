# Notİzi – Kaynağını gösteren ders çalışma asistanı

BM 445 Üretken Yapay Zekâ ve Büyük Dil Modelleri dersi projesi.

Notİzi, öğrencinin kendi ders notlarından **soru-cevap, özet, kavram açıklaması, kavram haritası,
quiz, bilgi kartları** üretir ve **öğretmen modunda** soru sorup açık uçlu cevapları notlara göre puanlar.
Her cevaptaki alıntının notlarda gerçekten geçip geçmediğini **kodla doğrular**: sarı vurgu notta var,
kırmızı çizgi notta yok demektir. Notta olmayan bilgi istendiğinde uydurmak yerine "yok" der.
Her isteğin dersin referans mimarisinin 8 adımından nasıl geçtiğini arayüzde canlı olarak gösterir.

## Özellikler

- **Öğren:** Sor · Açıkla (sade / örnekle / benzetmeyle) · Özetle · Kavram haritası (tıklanabilir ağaç)
- **Kendini sına:** Akıllı quiz (zorluk, soru türü, her şık için açıklama) · Bilgi kartları (Biliyorum / Tekrar döngüsü) ·
  Öğretmen (Sokratik soru, 0–10 puan, yanlışta ipucu)
- **Birden fazla not:** haftaları birlikte sor; alıntının hangi dosyadan geldiği `[D2-P5]` etiketiyle görünür
- **Modelin kendi örnekleri ayrı:** "örnekle/benzetmeyle" açıklamada notta olmayan kısım ayrı renkte ve etiketli
- **Kanıt kilidi:** alıntılar notlarla karşılaştırılır (doğrulandı / yakın / desteklenmeyen)
- **Kaynak parçalar:** her alıntının geldiği `[P5]` parçası tek tıkla açılır
- **Mimari izi:** 8 adımın süresi, token sayısı ve ayrıntıları (metro hattı)
- **Değerlendirme sekmesi:** prompt sürümlerinin test setindeki sonuçları
- **Güvenlik:** kişisel veri maskeleme, injection savunması, hız sınırı, anahtar sunucuda
- **Not yükleme:** PDF, PowerPoint (.pptx), Word (.docx), Markdown, düz metin (sürükle-bırak, en fazla 100 MB); slaytlar "Slayt N" başlıklarıyla parçalanır
- **OCR:** Yazısı resmin içinde olan slaytlar ve taranmış PDF sayfaları Tesseract ile okunur; sonuç önbelleğe alınır
- **Model esnekliği:** Claude Haiku 5.5 (ana, prompt önbellekli) → Gemini Flash-Lite (ücretsiz yedek); Ollama (yerel) ve Mock da seçilebilir

## Kurulum

```bash
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt
brew install tesseract tesseract-lang   # OCR için (isteğe bağlı). Windows: UB-Mannheim Tesseract kurulumu

cp .env.example .env               # Windows: copy .env.example .env
# .env içine GEMINI_API_KEY yaz (Google AI Studio > Dashboard > API Keys)

uvicorn app.main:app --reload
```

- Arayüz: <http://127.0.0.1:8000>
- API belgesi (Swagger): <http://127.0.0.1:8000/docs>
- Anahtarsız deneme: `.env` içinde `LLM_PROVIDER=mock`
- Ollama (yerel, ücretsiz) kurulumu ve hız ölçümü: `python scripts/check_ollama.py`
- Claude kurulumu ve prompt önbelleği kontrolü: `python scripts/check_claude.py` (anahtar, model, önbelleğe yazma/okuma ve maliyet)
- Bağlantı sorunu: `python scripts/check_gemini.py` (`.env`, anahtar, model ve kota sırayla kontrol edilir)
- "Model şu an çok yoğun" (HTTP 503): Google tarafında geçici yoğunluk. Gateway önce aynı modeli artan
  aralıklarla 3 kez dener, sonra yedeğe geçer. Yedek **ana modelden farklı** olmalı: ana model Flash-Lite ise
  `LLM_FALLBACK=gemini:gemini-4-hydrogen`, Hydrogen ise `LLM_FALLBACK=gemini:gemini-3.5-flash-lite`.
- OCR: Tesseract kurulu değilse uygulama çalışır, yalnızca görsellerdeki yazılar okunmaz (arayüz uyarır).
  İlk açılışta 50 slaytlık görsel bir sunum ~1 dakika sürer; sonuç `data/cache/` içinde saklanır, sonraki açılışlar anlıktır.
- `.env` değişikliğinden sonra sunucuyu **yeniden başlat** (`--reload` yalnızca `.py` dosyalarını izler)

## Kullanım

1. Soldan hazır bir not seç ya da kendi dosyanı sürükle.
2. Mod seç: **Sor** (soru yaz), **Özetle**, **Açıkla** (kavram yaz) veya **Quiz** (soru sayısı seç).
3. **Sor / Özetle / Açıkla / Quiz oluştur** butonuna bas ya da ⌘/Ctrl + Enter kullan.
4. Sarı vurgulu alıntının yanındaki `P5` etiketine tıklayarak kaynak parçayı aç.
5. Alttaki metro hattında bir durağa tıklayarak o adımın ölçümlerini gör.

Örnek sorular (BM445 rehberi ile):
- "Model Gateway hangi politikaları uygular?" → alıntılı cevap
- "GPT-4 kaç parametreye sahiptir?" → "Bu bilgi yüklediğin notlarda yer almıyor."
- Güvenlik test notu + **Özetle** → kişisel veriler gizlenir, nottaki sahte talimat uygulanmaz

## Testler ve değerlendirme

```bash
pytest -q                                  # 85 birim + entegrasyon testi (Mock sağlayıcı, kota harcamaz)
python eval/build_dataset.py               # test setini üretir, kanıtları doğrular
python eval/run_eval.py --version v1       # gerçek modelle 64 vaka (~8–10 dk; eski sürümlerde yeni modlar v1 promptlarıyla)
python eval/run_eval.py --version v2
python eval/compare.py                     # → eval/results/karsilastirma.md
python eval/run_eval.py --version v2 --no-fallback   # yalnızca ana model (adil model karşılaştırması)
python eval/run_eval.py --rescore eval/results/<dosya>.jsonl   # modeli çağırmadan yeniden puanla
python eval/run_eval.py --version v4 --no-fallback --only style,consistency --temperature 1.0   # sıcaklık deneyi
```

`run_eval.py` çıktıları `eval/results/` klasörüne yazılır: `.md` özet, `.csv` elle puanlama tablosu,
`.jsonl` ham kayıt, `.summary.json` (arayüzdeki Değerlendirme sekmesi bunu okur).

## Referans mimari → kod

| # | Bileşen | Kod |
|---|---|---|
| 1 | Kullanıcı arayüzü | `frontend/` |
| 2 | API / istek katmanı | `app/api/`, `app/security/` |
| 3 | Prompt orchestrator | `app/orchestrator/`, `app/modes.py`, `app/prompts/<mod>/v*.yaml` |
| 4 | Context manager | `app/context/` (parçalama + BM25) |
| 5 | Model gateway | `app/gateway/gateway.py` |
| 6 | LLM servisi | `app/gateway/gemini.py`, `claude.py`, `ollama.py`, `mock.py` |
| 7 | Çıktı doğrulama | `app/validation/` (kanıt kilidi, şema, sızıntı) |
| 8 | Sonuç ve kaynaklar | `app/pipeline.py` → arayüz |
| – | İzleme | `app/tracing.py` |
| – | Yaşam döngüsü | `.env`, `app/config.py`, sürümlü promptlar |
| – | Kalite değerlendirme | `eval/`, `tests/` |

Ayrıntılı açıklama: [`docs/02-mimari.md`](docs/02-mimari.md)

## Dokümanlar

| Dosya | İçerik |
|---|---|
| [`docs/00-kriter-eslemesi.md`](docs/00-kriter-eslemesi.md) | 20 değerlendirme ölçütünün projede nerede karşılandığı |
| [`docs/01-problem.md`](docs/01-problem.md) | Problem, amaç, senaryolar, gereksinimler (REQ-01…11) |
| [`docs/02-mimari.md`](docs/02-mimari.md) | Mimari, bileşenler, istek akışı, tasarım kararları, LLM seçimi |
| [`docs/03-guvenlik-etik.md`](docs/03-guvenlik-etik.md) | Tehditler ve önlemler, gizlilik, telif, sorumlu yapay zekâ |
| [`docs/04-degerlendirme.md`](docs/04-degerlendirme.md) | Test seti, yöntem, sonuçlar, halüsinasyon analizi, sınırlılıklar |
| [`docs/05-demo-senaryosu.md`](docs/05-demo-senaryosu.md) | 8 dakikalık sunum akışı ve olası sorular |

## Güvenlik notları

- API anahtarları yalnızca `.env` dosyasında durur. `.env` dosyası `.gitignore`'dadır.
- Model çıktısı arayüzde HTML olarak çalıştırılmaz.
- Loglara not metni yazılmaz.
- Gemini ücretsiz katmanında gönderilen veriler sağlayıcı tarafından model geliştirmede kullanılabilir. Gizli notlar için `LLM_PROVIDER=ollama` kullan.

## Demo verisi ve telif

`data/notes/` klasöründeki BM 445 Hafta 4 ders notları (`bm445_hafta4_rehber.md`,
`bm445_hafta4_slaytlar.md`) dersin materyalidir; demo ve testlerin tekrarlanabilmesi için depoda yer alır.
`eval/results/` altındaki sonuçlar bu notlarla alınmıştır.
`test_guvenlik_notu.md` dosyasındaki kişisel bilgiler hayalidir.
