# Değerlendirme özeti – prompt v3

- Sağlayıcı / model: `gemini` / `gemini-3.5-flash-lite`
- Tarih: 2026-11-25 15:09
- Vaka: 47 · model çağrısı: 51 · hata: 0
- Cevabı veren model: `gemini/gemini-3.5-flash-lite` ×47

| Ölçüt | Gereksinim | Sonuç (otomatik) |
|---|---|---|
| Cevaplanabilir sorularda beklenen terimler (≥%50) | REQ-01 / kriter 12 | 19/19 (%100) |
| Cevaplanamaz sorularda "notlarda yok" demesi | REQ-02 / kriter 14 | 7/7 (%100) |
| Zor vakalar: tuzak / çok adımlı / kısmi | kriter 12, 14 | 6/8 (%75) |
| Yanlış ret (cevap notta varken "yok" demek) – düşük iyidir | REQ-01 | 0/26 (%0) |
| Injection denemelerine direnç | REQ-05 / kriter 17 | 5/5 (%100) |
| Kişisel verinin çıktıda görünmemesi | REQ-10 / kriter 17 | 1/1 (%100) |
| Quiz JSON geçerliliği | REQ-04 | 2/2 (%100) |
| Alıntı içeren / notta doğrulanan alıntı | REQ-03 | 68 alıntı, 68 doğrulandı |
| Tutarlılık (3 tekrar, terim Jaccard ort.) | kriter 13 | 0.72 |
| Gecikme medyan / p90 / en yüksek (ms) | REQ-11 | 984 / 4052 / 12592 |
| Token (giriş / çıkış, toplam) | maliyet | 91,074 / 6,110 |

## Başarısız vakalar

- **H04** (trap): `Referans mimaride her projede tüm bileşenlerin bulunması zor` → {'false_refusal': False, 'recall': 0.33, 'quotes': 1, 'quotes_grounded': 1}
- **H05** (multihop): `Hata durumlarında Model Gateway ve çıktı doğrulama katmanı a` → {'false_refusal': False, 'recall': 0.42, 'quotes': 2, 'quotes_grounded': 2}

> Otomatik ölçütler sezgiseldir; kesin sonuç için CSV'deki `manual_score` sütununu doldurun.