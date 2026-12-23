"""Sauvegarde et restauration : toute la base dans un texte compact, copiable dans WhatsApp.

Pourquoi un texte : aucune permission de fichier n'est nécessaire et le résultat se garde
dans « Messages enregistrés » ou se colle dans une conversation. Format : « COUTIZA1: » + zlib + base64.
"""
from __future__ import annotations

import base64
import json
import zlib

from ..db import Database
from .tontines import ServiceError

PREFIXE = "COUTIZA1:"
# Ordre d'insertion (les tables liées après celles dont elles dépendent).
TABLES = ("reglages", "tontines", "membres", "seances", "ordre", "paiements", "postes",
          "presences", "creances", "evenements", "mouvements")


def exporter(db: Database) -> str:
    donnees = {"version": db.version(), "tables": {t: db.query(f"SELECT * FROM {t}") for t in TABLES}}
    brut = json.dumps(donnees, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    return PREFIXE + base64.urlsafe_b64encode(zlib.compress(brut, 9)).decode("ascii")


def _lire(texte: str) -> dict:
    texte = "".join((texte or "").split())  # WhatsApp coupe parfois les lignes
    if not texte.startswith(PREFIXE):
        raise ServiceError("sauvegarde_invalide")
    try:
        donnees = json.loads(zlib.decompress(base64.urlsafe_b64decode(texte[len(PREFIXE):])).decode("utf-8"))
    except Exception as exc:  # noqa: BLE001
        raise ServiceError("sauvegarde_invalide") from exc
    if not isinstance(donnees, dict) or not isinstance(donnees.get("tables"), dict) \
            or not isinstance(donnees.get("version"), int):
        raise ServiceError("sauvegarde_invalide")
    return donnees


def importer(db: Database, texte: str) -> None:
    """Remplace TOUTES les données par celles de la sauvegarde. Tout ou rien."""
    donnees = _lire(texte)
    if donnees["version"] > db.version():
        raise ServiceError("sauvegarde_trop_recente")
    colonnes = {t: {r["name"] for r in db.query(f"PRAGMA table_info({t})")} for t in TABLES}
    for table, lignes in donnees["tables"].items():
        if table not in colonnes or not isinstance(lignes, list):
            raise ServiceError("sauvegarde_invalide")
        for ligne in lignes:
            if not isinstance(ligne, dict) or not set(ligne) <= colonnes[table]:
                raise ServiceError("sauvegarde_invalide")

    with db.lock:
        db.conn.commit()
        db.conn.execute("PRAGMA foreign_keys = OFF")  # sans effet dans une transaction : d'où le commit avant
        try:
            with db.tx() as c:
                for table in reversed(TABLES):
                    c.execute(f"DELETE FROM {table}")
                for table in TABLES:
                    for ligne in donnees["tables"].get(table, []):
                        noms = list(ligne)
                        c.execute(
                            f"INSERT INTO {table}({','.join(noms)}) VALUES ({','.join('?' * len(noms))})",
                            [ligne[n] for n in noms],
                        )
                if c.execute("PRAGMA foreign_key_check").fetchall():
                    raise ServiceError("sauvegarde_invalide")
        finally:
            db.conn.execute("PRAGMA foreign_keys = ON")
