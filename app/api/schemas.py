"""API veri sözleşmeleri (istek / yanıt şemaları).

Referans mimari ilkesi: "Arayüz üzerinden iletişim: bileşenler tanımlı API ve
veri sözleşmeleriyle konuşur." Pydantic, gelen isteği modele ulaşmadan önce
tip ve alan düzeyinde doğrular.
"""
from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field

Mode = Literal["ask", "explain", "summary", "map", "quiz", "cards", "tutor"]


class NoteDocument(BaseModel):
    name: str = Field(default="Not", max_length=160)
    text: str


class RunRequest(BaseModel):
    mode: Mode
    note_text: str = Field(default="", description="Tek notun düz metni (documents yoksa)")
    documents: list[NoteDocument] | None = Field(
        default=None, max_length=8, description="Birden fazla not: her biri ayrı parçalanır, alıntıda dosya adı görünür")
    input: str = Field(default="", description="Soru, kavram, odak konu veya öğretmen modunda öğrencinin cevabı")
    options: dict[str, Any] = Field(default_factory=dict, description="Moda özel seçenekler (bkz. app/modes.py)")
    prompt_version: str | None = Field(default=None, pattern=r"^v\d+$")


class Citation(BaseModel):
    quote: str
    status: Literal["dogrulandi", "yakin", "desteklenmeyen"]
    chunk_id: str | None = None
    score: float = 0.0


class Source(BaseModel):
    id: str
    heading: str = ""
    text: str
    cited: bool = False
    doc: str = ""


class RunResponse(BaseModel):
    mode: Mode
    output: str
    data: Any = None
    warnings: list[str] = []
    answered: bool = True
    citations: list[Citation] = []
    sources: list[Source] = []
    meta: dict[str, Any]
    trace: dict[str, Any]


class ErrorResponse(BaseModel):
    error: str
    kind: str
    detail: str | None = None
    trace: dict[str, Any] | None = None
