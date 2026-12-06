"""Mock sağlayıcı – ağ yok, ücret yok, sonuç her seferinde aynı.

Neden var?
- Testler (pytest) gerçek API'ye bağlı olmadan çalışır; kota harcanmaz.
- İnternet kesilirse sunumda demo yine akar.
- Gateway'in sağlayıcıdan bağımsız olduğunu gösterir.

Davranış: istemdeki <notlar> bloğundan ilk anlamlı cümleyi alıntılar.
"""
from __future__ import annotations

import json
import re

from .base import LLMProvider, LLMRequest, LLMResponse

_NOTES_RE = re.compile(r"<notlar>(.*?)</notlar>", re.S)


class MockProvider(LLMProvider):
    name = "mock"
    model = "mock-1"

    def __init__(self) -> None:
        self.calls = 0          # testlerde "model çağrıldı mı?" kontrolü için

    def generate(self, req: LLMRequest) -> LLMResponse:
        self.calls += 1
        m = _NOTES_RE.search(req.user)
        notes = m.group(1) if m else ""
        first = next((ln.strip(" #•-*") for ln in notes.splitlines()
                      if len(ln.strip(" #•-*")) > 30), "")
        q = first[:120]
        if req.json_mode:
            m = re.search(r"tam olarak (\d+)", req.user)          # istenen soru/kart sayısına uy
            text = json.dumps(_mock_json(req.task, q, int(m.group(1)) if m else 1), ensure_ascii=False)
        elif "Örnek (notlarda yok)" in req.system and "ÖRNEKLE" in req.system:
            text = f"**Tanım:** Mock tanım «{first[:200]}»\n**Örnek (notlarda yok):** Mock örnek."
        else:
            text = f"[MOCK yanıt]\nNotlardan alıntı: «{first[:200]}»"
        return LLMResponse(text=text, provider=self.name, model=self.model,
                           input_tokens=len(req.system + req.user) // 4,
                           output_tokens=len(text) // 4)


def _mock_json(task: str, q: str, n: int = 1) -> dict:
    if task == "cards":
        return {"cards": [{"front": f"Mock kart {i}?", "back": "Mock cevap.", "quote": q} for i in range(1, n + 1)]}
    if task == "map":
        return {"title": "Mock harita", "nodes": [
            {"id": "n1", "label": "Ana konu", "parent": None, "summary": "Kök", "quote": None},
            {"id": "n2", "label": "Alt kavram", "parent": "n1", "summary": "Mock özet", "quote": q}]}
    if task == "tutor":
        return {"verdict": None, "score": None, "feedback": "", "feedback_quote": None,
                "question": "Mock soru: bu kavram ne işe yarar?", "answer_quote": q}
    return {"questions": [{"type": "coktan", "question": f"Mock soru {i}?", "options": ["A", "B", "C", "D"],
                           "answer_index": 0, "explanation": "Mock açıklama",
                           "why_wrong": ["Doğru", "Yanlış", "Yanlış", "Yanlış"], "quote": q} for i in range(1, n + 1)]}
