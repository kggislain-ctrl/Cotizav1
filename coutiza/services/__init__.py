"""Services métier de Coutiza."""
from __future__ import annotations

from dataclasses import dataclass

from ..db import Database
from .bureau import BureauService
from .caisse import CaisseService
from .tontines import ServiceError, TontineService


@dataclass
class Services:
    """Tous les services, construits sur une même base. L'interface ne parle qu'à cet objet."""

    db: Database
    tontines: TontineService
    caisse: CaisseService
    bureau: BureauService

    @classmethod
    def creer(cls, db: Database) -> "Services":
        return cls(db, TontineService(db), CaisseService(db), BureauService(db))


__all__ = ["Services", "ServiceError", "TontineService", "CaisseService", "BureauService"]
