"""Réglages globaux de Coutiza."""
from __future__ import annotations

import os
import tempfile
from pathlib import Path

APP_NAME = "Coutiza"
VERSION = "1.0.0"
CURRENCY = "FCFA"
DEFAULT_LANG = "fr"
SUPPORTED_LANGS = ("fr", "en")
DEFAULT_COUNTRY_CODE = "237"  # Cameroun


def data_dir() -> Path:
    """Dossier d'écriture : celui fourni par Flet sur mobile, sinon ~/.coutiza, sinon le dossier temporaire."""
    candidats = [
        os.getenv("FLET_APP_STORAGE_DATA"),
        str(Path.home() / ".coutiza"),
        str(Path(tempfile.gettempdir()) / "coutiza"),
    ]
    for base in candidats:
        if not base:
            continue
        try:
            path = Path(base)
            path.mkdir(parents=True, exist_ok=True)
            if os.access(path, os.W_OK):
                return path
        except OSError:
            continue
    raise RuntimeError("Aucun dossier d'écriture disponible")


def db_path() -> Path:
    return data_dir() / "coutiza.db"
