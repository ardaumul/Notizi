"""Kişisel veri (PII) maskeleme – model çağrısından ÖNCE.

Referans mimari: Bölüm 9 – Güvenlik, gizlilik ve etik
  "Hassas veri sağlayıcıya gönderilmeden önce maskeleme veya anonimleştirme
   seçenekleri değerlendirilmelidir."
Neden kodda? Prompt'a "kişisel veri yazma" demek yetmez: veri yine de sağlayıcıya
gider (Gemini ücretsiz katmanında ürün geliştirmede kullanılabilir). Maskeleme
veriyi hiç göndermez (REQ-10).

TC kimlik numarası resmi kontrol basamağı algoritmasıyla doğrulanır; rastgele
11 haneli sayılar (ör. öğrenci no) gereksiz yere maskelenmez.
"""
from __future__ import annotations

import re

EMAIL = re.compile(r"\b[\w.+-]+@[\w-]+(?:\.[\w-]+)+\b")
PHONE = re.compile(r"(?<!\d)(?:\+?90[\s-]?)?0?\s?5\d{2}[\s-]?\d{3}[\s-]?\d{2}[\s-]?\d{2}(?!\d)")
ELEVEN = re.compile(r"(?<!\d)[1-9]\d{10}(?!\d)")


def is_tc_kimlik(s: str) -> bool:
    if len(s) != 11 or not s.isdigit() or s[0] == "0":
        return False
    d = [int(c) for c in s]
    d10 = ((d[0] + d[2] + d[4] + d[6] + d[8]) * 7 - (d[1] + d[3] + d[5] + d[7])) % 10
    d11 = sum(d[:10]) % 10
    return d[9] == d10 and d[10] == d11


def mask_pii(text: str) -> tuple[str, dict[str, int]]:
    counts = {"e_posta": 0, "telefon": 0, "tc_no": 0}

    def sub(pattern, label, key, check=None):
        nonlocal text

        def repl(m):
            if check and not check(m.group(0)):
                return m.group(0)
            counts[key] += 1
            return label
        text = pattern.sub(repl, text)

    sub(EMAIL, "[E-POSTA]", "e_posta")
    sub(ELEVEN, "[TC-NO]", "tc_no", is_tc_kimlik)
    sub(PHONE, "[TELEFON]", "telefon")
    return text, {k: v for k, v in counts.items() if v}
