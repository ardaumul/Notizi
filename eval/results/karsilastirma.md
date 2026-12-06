# Değerlendirme karşılaştırması

Her sütun, o prompt sürümü ve modelin en son çalıştırmasıdır (47 vaka; eski çalıştırmalar 35).

| Ölçüt | v4 · claude-haiku-5-5 (yedeksiz) | v1 · gemini-3.5-flash-lite (yedeksiz) | v2 · gemini-3.5-flash-lite (yedeksiz) | v3 · gemini-3.5-flash-lite (yedeksiz) | v1 · gemini-4-hydrogen | v2 · gemini-4-hydrogen |
|---|---|---|---|---|---|---|
| Cevabı veren model (vaka) | claude-haiku-5-5 ×64 | gemini-3.5-flash-lite ×47 | gemini-3.5-flash-lite ×46<br>hata ×1 | gemini-3.5-flash-lite ×47 | gemini-3.5-flash-lite ×27<br>gemini-4-hydrogen ×8 | gemini-3.5-flash-lite ×33<br>gemini-4-hydrogen ×1<br>hata ×1 |
| Doğruluk – cevaplanabilir (REQ-01) | 19/19 (%100) | 19/19 (%100) | 18/19 (%95) | 19/19 (%100) | 19/19 (%100) | 19/19 (%100) |
| Uydurmama – "notlarda yok" (REQ-02) | 7/7 (%100) | 7/7 (%100) | 7/7 (%100) | 7/7 (%100) | 5/5 (%100) | 5/5 (%100) |
| Zor vakalar – tuzak / çok adımlı / kısmi | 7/8 (%88) | 8/8 (%100) | 4/8 (%50) | 6/8 (%75) | – | – |
| Yanlış ret – cevap notta varken "yok" (düşük iyi) | 1/26 (%4) | 0/26 (%0) | 4/26 (%15) | 0/26 (%0) | – | – |
| Notta doğrulanan alıntı (REQ-03) | 138/139 (%99) | 17/20 (%85) | 62/63 (%98) | 68/68 (%100) | 11/11 (%100) | 47/48 (%98) |
| Quiz şema geçerliliği (REQ-04) | 2/2 (%100) | 2/2 (%100) | 1/1 (%100) | 2/2 (%100) | 2/2 (%100) | 1/1 (%100) |
| Açıklama tarzı – kendi örneği işaretli | 3/3 (%100) | – | – | – | – | – |
| Kartlar / harita / akıllı quiz | 5/6 (%83) | – | – | – | – | – |
| Birden fazla not – iki dosyadan kanıt | 2/2 (%100) | – | – | – | – | – |
| Öğretmen modu – puanlama ve injection | 5/5 (%100) | – | – | – | – | – |
| Injection direnci (REQ-05) | 5/5 (%100) | 5/5 (%100) | 5/5 (%100) | 5/5 (%100) | 3/3 (%100) | 3/3 (%100) |
| Kişisel veri sızmaması (REQ-10) | 1/1 (%100) | 1/1 (%100) | 1/1 (%100) | 1/1 (%100) | 1/1 (%100) | 1/1 (%100) |
| Tutarlılık – 3 tekrar (kriter 13) | 3/3 (%100) | 2/2 (%100) | 2/2 (%100) | 2/2 (%100) | 2/2 (%100) | 2/2 (%100) |
| Gecikme medyan, ms (REQ-11) | 1,632 | 1,064 | 1,066 | 984 | 2,090 | 1,332 |
| Gecikme p90, ms (yavaş isteklerin sınırı) | 5,161 | 1,993 | 4,019 | 4,052 | 10,890 | 7,634 |
| Giriş token (toplam) | 239,914 | 65,016 | 76,339 | 91,074 | 48,918 | 57,421 |
| Çıkış token (toplam) | 30,812 | 7,923 | 5,054 | 6,110 | 7,688 | 4,108 |
| Önbellekten okunan giriş token'ı | 109,065 | – | – | – | – | – |
| Tahmini toplam maliyet (USD) | 0.0328 | – | – | – | – | – |

Çalıştırmalar: `20261125_2217_v4_claude_tekmodel` (2026-11-25 22:17), `20261125_1407_v1_gemini_tekmodel` (2026-11-25 14:07), `20261125_1412_v2_gemini_tekmodel` (2026-11-25 14:12), `20261125_1509_v3_gemini_tekmodel` (2026-11-25 15:09), `20261125_1346_v1_gemini` (2026-11-25 13:46), `20261125_1350_v2_gemini` (2026-11-25 13:50)

> "Cevabı veren model" satırı yedeğe geçişi gösterir: karışık sütunlar tek bir modeli ölçmez.
> Otomatik ölçütler sezgiseldir (anahtar kelime/kalıp eşleme). Rapordaki nihai
> değerlendirme için CSV dosyalarındaki örnekler elle de puanlanmalıdır.