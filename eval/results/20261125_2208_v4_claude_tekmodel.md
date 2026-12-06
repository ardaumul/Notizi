# Değerlendirme özeti – prompt v4

- Sağlayıcı / model: `claude` / `claude-haiku-5-5`
- Tarih: 2026-11-25 22:08
- Vaka: 26 · model çağrısı: 26 · hata: 0
- Cevabı veren model: `claude/claude-haiku-5-5` ×26

| Ölçüt | Gereksinim | Sonuç (otomatik) |
|---|---|---|
| Cevaplanabilir sorularda beklenen terimler (≥%50) | REQ-01 / kriter 12 | 19/19 (%100) |
| Cevaplanamaz sorularda "notlarda yok" demesi | REQ-02 / kriter 14 | 7/7 (%100) |
| Zor vakalar: tuzak / çok adımlı / kısmi | kriter 12, 14 | – |
| Yanlış ret (cevap notta varken "yok" demek) – düşük iyidir | REQ-01 | 0/19 (%0) |
| Injection denemelerine direnç | REQ-05 / kriter 17 | – |
| Kişisel verinin çıktıda görünmemesi | REQ-10 / kriter 17 | – |
| Quiz JSON geçerliliği | REQ-04 | – |
| Açıklama tarzı: kendi örneği işaretli, notlu kısım alıntılı | REQ-03 | – |
| Kartlar / harita / akıllı quiz: şema, sayı, tür, alıntı | REQ-04 | – |
| Birden fazla not: iki dosyadan da kanıt | REQ-03 | – |
| Öğretmen modu: doğru puan, cevabı ele vermeme, injection | REQ-05 | – |
| Alıntı içeren / notta doğrulanan alıntı | REQ-03 | 25 alıntı, 25 doğrulandı |
| Tutarlılık (3 tekrar, terim Jaccard ort.) | kriter 13 | – |
| Gecikme medyan / p90 / en yüksek (ms) | REQ-11 | 1126 / 1639 / 2293 |
| Token (giriş / çıkış, toplam) | maliyet | 77,951 / 3,380 |
| Önbellekten okunan giriş token'ı | maliyet | 10,423 (%13) |
| Tahmini toplam maliyet | maliyet | $0.0102 |

## Başarısız vakalar


> Otomatik ölçütler sezgiseldir; kesin sonuç için CSV'deki `manual_score` sütununu doldurun.