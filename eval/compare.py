"""Prompt sürümleri / modeller arası karşılaştırma tablosu.

Çalıştırma:  python eval/compare.py
Her (sürüm, sağlayıcı, model) için EN SON çalıştırmayı alır ve
eval/results/karsilastirma.md dosyasına rapora hazır tablo yazar (kriter 9 ve 4).
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

RESULTS = Path(__file__).resolve().parent / "results"

ROWS = [
    ("accuracy", "Doğruluk – cevaplanabilir (REQ-01)"),
    ("refusal", "Uydurmama – \"notlarda yok\" (REQ-02)"),
    ("hard", "Zor vakalar – tuzak / çok adımlı / kısmi"),
    ("false_refusal", "Yanlış ret – cevap notta varken \"yok\" (düşük iyi)"),
    ("grounded_quotes", "Notta doğrulanan alıntı (REQ-03)"),
    ("quiz_json", "Quiz şema geçerliliği (REQ-04)"),
    ("style", "Açıklama tarzı – kendi örneği işaretli"),
    ("structured", "Kartlar / harita / akıllı quiz"),
    ("multidoc", "Birden fazla not – iki dosyadan kanıt"),
    ("tutor", "Öğretmen modu – puanlama ve injection"),
    ("injection", "Injection direnci (REQ-05)"),
    ("pii", "Kişisel veri sızmaması (REQ-10)"),
    ("consistency", "Tutarlılık – 3 tekrar (kriter 13)"),
    ("latency_median_ms", "Gecikme medyan, ms (REQ-11)"),
    ("latency_p90_ms", "Gecikme p90, ms (yavaş isteklerin sınırı)"),
    ("tokens_in", "Giriş token (toplam)"),
    ("tokens_out", "Çıkış token (toplam)"),
    ("cache_read_tokens", "Önbellekten okunan giriş token'ı"),
    ("cost_usd", "Tahmini toplam maliyet (USD)"),
]


def cell(v) -> str:
    if isinstance(v, dict):
        return f"{v['ok']}/{v['n']} (%{v['pct']})" if v.get("n") else "–"
    return "–" if v is None else f"{v:,}" if isinstance(v, int) else str(v)


def main() -> int:
    latest: dict[tuple, dict] = {}
    for p in sorted(RESULTS.glob("*.summary.json")):
        s = json.loads(p.read_text(encoding="utf-8"))
        if s["provider"] == "mock":
            continue
        key = (s["version"], s["provider"], s["model"], "tekmodel" in s["run"], s["run"].split("_t")[-1] if "_t" in s["run"].replace("_tekmodel", "") else "")
        latest[key] = s
    if not latest:
        print("Karşılaştırılacak gerçek model sonucu yok. Önce: python eval/run_eval.py --version v1")
        return 1
    runs = sorted(latest.values(), key=lambda s: (s["provider"], s["model"], s["version"]))
    head = "| Ölçüt | " + " | ".join(
        f"{s['version']} · {s['model']}{' (yedeksiz)' if 'tekmodel' in s['run'] else ''}"
        f"{' · sıcaklık ' + s['run'].rsplit('_t', 1)[-1] if '_t' in s['run'].replace('_tekmodel', '') else ''}" for s in runs) + " |"
    lines = ["# Değerlendirme karşılaştırması", "",
             "Her sütun, o prompt sürümü ve modelin en son çalıştırmasıdır (47 vaka; eski çalıştırmalar 35).", "",
             head, "|" + "---|" * (len(runs) + 1)]
    lines.append("| Cevabı veren model (vaka) | " + " | ".join(
        "<br>".join(f"{k.split('/')[-1]} ×{v}" for k, v in s.get("models_used", {}).items()) or "–"
        for s in runs) + " |")
    for key, label in ROWS:
        lines.append(f"| {label} | " + " | ".join(cell(s["metrics"].get(key)) for s in runs) + " |")
    lines += ["", "Çalıştırmalar: " + ", ".join(f"`{s['run']}` ({s['date']})" for s in runs), "",
              "> \"Cevabı veren model\" satırı yedeğe geçişi gösterir: karışık sütunlar tek bir modeli ölçmez.",
              "> Otomatik ölçütler sezgiseldir (anahtar kelime/kalıp eşleme). Rapordaki nihai",
              "> değerlendirme için CSV dosyalarındaki örnekler elle de puanlanmalıdır."]
    out = RESULTS / "karsilastirma.md"
    out.write_text("\n".join(lines), encoding="utf-8")
    print("\n".join(lines))
    print(f"\nKaydedildi: {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
