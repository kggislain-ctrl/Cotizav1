"""Journal des problèmes : un petit fichier texte sur le téléphone, lisible depuis Réglages."""
from __future__ import annotations

import traceback
from datetime import datetime

from .config import data_dir

_MAX_OCTETS = 100_000
_GARDER = 20_000


def _chemin():
    return data_dir() / "journal.log"


def log_text(message: str) -> None:
    try:
        chemin = _chemin()
        if chemin.exists() and chemin.stat().st_size > _MAX_OCTETS:
            chemin.write_text(chemin.read_text(encoding="utf-8")[-_GARDER:], encoding="utf-8")
        with chemin.open("a", encoding="utf-8") as f:
            f.write(f"[{datetime.now():%Y-%m-%d %H:%M:%S}] {message}\n")
    except Exception:  # noqa: BLE001 : le journal ne doit jamais provoquer d'erreur
        pass


def log_exception(exc: BaseException) -> None:
    log_text("".join(traceback.format_exception(type(exc), exc, exc.__traceback__)).strip())


def read_log(max_caracteres: int = 1500) -> str:
    try:
        return _chemin().read_text(encoding="utf-8")[-max_caracteres:]
    except Exception:  # noqa: BLE001
        return ""


def clear_log() -> None:
    try:
        _chemin().unlink()
    except Exception:  # noqa: BLE001
        pass
