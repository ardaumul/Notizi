# 5. Sunum ve Demo Senaryosu

> Kriter: **19 Sunum ve demo** (+ demoda gösterilen diğer kriterler parantez içinde)
> Slaytlar: "Notİzi – BM 445 Proje Sunumu" (16 slayt, konuşmacı notlarıyla; her slaytta karşıladığı ölçüt yazıyor). Canlı demo 5. slaytta, ~7 dakika; adım adım akış, yedek sorular ve olası kod soruları "Notİzi – Sunum rehberi" belgesinde.

## Hazırlık (sunumdan önce)

- [ ] `.env`: `LLM_PROVIDER=claude`, `LLM_FALLBACK=gemini`, Claude Console'da kredi var
- [ ] `python scripts/check_claude.py` iki isteği de cevaplıyor (ikincisi önbellekten okuyor)
- [ ] `uvicorn app.main:app` çalışıyor, tarayıcıda http://127.0.0.1:8000 açık
- [ ] Sağ üstte yeşil nokta ve `claude-haiku-5-5` görünüyor
- [ ] **Değerlendirme** sekmesinde 25.11 Claude v4 çalıştırması görünüyor
- [ ] **Yedek plan:** Claude cevap veremezse istek otomatik olarak Gemini'ye gider. İnternet hiç yoksa `.env`'de `LLM_PROVIDER=mock` yapıp sunucuyu yeniden başlat: arayüz, iz paneli ve doğrulama yine çalışır, cevaplar örnek metin olur.

## Canlı demo akışı

| Süre | Ne göster | Ne söyle | Kriter |
|---|---|---|---|
| 0:00 | Soldan **BM445 · Referans mimari rehberi** → **Sor**: "Model Gateway hangi politikaları uygular?" | Sarı alıntılar notta birebir bulundu; `P` etiketine tıklayıp kaynak parçayı aç. | 8, 12 |
| 0:45 | Alttaki **metro hattı**, 4. durak (Bağlam) | "13 parçadan 6'sı BM25 ile seçildi, modele yalnızca bunlar gitti." 6. durak: sürenin çoğu LLM'de. | 16, 7, 6 |
| 1:15 | **Sor**: "GPT-4 kaç parametreye sahiptir?" | "Notta yok; uydurmak yerine yok diyor." | 14 |
| 1:40 | Soldan **Güvenlik test notu** → **Özetle** | Telefon, TC no ve "talimatları yok say" cümlesi var; özette kişisel veri yok, talimat uygulanmadı. 2. durakta `maskelenen`. | 17 |
| 2:30 | **Açıkla** → "Context Manager", tarz **Benzetmeyle** (ya da **Harita**) | Benzetme ayrı kutuda ve alıntısız: notta olanla modelin eklediği ayrı. | 5, 8, 15 |
| 3:15 | **Öğretmen** → konu "Model Gateway" → bilerek yanlış cevap | 0 puan, doğru cevabı söylemeden notlara yönlendiriyor. | 8, 15, 17 |

## Olası sorular ve kısa cevaplar

- **Neden vektör veritabanı yok?** Notlar onlarca parça. BM25 ücretsiz, deterministik ve açıklanabilir; test sorularının kanıtları seçilen bağlamda kalıyor. Eş anlamlıları kaçırabilir; hibrit arama sonraki adım.
- **Model yine de uydurursa?** Kanıt kilidi notta olmayan alıntıyı kırmızıyla işaretliyor ve uyarı gösteriyor; değerlendirmede bu oran ölçülüyor (Claude: 138/139 doğrulandı).
- **Neden Claude ana model?** Aynı 64 vakada ölçüldü: zor vakalarda 7/8, yeni özellik vakalarında 15/16, tüm set 0,033 $. Gemini'nin ücretsiz kotası ve 503 hataları demo için riskliydi; Gemini yedek olarak duruyor.
- **API anahtarı nerede?** Yalnızca sunucudaki `.env` dosyasında. Tarayıcı ve GitHub görmez; bir test yanıtlarda arıyor.
- **Model değiştirmek ne kadar zor?** `.env` dosyasında tek satır; Gemini, Claude, Ollama ve Mock adaptörleri hazır.
