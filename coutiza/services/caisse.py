"""Le livre de caisse : entrées, sorties, amendes, prêts, aides et événements.

Ce que remplace ce fichier : le registre de caisse, le registre des amendes, le cahier des prêts
et le cahier des événements (décès, mariage, naissance…) d'une tontine.

Principes
---------
- Le solde de la caisse = solidarité collectée + entrées enregistrées - sorties enregistrées.
- La cagnotte de la tontine (ce que reçoit le bénéficiaire) ne passe PAS par la caisse.
- Amende et prêt sont des « créances » : un membre doit de l'argent à la caisse. Chaque règlement
  crée automatiquement une entrée de caisse ; accorder un prêt crée une sortie.
"""
from __future__ import annotations

from datetime import date
from typing import Any

from ..db import Database
from .tontines import ServiceError, _positif

Row = dict[str, Any]

CATEGORIES_MANUELLES = {"entree": ("don", "autre_entree"), "sortie": ("depense", "autre_sortie")}
CATEGORIES = ("solidarite", "don", "autre_entree", "amende", "remboursement",
              "aide", "pret", "depense", "autre_sortie")
TYPES_EVENEMENT = ("deces", "mariage", "naissance", "maladie", "fete", "autre")
MOTIFS_AMENDE = ("absence", "retard", "autre")

_SOLIDARITE_PAYEE = "MIN(MAX(p.montant_paye - p.montant_du, 0), p.solidarite_du)"


def _jour(valeur: str | None) -> date | None:
    return date.fromisoformat(valeur) if valeur else None


