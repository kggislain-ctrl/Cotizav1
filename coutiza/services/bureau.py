"""Le bureau de la tontine : qui est président(e), trésorier(ère), secrétaire…"""
from __future__ import annotations

from typing import Any

from ..db import Database
from .tontines import ServiceError

Row = dict[str, Any]

# Dans l'ordre d'affichage.
POSTES = ("president", "vice_president", "secretaire", "tresoriere", "commissaire",
          "censeur", "conseiller", "sociale")


class BureauService:
    def __init__(self, db: Database) -> None:
        self.db = db

    def lister(self, tid: int) -> list[Row]:
        """Tous les postes, dans l'ordre, avec leur titulaire (ou None si le poste est vacant)."""
        pris = {r["code"]: r for r in self.db.query(
            "SELECT p.code, p.membre_id, m.nom FROM postes p JOIN membres m ON m.id = p.membre_id "
            "WHERE p.tontine_id = ?", (tid,))}
        return [{"code": code, "membre_id": pris[code]["membre_id"] if code in pris else None,
                 "nom": pris[code]["nom"] if code in pris else None} for code in POSTES]

    def attribuer(self, tid: int, code: str, mid: int | None) -> None:
        """Confie le poste à un membre ; `mid=None` libère le poste."""
        if code not in POSTES:
            raise ServiceError("categorie_invalide")
        if mid is None:
            self.db.execute("DELETE FROM postes WHERE tontine_id = ? AND code = ?", (tid, code))
            return
        if not self.db.one("SELECT 1 AS x FROM membres WHERE id = ? AND tontine_id = ? AND actif = 1", (mid, tid)):
            raise ServiceError("introuvable")
        self.db.execute(
            "INSERT INTO postes(tontine_id, code, membre_id) VALUES (?, ?, ?) "
            "ON CONFLICT(tontine_id, code) DO UPDATE SET membre_id = excluded.membre_id",
            (tid, code, mid),
        )

    def signataire(self, tid: int, *codes: str) -> Row | None:
        """Premier titulaire trouvé parmi `codes` : sert à signer les messages (« — Marie, Trésorière »)."""
        occupes = {p["code"]: p for p in self.lister(tid) if p["membre_id"]}
        for code in codes:
            if code in occupes:
                return occupes[code]
        return None
