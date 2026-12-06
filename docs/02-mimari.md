# 2. Mimari ve Teknik Açıklama

> Referans mimari: BM 445 Hafta 4 – "LLM Uygulamaları için Referans Mimari"
> Kriterler: **4 LLM seçimi · 6 API kullanımı · 7 Girdi tasarımı · 16 Teknik açıklama**

## 2.1 Genel bakış

```mermaid
flowchart LR
    U([Öğrenci]) --> UI[1 · Arayüz<br/>frontend/]
    UI -->|POST /api/run| API[2 · API katmanı<br/>doğrulama · hız sınırı · PII maskeleme]
    API --> CM[4 · Context Manager<br/>parçalama · BM25]
    CM --> PO[3 · Prompt Orchestrator<br/>YAML şablon · sürüm]
    PO --> GW[5 · Model Gateway<br/>timeout · retry · yedek · maliyet]
    GW --> LLM[(6 · LLM<br/>Gemini / Claude / Ollama)]
    LLM --> GW
    GW --> VAL[7 · Çıktı doğrulama<br/>kanıt kilidi · şema · sızıntı]
    VAL --> RES[8 · Sonuç ve kaynaklar]
    RES --> UI
    subgraph Çapraz hizmetler
      SEC[Güvenlik]
      OBS[İzleme · trace]
      EV[Kalite değerlendirme]
      LC[Yaşam döngüsü · .env · prompt sürümleri]
    end
```

Her istek bir `Trace` nesnesi taşır (`app/tracing.py`). Her adım süresini ve kısa ayrıntısını
bu nesneye yazar. Arayüzdeki **"Bu cevap nasıl üretildi?"** metro hattı bu kaydı gösterir.
Böylece referans mimari slayttan değil, çalışan sistemden izlenebilir.

## 2.2 Bileşenler

| # | Bileşen | Dosya | Ne yapar | Neden böyle |
|---|---|---|---|---|
| 1 | Kullanıcı arayüzü | `frontend/index.html`, `app.js`, `style.css` | Çoklu not seçme/yükleme, 7 mod ve seçenekleri, sonuç, kaynaklar, quiz, kart döngüsü, kavram haritası (SVG), öğretmen sohbeti, iz paneli, değerlendirme sekmesi | Ayrı istemci: yalnızca `/api` ile konuşur, API anahtarını hiç görmez. Model çıktısı `textContent` ile basılır (HTML çalıştırılmaz). |
| 2 | API / istek katmanı | `app/api/routes.py`, `schemas.py` | Girdi doğrulama, boyut/tür sınırı, hız sınırı, kişisel veri maskeleme | Geçersiz istekte model hiç çağrılmaz (maliyet + güvenlik). Ayrı API Gateway servisi yerine backend modülü (Slayt 7). |
| 3 | Prompt Orchestrator | `app/orchestrator/orchestrator.py`, `app/modes.py`, `app/prompts/` | Sistem talimatı + seçenek kuralları + şablon + bağlam + girdiyi birleştirir; bir sürüm modda yoksa ondan küçük en yeni sürümü kullanır | Promptlar kodda değil sürümlü YAML'da: değişiklik geçmişi ve sürüm karşılaştırması mümkün. Seçenek değerleri sabit listeden gelir; sistem talimatına yalnızca YAML'daki kural metni girer (kullanıcı metni asla). |
| 4 | Context Manager | `app/context/loaders.py`, `ocr.py`, `chunker.py`, `bm25.py`, `manager.py` | Dosyadan metin çıkarır (txt, md, pdf, pptx); yazısı görselde olan slayt/sayfaları Tesseract ile OCR'lar (güven puanı düşük satırları ve tekrar eden logo yazılarını atar, sonucu diske önbellekler); notu (çoklu notta her dosyayı ayrı) `[P1]…` / `[D2-P1]…` parçalarına böler; moda göre strateji seçer: soru → BM25 `TOP_K`, özet → tüm not, quiz/kart → odak konu varsa BM25 yoksa notun her yerinden eşit aralıklı örnek, harita → her parçanın başlığı ve ilk satırları (iskelet), öğretmen → son soru + cevapla BM25 | Kaynak gösterme için parça kimliği şart. BM25: ek maliyet yok, deterministik, açıklanabilir. Kısa notlarda retrieval yapılmaz (rehber §7). |
| 5 | Model Gateway | `app/gateway/gateway.py` | Sağlayıcı seçimi, timeout, sınırlı retry (yoğunlukta/503 üstel bekleme + rastgelelik, toplam bekleme ≤16 sn), yedek sağlayıcıya geçiş, token ve maliyet; harita ve özet için süreli cevap önbelleği (`app/pipeline.py`) | Sağlayıcı ayrıntıları iş mantığına dağılmaz; model değiştirmek `.env` ayarıdır. |
| 6 | LLM servisi | `app/gateway/gemini.py`, `claude.py`, `ollama.py`, `mock.py` | Sağlayıcıya özgü istek/yanıt dönüşümü, hata türlerini tek tipe indirme | İki farklı adaptör ailesi (SDK ve doğrudan HTTP) aynı arayüzü uygular. Mock: testler ve internetsiz demo. |
| 7 | Çıktı doğrulama | `app/validation/evidence.py`, `validator.py` | Kanıt kilidi (metin ve JSON alanları), quiz/kart/harita/öğretmen şemaları (Pydantic; harita için tek kök ve döngüsüzlük) + 1 kez yeniden üretim, sistem promptu sızıntısı, "notta yok" tespiti | Model çıktısı doğrudan güvenilir kabul edilmez (rehber §9). Halüsinasyon kontrolü modele değil koda dayanır. |
| 8 | Sonuç ve kaynaklar | `app/pipeline.py` | Cevap + doğrulanmış alıntılar + kullanılan parçalar + meta | Kullanıcı her iddianın dayanağını tek tıkla görür. |

