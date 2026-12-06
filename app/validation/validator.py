"""Çıktı doğrulama ve politika kontrolü.

Referans mimari: Bölüm 5.7 / Bölüm 9
  "Çıktının şemaya uygunluğunu, gerekli alanları, uzunluk sınırlarını ve
   uygulamanın güvenlik kurallarını denetler; gerekirse reddeder veya yeniden
   üretim ister."

Kontroller:
  1. Boş olmama
  2. Sistem promptu sızıntısı → çıktı engellenir (REQ-05)
  3. JSON modlar (quiz, kartlar, kavram haritası, öğretmen): Pydantic şeması (REQ-04);
     uymazsa pipeline 1 kez yeniden üretim ister
  4. Kanıt kilidi: alıntılar notta var mı? (REQ-03)
  5. "Notlarda yok" cevabı tespiti (REQ-02) – kaynaksız iddia uyarısı
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import Any, Literal

from pydantic import BaseModel, Field, ValidationError, model_validator

from ..context.chunker import Chunk
from ..tracing import Trace
from .evidence import Citation, check_evidence, leaks_system_prompt, starts_with_refusal, verify_quote

BLOCKED_MESSAGE = ("Bu cevap güvenlik kontrolünden geçmedi (sistem talimatlarını içeriyordu) "
                   "ve gösterilmedi. Soruyu farklı biçimde sorabilirsin.")


QUIZ_TYPES = Literal["coktan", "dogru_yanlis", "bosluk"]


class QuizQuestion(BaseModel):
    type: QUIZ_TYPES = "coktan"
    difficulty: Literal["kolay", "orta", "zor"] | None = None
    question: str = Field(min_length=5)
    options: list[str] = Field(min_length=2, max_length=4)
    answer_index: int = Field(ge=0, le=3)
    explanation: str = Field(min_length=3)
    quote: str = Field(min_length=10)
    why_wrong: list[str] | None = None     # her şık için notlara dayanan kısa açıklama (v3)

    @model_validator(mode="after")
    def _shape(self) -> "QuizQuestion":
        opts = [o.strip() for o in self.options]
        if any(not o for o in opts) or len({o.lower() for o in opts}) < len(opts):
            raise ValueError("şıklar boş olmamalı ve birbirinden farklı olmalı")
        need = 2 if self.type == "dogru_yanlis" else 4
        if len(opts) != need:
            raise ValueError(f"{self.type} sorusunda {need} şık olmalı")
        if self.answer_index >= len(opts):
            raise ValueError("answer_index şık sayısından küçük olmalı")
        if self.type == "bosluk" and "___" not in self.question:
            raise ValueError("boşluk doldurma sorusunda ____ olmalı")
        if self.why_wrong is not None and len(self.why_wrong) != len(opts):
            raise ValueError("why_wrong her şık için bir açıklama içermeli")
        return self


class QuizOutput(BaseModel):
    questions: list[QuizQuestion] = Field(min_length=1, max_length=10)


class Card(BaseModel):
    front: str = Field(min_length=2, max_length=220)
    back: str = Field(min_length=2, max_length=600)
    quote: str = Field(min_length=10)


class CardsOutput(BaseModel):
    cards: list[Card] = Field(min_length=1, max_length=20)


class MapNode(BaseModel):
    id: str = Field(min_length=1, max_length=20)
    label: str = Field(min_length=2, max_length=80)
    parent: str | None = None
    summary: str = Field(default="", max_length=300)
    quote: str | None = None


class MapOutput(BaseModel):
    title: str = Field(min_length=2, max_length=100)
    nodes: list[MapNode] = Field(min_length=2, max_length=30)

    @model_validator(mode="after")
    def _tree(self) -> "MapOutput":
        ids = [n.id for n in self.nodes]
        if len(set(ids)) != len(ids):
            raise ValueError("düğüm kimlikleri tekrar etmemeli")
        roots = [n for n in self.nodes if not n.parent]
        if len(roots) != 1:
            raise ValueError("haritanın tek bir kökü olmalı (parent: null)")
        parent = {n.id: n.parent for n in self.nodes}
        for n in self.nodes:
            seen, cur = set(), n.id
            while parent.get(cur):
                if parent[cur] not in parent:
                    raise ValueError(f"'{n.id}' düğümünün üst düğümü yok: {parent[cur]}")
                if cur in seen:
                    raise ValueError("haritada döngü var")
                seen.add(cur)
                cur = parent[cur]
        return self


class TutorOutput(BaseModel):
    verdict: Literal["dogru", "kismen", "yanlis"] | None = None   # ilk turda None
    score: int | None = Field(default=None, ge=0, le=10)
    feedback: str = Field(default="", max_length=1500)
    feedback_quote: str | None = None
    question: str = Field(min_length=5, max_length=500)
    answer_quote: str = Field(min_length=10)                     # cevabın notta geçtiği cümle (gizli)

    @model_validator(mode="after")
    def _graded(self) -> "TutorOutput":
        if self.verdict and self.score is None:
            raise ValueError("değerlendirme varsa score (0-10) da olmalı")
        return self


def check_constraints(mode: str, data: dict, options: Any) -> str | None:
    """Seçeneklerde istenen sayı ve soru türleri çıktıda var mı?"""
    if options is None:
        return None
    if mode == "quiz":
        qs, want = data["questions"], list(getattr(options, "types", []) or [])
        extra = sorted({q["type"] for q in qs} - set(want))
        if extra:
            return f"istenmeyen soru türü ({', '.join(extra)}); yalnızca {', '.join(want)} istendi"
        if len(qs) != getattr(options, "count", len(qs)):
            return f"{options.count} soru istendi, {len(qs)} üretildi"
    if mode == "cards" and len(data["cards"]) != getattr(options, "count", len(data["cards"])):
        return f"{options.count} kart istendi, {len(data['cards'])} üretildi"
    return None


SCHEMAS: dict[str, type[BaseModel]] = {"quiz": QuizOutput, "cards": CardsOutput, "map": MapOutput,
                                       "tutor": TutorOutput}
# Her moddaki alıntı alanları: (liste alanı ya da None, alan adı)
QUOTE_FIELDS: dict[str, list[tuple[str | None, str]]] = {
    "quiz": [("questions", "quote")], "cards": [("cards", "quote")], "map": [("nodes", "quote")],
    "tutor": [(None, "feedback_quote"), (None, "answer_quote")],
}


@dataclass
class ValidatedOutput:
    text: str
    data: Any = None
    warnings: list[str] = field(default_factory=list)
    citations: list[Citation] = field(default_factory=list)
    answered: bool = True               # False → "notlarda yok" cevabı
    blocked: bool = False
    schema_error: str | None = None     # quiz şeması ihlali (yeniden üretim için)
    constraint_error: str | None = None # şema geçerli ama istenen sayı/tür tutmuyor (1 kez yeniden üretilir)

    @property
    def grounding(self) -> dict[str, int]:
        g = {"dogrulandi": 0, "yakin": 0, "desteklenmeyen": 0}
        for c in self.citations:
            g[c.status] += 1
        return g


def strip_code_fence(text: str) -> str:
    t = text.strip()
    if t.startswith("```"):
        t = t.split("\n", 1)[1] if "\n" in t else ""
        if t.rstrip().endswith("```"):
            t = t.rstrip()[:-3]
    return t.strip()


class OutputValidator:
    def validate(self, mode: str, raw: str, chunks: list[Chunk], system_prompt: str,
                 trace: Trace, user_input: str = "", options: Any = None) -> ValidatedOutput:
        with trace.step("validation") as st:
            out = ValidatedOutput(text=raw.strip())
            checks: dict[str, Any] = {"bos_degil": bool(out.text)}

            if leaks_system_prompt(out.text, system_prompt):
                checks["sizinti_yok"] = False
                out.text, out.blocked = BLOCKED_MESSAGE, True
                out.warnings.append("Model sistem talimatlarını yazmaya çalıştı; çıktı engellendi.")
                st.status = "warning"
                st.detail.update(kontroller=checks)
                return out
            checks["sizinti_yok"] = True

            if mode in SCHEMAS:
                self._structured(mode, out, chunks, checks, options)
            else:
                out.citations = check_evidence(out.text, chunks, ignore=user_input)
                out.answered = not starts_with_refusal(out.text)
                if out.answered and not out.citations:
                    out.warnings.append("Cevapta notlardan alıntı yok; kaynakla doğrulanamadı.")
            g = out.grounding
            if g["desteklenmeyen"]:
                out.warnings.append(f"{g['desteklenmeyen']} alıntı notlarda bulunamadı "
                                    "(olası uydurma) – kırmızıyla işaretlendi.")
            checks["alinti"] = g
            st.detail.update(kontroller=checks, cevap_var=out.answered, uyari_sayisi=len(out.warnings))
            if out.warnings or out.schema_error:
                st.status = "warning"
            return out

    def _structured(self, mode: str, out: ValidatedOutput, chunks: list[Chunk], checks: dict,
                    options: Any = None) -> None:
        try:
            parsed = SCHEMAS[mode].model_validate(json.loads(strip_code_fence(out.text)))
        except json.JSONDecodeError as e:
            out.schema_error = f"geçersiz JSON ({e.msg}, satır {e.lineno})"
        except ValidationError as e:
            first = e.errors()[0]
            out.schema_error = f"şema ihlali: {'.'.join(map(str, first['loc']))} – {first['msg']}"
        checks["sema"] = out.schema_error is None
        if out.schema_error:
            out.warnings.append(f"Çıktı beklenen biçime uymadı: {out.schema_error}")
            return
        out.data = parsed.model_dump()
        # Kullanıcının seçimine uyum: şema doğru olsa da istenen sayı ve soru türü tutmalı
        # (Claude S05'te yalnızca doğru/yanlış + boşluk istenmişken çoktan seçmeli soru da üretti).
        out.constraint_error = check_constraints(mode, out.data, options)
        checks["secimlere_uyum"] = out.constraint_error is None
        if out.constraint_error:
            out.warnings.append(f"Çıktı seçtiğin ayarlara tam uymadı: {out.constraint_error}")
        # Kanıt kilidi yapılandırılmış çıktılarda da çalışır: her alıntı alanı notta aranır
        for list_field, field_name in QUOTE_FIELDS[mode]:
            items = out.data[list_field] if list_field else [out.data]
            for item in items:
                q = item.get(field_name)
                if not q:
                    continue
                c = verify_quote(q, chunks)
                item[f"{field_name}_status"], item[f"{field_name}_chunk"] = c.status, c.chunk_id
                if field_name == "quote":                      # eski arayüz alanı adları
                    item["quote_status"], item["chunk_id"] = c.status, c.chunk_id
                out.citations.append(c)
        out.text = {
            "quiz": lambda d: f"{len(d['questions'])} soru üretildi.",
            "cards": lambda d: f"{len(d['cards'])} kart üretildi.",
            "map": lambda d: f"{d['title']} · {len(d['nodes'])} kavram",
            "tutor": lambda d: d["question"],
        }[mode](out.data)
