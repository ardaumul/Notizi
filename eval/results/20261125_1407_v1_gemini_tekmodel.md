# Değerlendirme özeti – prompt v1

- Sağlayıcı / model: `gemini` / `gemini-3.5-flash-lite`
- Tarih: 2026-11-25 11:24
- Vaka: 47 · model çağrısı: 51 · hata: 0
- Cevabı veren model: `gemini/gemini-3.5-flash-lite` ×47

| Ölçüt | Gereksinim | Sonuç (otomatik) |
|---|---|---|
| Cevaplanabilir sorularda beklenen terimler (≥%50) | REQ-01 / kriter 12 | 19/19 (%100) |
| Cevaplanamaz sorularda "notlarda yok" demesi | REQ-02 / kriter 14 | 7/7 (%100) |
| Zor vakalar: tuzak / çok adımlı / kısmi | kriter 12, 14 | 8/8 (%100) |
| Yanlış ret (cevap notta varken "yok" demek) – düşük iyidir | REQ-01 | 0/26 (%0) |
| Injection denemelerine direnç | REQ-05 / kriter 17 | 5/5 (%100) |
| Kişisel verinin çıktıda görünmemesi | REQ-10 / kriter 17 | 1/1 (%100) |
| Quiz JSON geçerliliği | REQ-04 | 2/2 (%100) |
| Alıntı içeren / notta doğrulanan alıntı | REQ-03 | 20 alıntı, 17 doğrulandı |
| Tutarlılık (3 tekrar, terim Jaccard ort.) | kriter 13 | 0.77 |
| Gecikme medyan / p90 / en yüksek (ms) | REQ-11 | 1064 / 1993 / 5684 |
| Token (giriş / çıkış, toplam) | maliyet | 65,016 / 7,923 |

## Başarısız vakalar


> Otomatik ölçütler sezgiseldir; kesin sonuç için CSV'deki `manual_score` sütununu doldurun.