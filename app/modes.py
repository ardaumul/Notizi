"""Modlar ve seçenekleri – API, Prompt Orchestrator ve Context Manager'ın ortak sözleşmesi.

Her mod için:
  * kullanıcının seçebileceği seçenekler (Pydantic modeli; bilinmeyen alan reddedilir)
  * modelin çıktısı JSON mu, metin mi
  * bağlam stratejisi (Context Manager hangi parçaları seçer)

Güvenlik notu: Seçeneklerin DEĞERLERİ (ör. style="benzetme") sabit bir listeden
gelir ve sistem talimatına yalnızca prompt dosyasındaki karşılık gelen kural metni
olarak girer. Kullanıcının yazdığı serbest metin (soru, odak konu, öğretmen
modundaki cevaplar) ise yalnızca kullanıcı mesajına konur – sistem talimatına asla.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator


class _Opts(BaseModel):
    model_config = ConfigDict(extra="forbid")


class NoOptions(_Opts):
    pass


class ExplainOptions(_Opts):
    style: Literal["sade", "ornek", "benzetme"] = "sade"


class QuizOptions(_Opts):
    count: int = Field(5, ge=1, le=10)
    difficulty: Literal["karisik", "kolay", "orta", "zor"] = "karisik"
    types: list[Literal["coktan", "dogru_yanlis", "bosluk"]] = Field(default_factory=lambda: ["coktan"])

    @field_validator("types")
    @classmethod
    def _types(cls, v: list[str]) -> list[str]:
        v = list(dict.fromkeys(v))
        if not v:
            raise ValueError("en az bir soru türü seçilmeli")
        return v


class CardsOptions(_Opts):
    count: int = Field(10, ge=4, le=20)


class Turn(_Opts):
    role: Literal["tutor", "student"]
    text: str = Field(max_length=2000)


class TutorOptions(_Opts):
    topic: str = Field(default="", max_length=200)     # odak konu; kullanıcı mesajına girer
    history: list[Turn] = Field(default_factory=list, max_length=24)


@dataclass(frozen=True)
class ModeSpec:
    name: str
    options: type[_Opts]
    json: bool                 # çıktı JSON şeması mı?
    context: str               # "query" | "whole" | "generate" | "outline" | "dialog"
    input_required: bool       # soru/kavram zorunlu mu?
    input_role: str            # arayüz ve iz kaydı için: girdi neyi temsil eder


MODES: dict[str, ModeSpec] = {
    # Öğren
    "ask":     ModeSpec("ask", NoOptions, False, "query", True, "soru"),
    "explain": ModeSpec("explain", ExplainOptions, False, "query", True, "kavram"),
    "summary": ModeSpec("summary", NoOptions, False, "whole", False, "-"),
    "map":     ModeSpec("map", NoOptions, True, "outline", False, "odak konu (isteğe bağlı)"),
    # Kendini sına
    "quiz":    ModeSpec("quiz", QuizOptions, True, "generate", False, "odak konu (isteğe bağlı)"),
    "cards":   ModeSpec("cards", CardsOptions, True, "generate", False, "odak konu (isteğe bağlı)"),
    "tutor":   ModeSpec("tutor", TutorOptions, True, "dialog", False, "öğrencinin cevabı / konu"),
}

QUIZ_TYPE_LABELS = {"coktan": "çoktan seçmeli (4 şık)", "dogru_yanlis": "doğru/yanlış (2 şık: Doğru, Yanlış)",
                    "bosluk": "boşluk doldurma (soruda ____ olan cümle, 4 şık)"}


def parse_options(mode: str, raw: dict | None) -> _Opts:
    """Seçenekleri doğrular; geçersizse pydantic.ValidationError fırlatır."""
    return MODES[mode].options.model_validate(raw or {})


def history_text(opts: _Opts) -> str:
    """Öğretmen modundaki konuşma geçmişi (kullanıcı mesajına girer, sistem talimatına değil)."""
    turns = getattr(opts, "history", [])
    if not turns:
        return "(henüz soru sorulmadı – ilk soruyu sor)"
    names = {"tutor": "Öğretmen", "student": "Öğrenci"}
    return "\n".join(f"{names[t.role]}: {t.text.strip()}" for t in turns)