`app/pipeline.py` adımları **sırayla** çağırır. "Mimari kodda nerede?" sorusunun cevabı bu dosyadır.

## 2.3 Bir isteğin yolculuğu (örnek)

Soru: *"Model Gateway hangi politikaları uygular?"* – not: BM445 rehberi (9.545 karakter)

1. **Arayüz** isteği `POST /api/run` ile gönderir: `{mode: "ask", note_text, input, prompt_version: "v2"}`.
2. **API katmanı** boş/uzun girdi kontrolü yapar, hız sınırını sayar, e-posta/telefon/TC no maskeler.
3. **Context Manager** notu 13 parçaya böler. Not 6.000 karakterden uzun olduğu için BM25 ile en ilgili 6 parçayı seçer (en yüksek: P5).
4. **Prompt Orchestrator** `ask/v2.yaml` şablonunu doldurur: sistem kuralları + `<notlar>[P2]…[P12]</notlar>` + soru.
5. **Model Gateway** Gemini'yi çağırır. Geçici hata olursa 1 kez yeniden dener, kota hatasında tanımlıysa yedeğe geçer.
6. **LLM** cevabı üretir. Ölçümlere göre toplam sürenin ~%96'sı bu adımda geçer.
7. **Çıktı doğrulama** cevaptaki `«…»` alıntılarını parçalarda arar: *doğrulandı / yakın / desteklenmeyen*.
8. **Sonuç**: cevap, alıntı durumları, kullanılan parçalar ve token/maliyet bilgisi arayüze döner.

## 2.4 Tasarım kararları ve bilinçli sadeleştirmeler

| Karar | Gerekçe |
|---|---|
| API Gateway ayrı servis değil | Tek kullanıcılı yerel prototip; Slayt 7 "küçük prototipte backend içinde olabilir". |
| Vektör veritabanı / embedding yok | Tek not, onlarca parça: BM25 yeterli, ücretsiz ve açıklanabilir. Test setindeki 19 sorunun hepsinde kanıt seçilen bağlamda kalıyor (`test_retrieval_keeps_evidence_for_all_answerable_cases`). |
| Fine-tuning yok | Görev bağlam + prompt ile çözülebiliyor; rehber "fine-tuning varsayılan seçenek değildir". |
| Veritabanı / kullanıcı hesabı yok | Notlar yalnızca istek süresince bellekte; kalıcı kişisel veri tutulmaz (gizlilik). |
| Bellek içi hız sınırı | Tek süreç için yeterli; dağıtık kurulumda Redis gibi paylaşılan bir sayaç gerekirdi. |
| Kanıt kilidi kodla | Modelin "kaynağım şu" beyanına güvenmek yerine deterministik metin eşleştirme. |

## 2.5 LLM seçimi (kriter 4)

| Seçenek | Rol | Gerekçe | Dikkat |
|---|---|---|---|
| **Claude Haiku 5.5** (`claude-haiku-5-5`) | **Ana model** (ücretli, çok ucuz) | Kota sorunu yok; Türkçe ve JSON çıktısı güçlü; çok düşük fiyat (100 bin token altı istemlerde 0,10 $ / 0,50 $ milyon token); **prompt önbelleği**: aynı notlarla gelen istekler notları normal fiyatın 0,1 katına okur | Claude Console'da ayrı ödeme gerekir (claude.ai Pro aboneliği API'yi kapsamaz) |
| **Gemini 3.5 Flash-Lite** (`gemini-3.5-flash-lite`) | Yedek model (ücretsiz); v1–v3'te ana model | Hızlı (medyan ~1 sn), ücretsiz katman; v1–v3 ölçümleri bu modelle | Ücretsiz katmanda yoğunluk (HTTP 503) ve günlük kota; veriler ürün geliştirmede kullanılabilir |
| Gemini 4 Hydrogen | İlk ana model (bırakıldı) | Eksik bağlamda tahmin yerine bunu belirtiyor | Ücretsiz katmanda **20 istek/gün** (Kasım 2026): değerlendirme betiği tek başına aşıyor; sık 503 |
| Ollama (yerel) | Gizli not modu / internetsiz yedek | Veri bilgisayardan çıkmaz, ücretsiz | Kalite ve hız donanıma ve modele bağlı |

