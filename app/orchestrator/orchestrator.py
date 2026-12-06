"""Prompt Orchestrator.

Referans mimari: Bölüm 5.3 – Prompt Orchestrator
  "Sistem talimatlarını, görev şablonunu, kullanıcı girdisini ve çıktı biçimi
   kurallarını birleştirir. İstem sürümleri izlenebilir olmalıdır."

Promptlar kodun içinde değil, app/prompts/<mod>/<sürüm>.yaml dosyalarında
durur. Böylece:
  - v1 → v2 → v3 değişiklikleri dosya geçmişinde görünür (kriter 9)
  - Her yanıtta hangi prompt sürümünün kullanıldığı trace'e yazılır
  - Değerlendirme betiği aynı test setini farklı sürümlerle çalıştırabilir
"""
from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

import re
from typing import Any

import yaml

from ..config import settings
from ..gateway.base import LLMRequest
from ..tracing import Trace

from ..modes import MODES, history_text


@dataclass(frozen=True)
class PromptTemplate:
    id: str
    version: str
    description: str
    system: str
    user_template: str
    temperature: float
    max_tokens: int
    json_mode: bool
    option_rules: dict = None   # seçenek → değer → {rule, temperature}; sistem talimatındaki <<seçenek>> yerine

    @property
    def ref(self) -> str:
        return f"{self.id}/{self.version}"


@lru_cache(maxsize=64)
def load_template(mode: str, version: str, prompts_dir: Path = settings.prompts_dir) -> PromptTemplate:
    if mode not in MODES:
        raise ValueError(f"Bilinmeyen mod: {mode}")
    if version == "latest":                     # her mod için en yeni sürüm
        versions = available_versions(mode, prompts_dir)
        if not versions:
            raise FileNotFoundError(f"Prompt bulunamadı: {mode}")
        version = versions[-1]
    path = prompts_dir / mode / f"{version}.yaml"
    if not path.exists():
        # Bir sürüm her modu değiştirmek zorunda değil (ör. v3 yalnızca ask/explain'i düzeltir).
        # İstenen sürüm bu modda yoksa, ondan küçük en yeni sürüm kullanılır; iz kaydında
        # gerçekten kullanılan sürüm (ör. "quiz/v2") görünür.
        older = [v for v in available_versions(mode, prompts_dir) if _vnum(v) <= _vnum(version)]
        if not older:
            raise FileNotFoundError(f"Prompt bulunamadı: {mode}/{version}")
        path = prompts_dir / mode / f"{older[-1]}.yaml"
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    return PromptTemplate(
        id=data["id"], version=data["version"], description=data.get("description", ""),
        system=data["system"].strip(), user_template=data["user_template"],
        temperature=float(data.get("temperature", 0.2)),
        max_tokens=int(data.get("max_tokens", 1024)),
        json_mode=bool(data.get("json_mode", False)),
        option_rules=data.get("option_rules") or {},
    )


def _vnum(v: str) -> int:
    return int(v.lstrip("v")) if v.lstrip("v").isdigit() else -1


def available_versions(mode: str, prompts_dir: Path = settings.prompts_dir) -> list[str]:
    return sorted((p.stem for p in (prompts_dir / mode).glob("v*.yaml")), key=_vnum)


class PromptOrchestrator:
    def __init__(self, version: str = settings.prompt_version):
        self.version = version
        self.temperature_override: float | None = None   # değerlendirme deneyleri için

    def build(self, mode: str, context: str, user_input: str, trace: Trace,
              version: str | None = None, options: Any = None) -> tuple[LLMRequest, PromptTemplate]:
        with trace.step("orchestrator") as st:
            tpl = load_template(mode, version or self.version)
            opts = options if options is not None else MODES[mode].options()
            system, temperature, chosen = apply_option_rules(tpl, opts)
            # Kullanıcı girdisi ve not metni yalnızca kullanıcı mesajındaki yer tutuculara
            # konur; sistem promptuna asla eklenmez (güvenilir / güvenilmez ayrımı).
            values = _SafeDict(notes=context, input=user_input.strip(), history=history_text(opts),
                               focus=(getattr(opts, "topic", "") or (user_input if mode != "tutor" else "")).strip()
                               or "(belirtilmedi – notun geneli)",
                               **{k: v for k, v in opts.model_dump().items() if isinstance(v, (int, str))})
            user = tpl.user_template.format_map(values)
            if self.temperature_override is not None:
                temperature = self.temperature_override
            # Önbellek sınırı: notlar bloğunun sonu. Notlar aynı kaldıkça bu kısım istekten isteğe
            # birebir aynıdır (soru, odak konu, öğretmen geçmişi ondan SONRA gelir).
            end = user.find("</notlar>")
            prefix = user[: end + len("</notlar>")] if end >= 0 else ""
            req = LLMRequest(system=system, user=user, temperature=temperature,
                             max_tokens=tpl.max_tokens, json_mode=tpl.json_mode, task=mode,
                             cache_prefix=prefix)
            st.detail.update(prompt=tpl.ref, temperature=temperature, json_mode=tpl.json_mode,
                             istem_karakter=len(user), **({"secenekler": chosen} if chosen else {}))
            return req, tpl


class _SafeDict(dict):
    def __missing__(self, key: str) -> str:
        return "{" + key + "}"


_SLOT = re.compile(r"<<(\w+)>>")


def apply_option_rules(tpl: PromptTemplate, opts: Any) -> tuple[str, float, dict]:
    """Sistem talimatındaki <<seçenek>> yerlerine, seçilen değerin prompt dosyasındaki
    kural metnini koyar. Değerler sabit listeden geldiği için (bkz. modes.py) kullanıcı
    sistem talimatına serbest metin sokamaz. Bir değer kendi sıcaklığını da taşıyabilir
    (ör. "benzetme" daha yaratıcı bir açıklama için daha yüksek sıcaklık ister)."""
    temperature, chosen = tpl.temperature, {}

    def fill(m: re.Match) -> str:
        nonlocal temperature
        name = m.group(1)
        rules = tpl.option_rules.get(name, {})
        value = getattr(opts, name, None)
        values = value if isinstance(value, list) else [value]
        texts = []
        for v in values:
            rule = rules.get(v) or {}
            texts.append(str(rule.get("rule", "")).strip())
            if "temperature" in rule:
                temperature = float(rule["temperature"])
        chosen[name] = value
        return "\n".join(t for t in texts if t)

    return _SLOT.sub(fill, tpl.system), temperature, chosen
