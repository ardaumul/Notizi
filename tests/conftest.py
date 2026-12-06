"""Ortak test ayarları: testler projedeki data/cache klasörüne yazmasın."""
import dataclasses
from pathlib import Path

import pytest

# Testler BM 445 ders notlarını (data/notes/bm445_hafta4_*.md) kullanır. Bu notlar dersin
# sahibine ait olduğu için depoda yer almaz; yoksa testler atlanır.
_NOTES = Path(__file__).resolve().parents[1] / "data" / "notes"
_REQUIRED = ("bm445_hafta4_rehber.md", "bm445_hafta4_slaytlar.md")
NOTES_MISSING = not all((_NOTES / f).exists() for f in _REQUIRED)
if NOTES_MISSING:
    collect_ignore = ["test_api.py", "test_components.py", "test_features.py"]


def pytest_report_header(config):
    if NOTES_MISSING:
        return ("Notizi: course notes not found in data/notes/ (bm445_hafta4_*.md) - "
                "tests skipped. See README > Tests.")


@pytest.fixture(autouse=True)
def _isolated_cache(tmp_path, monkeypatch):
    from app import config
    from app.api import routes
    from app.context import loaders
    monkeypatch.setattr(loaders, "settings", dataclasses.replace(config.settings, cache_dir=tmp_path / "cache"))
    monkeypatch.setattr(routes, "_extracted", {})


@pytest.fixture(autouse=True)
def _fresh_rate_limit():
    """Her test kendi hız sınırı penceresiyle başlar (testler toplu çalışınca 20/dk sınırına takılmasın)."""
    from app.api import routes
    routes.limiter._hits.clear()