**Neden Claude ana, Gemini yedek?** Proje ücretsiz Gemini ile başladı. Ölçümler sırasında üç sorun çıktı:
Hydrogen'in günlük 20 istek sınırı, Flash-Lite'ta sık "yoğunluk" (503) hataları ve değerlendirme
çalıştırmalarının (~70 istek) ücretsiz kotayı bir günde tüketmesi. Önce Claude yedek olarak eklendi; ardından
aynı 64 vakalık setle iki model yedeksiz ölçüldü (bkz. `04-degerlendirme.md`). Claude zor vakalarda daha iyi
(7/8 ↔ 6/8), yeni özelliklerin hepsini geçti ve tam set yalnızca **0,033 $** tuttu (prompt önbelleğiyle girdinin
%45'i 0,1 kat fiyattan okundu). Sunum ve demo sırasında kota/503 riski alınmaması için **Claude ana model** yapıldı;
Gemini Flash-Lite ücretsiz yedek olarak zincirde kaldı: Claude cevap veremezse (yoğunluk, zaman aşımı, kredi
bitti) istek Gemini'ye gider ve arayüzde "Yedek modelle cevaplandı" rozeti çıkar. Bedeli: aynı oturumda cevaplar
iki farklı modelden gelebilir (arayüzde ve izde hangi modelin cevapladığı görünür); model karşılaştırması bu yüzden
her model için ayrı ve yedeksiz yapılır (`--provider gemini|claude --no-fallback`).

**Prompt önbelleği nasıl çalışır?** Orchestrator kullanıcı mesajını iki kısma ayırır: `<notlar>…</notlar>`
(istekten isteğe aynı) ve soru/odak konu/öğretmen geçmişi (değişen). Claude adaptörü ilk kısmı `cache_control`
ile işaretler. Aynı modda aynı notlarla 5 dakika içinde gelen her istek sistem talimatı + notları önbellekten
okur; önbellek her okumada 5 dakika daha uzar. Öğretmen modunda (her tur notları yeniden gönderir) ve kısa
notlarda soru-cevapta en büyük kazanç buradadır. Metin çıkarma (PDF/PPTX/OCR) ise ayrıca diske
önbelleklenir: bir dosya yalnızca bir kez okunur. İz panelinde ve değerlendirme özetinde önbellekten okunan
token sayısı ve önbellek dahil maliyet gösterilir.

**Ağ sorunları (ölçümle bulundu).** Tarayıcı testlerinde Claude isteklerinin yaklaşık yarısı zaman aşımına
düştü; art arda istek gönderen betik ise hiç hata vermedi. İki neden vardı:
1. Cevap tek parça bekleniyordu ve 30 sn sınırı uzun JSON üreten modlara (quiz, harita) dar geliyordu.
   Çözüm: cevap **akışla (SSE)** okunuyor; zaman aşımı "45 sn hiç veri gelmemesi" anlamına geliyor, toplam üst
   sınır 2 dk.
2. Asıl neden bağlantı kurulamamasıydı: ev ağında IPv6 yolu bozuk (`curl -4` 0,05 sn'de bağlandı, `curl -6`
   10 sn'de zaman aşımına düştü). Tarayıcı ve curl IPv4'e kendiliğinden geçer, httpx geçmez. Betik tek açık
   bağlantıyı yeniden kullandığı için sorunu göstermedi; tarayıcıda okuma molalarından sonra her istek yeni
   bağlantı kuruyordu. Çözüm: Claude adaptörü IPv4 ile bağlanır; IPv4 kurulamazsa bir kez IPv4+IPv6'ya geçer.
   Hata mesajı da nedeni ayırt eder ("sunucuya bağlanılamadı" ↔ "model hiç veri göndermedi").

Seçim **ölçümle** doğrulanır: `python eval/run_eval.py` farklı `.env` ayarlarıyla çalıştırılır,
`python eval/compare.py` sonuçları yan yana koyar (doğruluk, uydurmama, gecikme, token).

## 2.6 Klasör yapısı

```
app/
  api/            2 · API katmanı (routes, şemalar)
  orchestrator/   3 · Prompt Orchestrator
  prompts/        3 · Sürümlü prompt şablonları (ask, summary, explain, quiz × v1, v2)
  context/        4 · Context Manager (parçalama, BM25)
  gateway/        5–6 · Model Gateway + sağlayıcı adaptörleri
  validation/     7 · Çıktı doğrulama, kanıt kilidi
  security/       Çapraz: PII maskeleme, hız sınırı
  tracing.py      Çapraz: izleme
  pipeline.py     Uçtan uca akış
frontend/         1 · Arayüz
eval/             Çapraz: test seti, değerlendirme, karşılaştırma
tests/            Birim ve entegrasyon testleri (pytest)
data/notes/       Demo notları
docs/             Proje dokümanları
scripts/          Bağlantı teşhis betiği
```