class CaisseService:
    def __init__(self, db: Database) -> None:
        self.db = db

    # ------------------------------------------------------------------ contrôles
    def _tontine_ok(self, tid: int) -> None:
        if not self.db.one("SELECT 1 AS x FROM tontines WHERE id = ?", (tid,)):
            raise ServiceError("introuvable")

    def _membre_ok(self, tid: int, mid: int | None, obligatoire: bool = False) -> None:
        if mid is None:
            if obligatoire:
                raise ServiceError("membre_requis")
            return
        if not self.db.one("SELECT 1 AS x FROM membres WHERE id = ? AND tontine_id = ?", (mid, tid)):
            raise ServiceError("introuvable")

    @staticmethod
    def _montant(valeur: int | None) -> int:
        if not valeur or valeur <= 0:
            raise ServiceError("montant_invalide")
        return int(valeur)

    @staticmethod
    def _ajouter(c, tid: int, sens: str, categorie: str, montant: int, libelle: str = "",
                 membre_id: int | None = None, jour: date | None = None,
                 evenement_id: int | None = None, creance_id: int | None = None) -> int:
        return c.execute(
            "INSERT INTO mouvements(tontine_id, date_mvt, sens, categorie, montant, membre_id, libelle, "
            "evenement_id, creance_id) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (tid, (jour or date.today()).isoformat(), sens, categorie, montant, membre_id,
             (libelle or "").strip(), evenement_id, creance_id),
        ).lastrowid

    # ------------------------------------------------------------------ livre de caisse
    def enregistrer_mouvement(self, tid: int, sens: str, categorie: str, montant: int | None,
                              libelle: str = "", membre_id: int | None = None, jour: date | None = None) -> int:
        """Entrée ou sortie saisie à la main (don, dépense…). Les autres sont créées automatiquement."""
        self._tontine_ok(tid)
        if categorie not in CATEGORIES_MANUELLES.get(sens, ()):
            raise ServiceError("categorie_invalide")
        self._membre_ok(tid, membre_id)
        with self.db.tx() as c:
            return self._ajouter(c, tid, sens, categorie, self._montant(montant), libelle, membre_id, jour)

    def lister_mouvements(self, tid: int, limite: int | None = None) -> list[Row]:
        sql = ("SELECT mv.*, m.nom AS membre_nom FROM mouvements mv LEFT JOIN membres m ON m.id = mv.membre_id "
               "WHERE mv.tontine_id = ? ORDER BY mv.date_mvt DESC, mv.id DESC")
        params: tuple = (tid,)
        if limite:
            sql += " LIMIT ?"
            params = (tid, limite)
        rows = self.db.query(sql, params)
        for r in rows:
            r["date_mvt"] = date.fromisoformat(r["date_mvt"])
            r["modifiable"] = r["creance_id"] is None and r["evenement_id"] is None
        return rows

    def supprimer_mouvement(self, mvid: int) -> None:
        """Seules les écritures saisies à la main peuvent être supprimées."""
        mv = self.db.one("SELECT creance_id, evenement_id FROM mouvements WHERE id = ?", (mvid,))
        if mv is None:
            return
        if mv["creance_id"] is not None or mv["evenement_id"] is not None:
            raise ServiceError("mouvement_lie")
        self.db.execute("DELETE FROM mouvements WHERE id = ?", (mvid,))

    def solidarite_collectee(self, tid: int) -> int:
        return self.db.one(
            f"SELECT COALESCE(SUM({_SOLIDARITE_PAYEE}), 0) AS n FROM paiements p "
            "JOIN seances s ON s.id = p.seance_id WHERE s.tontine_id = ?", (tid,),
        )["n"]

    def solde(self, tid: int) -> Row:
        """Entrées et sorties par catégorie + solde actuel de la caisse."""
        entrees: dict[str, int] = {}
        sorties: dict[str, int] = {}
        for r in self.db.query(
            "SELECT sens, categorie, SUM(montant) AS total FROM mouvements WHERE tontine_id = ? "
            "GROUP BY sens, categorie", (tid,)
        ):
            (entrees if r["sens"] == "entree" else sorties)[r["categorie"]] = r["total"]
        solidarite = self.solidarite_collectee(tid)
        if solidarite:
            entrees["solidarite"] = solidarite
        total_e, total_s = sum(entrees.values()), sum(sorties.values())
        return {"entrees": entrees, "sorties": sorties, "total_entrees": total_e,
                "total_sorties": total_s, "solde": total_e - total_s}

    # ------------------------------------------------------------------ amendes et prêts (créances)
    def creer_amende(self, tid: int, mid: int | None, montant: int | None, motif: str = "autre",
                     libelle: str = "", seance_id: int | None = None) -> int:
        self._tontine_ok(tid)
        self._membre_ok(tid, mid, obligatoire=True)
        if motif not in MOTIFS_AMENDE:
            raise ServiceError("categorie_invalide")
        return self.db.execute(
            "INSERT INTO creances(tontine_id, membre_id, type, motif, libelle, montant, seance_id) "
            "VALUES (?, ?, 'amende', ?, ?, ?, ?)",
            (tid, mid, motif, (libelle or "").strip(), self._montant(montant), seance_id),
        ).lastrowid

    def accorder_pret(self, tid: int, mid: int | None, capital: int | None, taux_pct: int | None = 0,
                      echeance: date | None = None, libelle: str = "") -> int:
        """Prête `capital` au membre. À rembourser : capital + intérêts (taux simple en % du capital)."""
        self._tontine_ok(tid)
        self._membre_ok(tid, mid, obligatoire=True)
        capital = self._montant(capital)
        taux = _positif(taux_pct)
        if taux > 100:
            raise ServiceError("taux_invalide")
        total = capital + round(capital * taux / 100)
        with self.db.tx() as c:
            cid = c.execute(
                "INSERT INTO creances(tontine_id, membre_id, type, motif, libelle, montant, capital, echeance) "
                "VALUES (?, ?, 'pret', 'pret', ?, ?, ?, ?)",
                (tid, mid, (libelle or "").strip(), total, capital, echeance.isoformat() if echeance else None),
            ).lastrowid
            self._ajouter(c, tid, "sortie", "pret", capital, libelle, mid, creance_id=cid)
        return cid

    def lister_creances(self, tid: int, type_: str | None = None, ouvertes: bool = False,
                        membre_id: int | None = None) -> list[Row]:
        sql = ("SELECT c.*, m.nom AS membre_nom, m.telephone FROM creances c "
               "JOIN membres m ON m.id = c.membre_id WHERE c.tontine_id = ?")
        params: list = [tid]
        if type_:
            sql += " AND c.type = ?"
            params.append(type_)
        if membre_id:
            sql += " AND c.membre_id = ?"
            params.append(membre_id)
        if ouvertes:
            sql += " AND c.paye < c.montant"
        rows = self.db.query(sql + " ORDER BY c.id DESC", tuple(params))
        for r in rows:
            r["reste"] = r["montant"] - r["paye"]
            r["interets"] = r["montant"] - r["capital"] if r["type"] == "pret" else 0
            r["echeance"] = _jour(r["echeance"])
        return rows

    def encaisser_creance(self, cid: int, montant: int | None, jour: date | None = None) -> None:
        """Règlement (total ou partiel) d'une amende ou d'un prêt : crée l'entrée de caisse."""
        cr = self.db.one("SELECT * FROM creances WHERE id = ?", (cid,))
        if cr is None:
            raise ServiceError("introuvable")
        montant = self._montant(montant)
        if montant > cr["montant"] - cr["paye"]:
            raise ServiceError("depasse_reste")
        categorie = "amende" if cr["type"] == "amende" else "remboursement"
        with self.db.tx() as c:
            c.execute("UPDATE creances SET paye = paye + ? WHERE id = ?", (montant, cid))
            self._ajouter(c, cr["tontine_id"], "entree", categorie, montant, cr["libelle"],
                          cr["membre_id"], jour, creance_id=cid)

    def supprimer_amende(self, cid: int) -> None:
        cr = self.db.one("SELECT type, paye FROM creances WHERE id = ?", (cid,))
        if cr is None:
            return
        if cr["type"] != "amende" or cr["paye"] > 0:
            raise ServiceError("deja_encaissee")
        self.db.execute("DELETE FROM creances WHERE id = ?", (cid,))

    def amender_absents(self, sid: int) -> int:
        """Crée l'amende d'absence pour chaque absent de la réunion (une seule fois par personne)."""
        s = self.db.one(
            "SELECT s.id, s.tontine_id, s.numero, t.amende_absence FROM seances s "
            "JOIN tontines t ON t.id = s.tontine_id WHERE s.id = ?", (sid,))
        if s is None:
            raise ServiceError("introuvable")
        if s["amende_absence"] <= 0:
            raise ServiceError("regle_absente")
        crees = 0
        with self.db.tx() as c:
            for r in c.execute("SELECT membre_id FROM presences WHERE seance_id = ? AND statut = 'absent'",
                               (sid,)).fetchall():
                deja = c.execute(
                    "SELECT 1 FROM creances WHERE seance_id = ? AND membre_id = ? AND type = 'amende' "
                    "AND motif = 'absence'", (sid, r["membre_id"])).fetchone()
                if not deja:
                    c.execute(
                        "INSERT INTO creances(tontine_id, membre_id, type, motif, libelle, montant, seance_id) "
                        "VALUES (?, ?, 'amende', 'absence', ?, ?, ?)",
                        (s["tontine_id"], r["membre_id"], f"n°{s['numero']}", s["amende_absence"], sid),
                    )
                    crees += 1
        return crees

    # ------------------------------------------------------------------ aides et événements
    def creer_evenement(self, tid: int, type_: str, titre: str, jour: date, membre_id: int | None = None,
                        montant_aide: int | None = 0, notes: str = "") -> int:
        """Événement du groupe. Si une aide est versée, elle sort de la caisse automatiquement."""
        self._tontine_ok(tid)
        if type_ not in TYPES_EVENEMENT:
            raise ServiceError("categorie_invalide")
        self._membre_ok(tid, membre_id)
        titre = (titre or "").strip()
        aide = _positif(montant_aide)
        with self.db.tx() as c:
            eid = c.execute(
                "INSERT INTO evenements(tontine_id, type, titre, date_evt, membre_id, montant_aide, notes) "
                "VALUES (?, ?, ?, ?, ?, ?, ?)",
                (tid, type_, titre, jour.isoformat(), membre_id, aide, (notes or "").strip()),
            ).lastrowid
            if aide:
                self._ajouter(c, tid, "sortie", "aide", aide, titre, membre_id, jour, evenement_id=eid)
        return eid

    def lister_evenements(self, tid: int) -> list[Row]:
        rows = self.db.query(
            "SELECT e.*, m.nom AS membre_nom FROM evenements e LEFT JOIN membres m ON m.id = e.membre_id "
            "WHERE e.tontine_id = ? ORDER BY e.date_evt DESC, e.id DESC", (tid,))
        for r in rows:
            r["date_evt"] = date.fromisoformat(r["date_evt"])
        return rows

    def supprimer_evenement(self, eid: int) -> None:
        with self.db.tx() as c:
            c.execute("DELETE FROM mouvements WHERE evenement_id = ?", (eid,))
            c.execute("DELETE FROM evenements WHERE id = ?", (eid,))

    # ------------------------------------------------------------------ relevé d'un membre
    def releve_membre(self, tid: int, mid: int) -> Row:
        membre = self.db.one("SELECT * FROM membres WHERE id = ? AND tontine_id = ?", (mid, tid))
        if membre is None:
            raise ServiceError("introuvable")
        reunions = self.db.query(
            "SELECT s.numero, s.date_seance, (p.montant_du + p.solidarite_du) AS du, p.montant_paye AS paye "
            "FROM paiements p JOIN seances s ON s.id = p.seance_id "
            "WHERE s.tontine_id = ? AND p.membre_id = ? AND s.cloturee = 1 ORDER BY s.numero", (tid, mid))
        recus = self.db.query(
            "SELECT s.numero, s.date_seance, COALESCE((SELECT SUM(MIN(p.montant_paye, p.montant_du)) "
            "FROM paiements p WHERE p.seance_id = s.id), 0) AS cagnotte FROM seances s "
            "WHERE s.tontine_id = ? AND s.beneficiaire_id = ? AND s.cloturee = 1 ORDER BY s.numero", (tid, mid))
        for r in reunions + recus:
            r["date_seance"] = date.fromisoformat(r["date_seance"])
        return {
            "membre": membre,
            "reunions": reunions,
            "recus": recus,
            "arriere": sum(max(r["du"] - r["paye"], 0) for r in reunions),
            "amendes": self.lister_creances(tid, "amende", ouvertes=True, membre_id=mid),
            "prets": self.lister_creances(tid, "pret", ouvertes=True, membre_id=mid),
        }
