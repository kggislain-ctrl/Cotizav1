"""Logique métier de Coutiza : tontines, membres, ordre de passage, réunions, paiements, appel.

Aucune dépendance à l'interface : tout ce fichier est testable seul.

Vocabulaire
-----------
- main         : une part de la tontine. Un membre peut en avoir plusieurs.
- ordre        : une ligne par main, dans l'ordre où elles reçoivent (cycle en cours).
- cycle        : un tour complet, jusqu'à ce que chaque main ait reçu une fois.
- réunion      : une séance de cotisation ; son bénéficiaire est la prochaine main de l'ordre.
- cagnotte     : ce que la réunion collecte pour le bénéficiaire (cotisations des mains).
- solidarité   : petite cotisation par membre (facultative) qui alimente la caisse du groupe.

Un paiement partiel est réparti d'abord sur la cagnotte, puis sur la solidarité.
"""
from __future__ import annotations

import random
from datetime import date
from typing import Any

from ..db import Database
from ..utils import FREQUENCES, date_seance

Row = dict[str, Any]

_CYCLE_PRESENCE = {None: "present", "present": "absent", "absent": "excuse", "excuse": "present"}


class ServiceError(Exception):
    """Erreur métier. `code` correspond à la clé de traduction « err_<code> »."""

    def __init__(self, code: str) -> None:
        super().__init__(code)
        self.code = code


def _positif(valeur: int | None) -> int:
    """Montant facultatif : vide -> 0, négatif -> erreur."""
    if valeur is None:
        return 0
    if valeur < 0:
        raise ServiceError("montant_invalide")
    return int(valeur)


class TontineService:
    def __init__(self, db: Database) -> None:
        self.db = db

    # ------------------------------------------------------------------ réglages de l'application
    def get_setting(self, cle: str, default: str | None = None) -> str | None:
        row = self.db.one("SELECT valeur FROM reglages WHERE cle = ?", (cle,))
        return row["valeur"] if row else default

    def set_setting(self, cle: str, valeur: str) -> None:
        self.db.execute(
            "INSERT INTO reglages(cle, valeur) VALUES (?, ?) "
            "ON CONFLICT(cle) DO UPDATE SET valeur = excluded.valeur",
            (cle, valeur),
        )

    # ------------------------------------------------------------------ tontines
    _SELECT_TONTINE = (
        "SELECT t.*, (SELECT COUNT(*) FROM membres m "
        "WHERE m.tontine_id = t.id AND m.actif = 1) AS nb_membres FROM tontines t"
    )

    @staticmethod
    def _tontine(row: Row | None) -> Row | None:
        if row is not None:
            row["date_debut"] = date.fromisoformat(row["date_debut"])
        return row

    def creer_tontine(self, nom: str, montant_main: int | None, frequence: str, date_debut: date,
                      montant_solidarite: int | None = 0) -> int:
        nom = (nom or "").strip()
        if not nom:
            raise ServiceError("nom_vide")
        if not montant_main or montant_main <= 0:
            raise ServiceError("montant_invalide")
        if frequence not in FREQUENCES:
            raise ServiceError("frequence_invalide")
        cur = self.db.execute(
            "INSERT INTO tontines(nom, montant_main, frequence, date_debut, montant_solidarite) "
            "VALUES (?, ?, ?, ?, ?)",
            (nom, montant_main, frequence, date_debut.isoformat(), _positif(montant_solidarite)),
        )
        return int(cur.lastrowid)

    def modifier_tontine(self, tid: int, nom: str, montant_main: int | None, montant_solidarite: int | None = 0,
                         amende_absence: int | None = 0, amende_retard: int | None = 0) -> None:
        """Les nouveaux montants s'appliquent aux prochaines réunions ; la réunion en cours ne change pas."""
        nom = (nom or "").strip()
        if not nom:
            raise ServiceError("nom_vide")
        if not montant_main or montant_main <= 0:
            raise ServiceError("montant_invalide")
        self.db.execute(
            "UPDATE tontines SET nom = ?, montant_main = ?, montant_solidarite = ?, "
            "amende_absence = ?, amende_retard = ? WHERE id = ?",
            (nom, montant_main, _positif(montant_solidarite), _positif(amende_absence),
             _positif(amende_retard), tid),
        )

    def lister_tontines(self) -> list[Row]:
        rows = self.db.query(self._SELECT_TONTINE + " ORDER BY t.id DESC")
        return [self._tontine(r) for r in rows]

    def get_tontine(self, tid: int) -> Row | None:
        return self._tontine(self.db.one(self._SELECT_TONTINE + " WHERE t.id = ?", (tid,)))

    def supprimer_tontine(self, tid: int) -> None:
        self.db.execute("DELETE FROM tontines WHERE id = ?", (tid,))

    # ------------------------------------------------------------------ membres
    @staticmethod
    def _valider_mains(mains: int | None) -> int:
        if mains is None or not 1 <= int(mains) <= 20:
            raise ServiceError("mains_invalide")
        return int(mains)

    def lister_membres(self, tid: int) -> list[Row]:
        return self.db.query(
            "SELECT * FROM membres WHERE tontine_id = ? AND actif = 1 ORDER BY nom COLLATE NOCASE",
            (tid,),
        )

    def get_membre(self, mid: int) -> Row | None:
        return self.db.one("SELECT * FROM membres WHERE id = ?", (mid,))

    def ajouter_membre(self, tid: int, nom: str, telephone: str = "", mains: int | None = 1) -> int:
        nom = (nom or "").strip()
        if not nom:
            raise ServiceError("nom_vide")
        mains = self._valider_mains(mains)
        if self.get_tontine(tid) is None:
            raise ServiceError("introuvable")
        with self.db.tx() as c:
            cur = c.execute(
                "INSERT INTO membres(tontine_id, nom, telephone, mains) VALUES (?, ?, ?, ?)",
                (tid, nom, (telephone or "").strip(), mains),
            )
            mid = int(cur.lastrowid)
            self._synchroniser_membre(c, tid, mid)
        return mid

    def modifier_membre(self, mid: int, nom: str, telephone: str, mains: int | None) -> None:
        nom = (nom or "").strip()
        if not nom:
            raise ServiceError("nom_vide")
        mains = self._valider_mains(mains)
        membre = self.get_membre(mid)
        if membre is None:
            raise ServiceError("introuvable")
        with self.db.tx() as c:
            c.execute(
                "UPDATE membres SET nom = ?, telephone = ?, mains = ? WHERE id = ?",
                (nom, (telephone or "").strip(), mains, mid),
            )
            self._synchroniser_membre(c, membre["tontine_id"], mid)

    def retirer_membre(self, mid: int) -> None:
        """Retire le membre de la tontine. Son historique (réunions passées, dettes) est conservé."""
        membre = self.get_membre(mid)
        if membre is None:
            return
        with self.db.tx() as c:
            c.execute("UPDATE membres SET actif = 0 WHERE id = ?", (mid,))
            c.execute("DELETE FROM postes WHERE membre_id = ?", (mid,))  # il quitte aussi le bureau
            self._synchroniser_membre(c, membre["tontine_id"], mid)

    # ----- synchronisation interne : garde ordre de passage et réunion ouverte cohérents
    @staticmethod
    def _renumeroter(c, tid: int) -> None:
        ids = c.execute(
            "SELECT id FROM ordre WHERE tontine_id = ? ORDER BY position, id", (tid,)
        ).fetchall()
        for i, r in enumerate(ids, start=1):
            c.execute("UPDATE ordre SET position = ? WHERE id = ?", (i, r["id"]))

    @staticmethod
    def _maj_beneficiaire(c, tid: int) -> None:
        ouverte = c.execute(
            "SELECT id FROM seances WHERE tontine_id = ? AND cloturee = 0", (tid,)
        ).fetchone()
        if ouverte:
            nxt = c.execute(
                "SELECT membre_id FROM ordre WHERE tontine_id = ? AND recu = 0 "
                "ORDER BY position LIMIT 1", (tid,)
            ).fetchone()
            c.execute(
                "UPDATE seances SET beneficiaire_id = ? WHERE id = ?",
                (nxt["membre_id"] if nxt else None, ouverte["id"]),
            )

    def _synchroniser_membre(self, c, tid: int, mid: int) -> None:
        membre = c.execute("SELECT mains, actif FROM membres WHERE id = ?", (mid,)).fetchone()
        tontine = c.execute(
            "SELECT montant_main, montant_solidarite FROM tontines WHERE id = ?", (tid,)
        ).fetchone()
        cible = membre["mains"] if membre["actif"] else 0

        # 1) ordre de passage
        cycle_en_cours = c.execute(
            "SELECT 1 FROM ordre WHERE tontine_id = ? AND recu = 0 LIMIT 1", (tid,)
        ).fetchone()
        slots = c.execute(
            "SELECT id, recu FROM ordre WHERE tontine_id = ? AND membre_id = ? ORDER BY position",
            (tid, mid),
        ).fetchall()
        if len(slots) < cible and cycle_en_cours:
            pos = c.execute(
                "SELECT COALESCE(MAX(position), 0) AS p FROM ordre WHERE tontine_id = ?", (tid,)
            ).fetchone()["p"]
            for _ in range(cible - len(slots)):
                pos += 1
                c.execute(
                    "INSERT INTO ordre(tontine_id, membre_id, position) VALUES (?, ?, ?)",
                    (tid, mid, pos),
                )
        elif len(slots) > cible:
            exces = len(slots) - cible
            for s in reversed(slots):
                if exces == 0:
                    break
                if not s["recu"]:  # une main déjà passée n'est jamais effacée
                    c.execute("DELETE FROM ordre WHERE id = ?", (s["id"],))
                    exces -= 1
        self._renumeroter(c, tid)

        # 2) réunion ouverte : montants dus à jour
        ouverte = c.execute(
            "SELECT id FROM seances WHERE tontine_id = ? AND cloturee = 0", (tid,)
        ).fetchone()
        if ouverte:
            if membre["actif"]:
                c.execute(
                    "INSERT INTO paiements(seance_id, membre_id, montant_du, solidarite_du) VALUES (?, ?, ?, ?) "
                    "ON CONFLICT(seance_id, membre_id) DO UPDATE SET montant_du = excluded.montant_du "
                    "WHERE paiements.montant_paye = 0",
                    (ouverte["id"], mid, membre["mains"] * tontine["montant_main"],
                     tontine["montant_solidarite"]),
                )
            else:
                c.execute(
                    "DELETE FROM paiements WHERE seance_id = ? AND membre_id = ? AND montant_paye = 0",
                    (ouverte["id"], mid),
                )
        self._maj_beneficiaire(c, tid)

    # ------------------------------------------------------------------ ordre de passage
    def _tirer(self, c, tid: int) -> None:
        if c.execute("SELECT 1 FROM ordre WHERE tontine_id = ? AND recu = 1 LIMIT 1", (tid,)).fetchone():
            raise ServiceError("tirage_impossible")
        membres = c.execute(
            "SELECT id, mains FROM membres WHERE tontine_id = ? AND actif = 1 ORDER BY id", (tid,)
        ).fetchall()
        if not membres:
            raise ServiceError("aucun_membre")
        slots = [m["id"] for m in membres for _ in range(m["mains"])]
        random.SystemRandom().shuffle(slots)
        c.execute("DELETE FROM ordre WHERE tontine_id = ?", (tid,))
        for pos, mid in enumerate(slots, start=1):
            c.execute(
                "INSERT INTO ordre(tontine_id, membre_id, position) VALUES (?, ?, ?)", (tid, mid, pos)
            )
        self._maj_beneficiaire(c, tid)

    def tirer_au_sort(self, tid: int) -> None:
        with self.db.tx() as c:
            self._tirer(c, tid)

    def nouveau_cycle(self, tid: int) -> None:
        if not self.cycle_termine(tid):
            raise ServiceError("cycle_en_cours")
        with self.db.tx() as c:
            c.execute("UPDATE tontines SET cycle = cycle + 1 WHERE id = ?", (tid,))
            c.execute("DELETE FROM ordre WHERE tontine_id = ?", (tid,))
            self._tirer(c, tid)

    def ordre(self, tid: int) -> list[Row]:
        return self.db.query(
            "SELECT o.id, o.position, o.membre_id, o.recu, m.nom "
            "FROM ordre o JOIN membres m ON m.id = o.membre_id "
            "WHERE o.tontine_id = ? ORDER BY o.position",
            (tid,),
        )

    def ordre_avec_dates(self, tid: int) -> list[Row]:
        """Ordre de passage + numéro et date prévus pour les mains qui n'ont pas encore reçu."""
        tontine = self.get_tontine(tid)
        rows = self.ordre(tid)
        clotures = self.db.one(
            "SELECT COUNT(*) AS n FROM seances WHERE tontine_id = ? AND cloturee = 1", (tid,)
        )["n"]
        rang = 0
        for r in rows:
            if r["recu"]:
                r["numero_prevu"], r["date_prevue"] = None, None
            else:
                rang += 1
                r["numero_prevu"] = clotures + rang
                r["date_prevue"] = date_seance(
                    tontine["date_debut"], tontine["frequence"], clotures + rang
                )
        return rows

    def deplacer(self, slot_id: int, delta: int) -> None:
        """Monte (delta=-1) ou descend (delta=+1) une main qui n'a pas encore reçu."""
        slot = self.db.one("SELECT * FROM ordre WHERE id = ?", (slot_id,))
        if slot is None:
            raise ServiceError("introuvable")
        if slot["recu"]:
            raise ServiceError("deja_recu")
        op, tri = ("<", "DESC") if delta < 0 else (">", "ASC")
        voisin = self.db.one(
            f"SELECT * FROM ordre WHERE tontine_id = ? AND recu = 0 AND position {op} ? "
            f"ORDER BY position {tri} LIMIT 1",
            (slot["tontine_id"], slot["position"]),
        )
        if voisin is None:
            return
        with self.db.tx() as c:
            c.execute("UPDATE ordre SET position = ? WHERE id = ?", (voisin["position"], slot["id"]))
            c.execute("UPDATE ordre SET position = ? WHERE id = ?", (slot["position"], voisin["id"]))
            self._maj_beneficiaire(c, slot["tontine_id"])

    def cycle_termine(self, tid: int) -> bool:
        r = self.db.one(
            "SELECT COUNT(*) AS n, COALESCE(SUM(recu = 0), 0) AS restants FROM ordre WHERE tontine_id = ?",
            (tid,),
        )
        return r["n"] > 0 and r["restants"] == 0

    def prochaine_action(self, tid: int) -> str:
        """Ce que la trésorière doit faire maintenant : guide l'écran d'accueil de la tontine."""
        tontine = self.get_tontine(tid)
        if tontine["nb_membres"] == 0:
            return "ajouter_membres"
        if not self.ordre(tid):
            return "tirage"
        if self.cycle_termine(tid):
            return "nouveau_cycle"
        return "reunion"

    def apercu_prochaine(self, tid: int) -> Row | None:
        for r in self.ordre_avec_dates(tid):
            if not r["recu"]:
                return {"numero": r["numero_prevu"], "date": r["date_prevue"], "beneficiaire_nom": r["nom"]}
        return None

    # ------------------------------------------------------------------ réunions
    def get_seance(self, sid: int) -> Row | None:
        s = self.db.one(
            "SELECT s.*, m.nom AS beneficiaire_nom FROM seances s "
            "LEFT JOIN membres m ON m.id = s.beneficiaire_id WHERE s.id = ?",
            (sid,),
        )
        if s:
            s["date_seance"] = date.fromisoformat(s["date_seance"])
        return s

    def derniere_seance(self, tid: int) -> Row | None:
        """La réunion la plus récente (en cours ou terminée) : sert au compte rendu."""
        r = self.db.one("SELECT id FROM seances WHERE tontine_id = ? ORDER BY numero DESC LIMIT 1", (tid,))
        return self.get_seance(r["id"]) if r else None

    def ouvrir_seance(self, tid: int) -> Row:
        """Renvoie la réunion en cours ; la crée si besoin (avec une ligne de paiement par membre)."""
        tontine = self.get_tontine(tid)
        if tontine is None:
            raise ServiceError("introuvable")
        with self.db.tx() as c:
            ouverte = c.execute(
                "SELECT id FROM seances WHERE tontine_id = ? AND cloturee = 0", (tid,)
            ).fetchone()
            if ouverte:
                sid = ouverte["id"]
            else:
                stats = c.execute(
                    "SELECT COUNT(*) AS n, COALESCE(SUM(recu = 0), 0) AS restants "
                    "FROM ordre WHERE tontine_id = ?", (tid,)
                ).fetchone()
                if stats["n"] == 0:
                    raise ServiceError("pas_d_ordre")
                if stats["restants"] == 0:
                    raise ServiceError("cycle_termine")
                numero = c.execute(
                    "SELECT COALESCE(MAX(numero), 0) + 1 AS n FROM seances WHERE tontine_id = ?", (tid,)
                ).fetchone()["n"]
                nxt = c.execute(
                    "SELECT membre_id FROM ordre WHERE tontine_id = ? AND recu = 0 "
                    "ORDER BY position LIMIT 1", (tid,)
                ).fetchone()
                jour = date_seance(tontine["date_debut"], tontine["frequence"], numero)
                sid = c.execute(
                    "INSERT INTO seances(tontine_id, numero, date_seance, beneficiaire_id) VALUES (?, ?, ?, ?)",
                    (tid, numero, jour.isoformat(), nxt["membre_id"]),
                ).lastrowid
                for m in c.execute(
                    "SELECT id, mains FROM membres WHERE tontine_id = ? AND actif = 1", (tid,)
                ).fetchall():
                    c.execute(
                        "INSERT INTO paiements(seance_id, membre_id, montant_du, solidarite_du) VALUES (?, ?, ?, ?)",
                        (sid, m["id"], m["mains"] * tontine["montant_main"], tontine["montant_solidarite"]),
                    )
        return self.get_seance(sid)

    def definir_compte_rendu(self, sid: int, texte: str) -> None:
        self.db.execute("UPDATE seances SET compte_rendu = ? WHERE id = ?", ((texte or "").strip(), sid))

    # ------------------------------------------------------------------ paiements
    def paiements(self, sid: int) -> list[Row]:
        rows = self.db.query(
            "SELECT p.membre_id, p.montant_du, p.solidarite_du, p.montant_paye, "
            "(p.montant_du + p.solidarite_du) AS total_du, m.nom, m.telephone, m.mains "
            "FROM paiements p JOIN membres m ON m.id = p.membre_id "
            "WHERE p.seance_id = ? ORDER BY m.nom COLLATE NOCASE",
            (sid,),
        )
        for r in rows:
            r["paye"] = r["montant_paye"] >= r["total_du"]
            r["reste"] = max(r["total_du"] - r["montant_paye"], 0)
        return rows

    def _ligne_paiement(self, sid: int, mid: int) -> Row:
        seance = self.get_seance(sid)
        if seance is None or seance["cloturee"]:
            raise ServiceError("seance_cloturee")
        ligne = self.db.one(
            "SELECT montant_du + solidarite_du AS total_du, montant_paye FROM paiements "
            "WHERE seance_id = ? AND membre_id = ?", (sid, mid),
        )
        if ligne is None:
            raise ServiceError("introuvable")
        return ligne

    def basculer_paiement(self, sid: int, mid: int) -> bool:
        """Tout payé <-> rien payé. Renvoie le nouvel état (True = payé en entier)."""
        ligne = self._ligne_paiement(sid, mid)
        paye_en_entier = ligne["montant_paye"] >= ligne["total_du"]
        nouveau = 0 if paye_en_entier else ligne["total_du"]
        self.db.execute(
            "UPDATE paiements SET montant_paye = ? WHERE seance_id = ? AND membre_id = ?", (nouveau, sid, mid)
        )
        return not paye_en_entier

    def definir_paiement(self, sid: int, mid: int, montant: int | None) -> None:
        """Paiement partiel : fixe le montant déjà versé par ce membre pour cette réunion."""
        ligne = self._ligne_paiement(sid, mid)
        montant = _positif(montant)
        if montant > ligne["total_du"]:
            raise ServiceError("montant_trop_grand")
        self.db.execute(
            "UPDATE paiements SET montant_paye = ? WHERE seance_id = ? AND membre_id = ?", (montant, sid, mid)
        )

    def resume_seance(self, sid: int) -> Row:
        rows = self.paiements(sid)
        part_tontine = [min(r["montant_paye"], r["montant_du"]) for r in rows]
        part_solidarite = [min(max(r["montant_paye"] - r["montant_du"], 0), r["solidarite_du"]) for r in rows]
        return {
            "attendu": sum(r["montant_du"] for r in rows),
            "collecte": sum(part_tontine),
            "solidarite_attendue": sum(r["solidarite_du"] for r in rows),
            "solidarite_collectee": sum(part_solidarite),
            "nb_total": len(rows),
            "nb_payes": sum(1 for r in rows if r["paye"]),
            "payes": [r for r in rows if r["paye"]],
            "impayes": [r for r in rows if not r["paye"]],  # pas payé en entier (partiels inclus)
        }

    def cloturer_seance(self, sid: int) -> None:
        with self.db.tx() as c:
            s = c.execute("SELECT tontine_id, cloturee FROM seances WHERE id = ?", (sid,)).fetchone()
            if s is None or s["cloturee"]:
                raise ServiceError("seance_cloturee")
            slot = c.execute(
                "SELECT id FROM ordre WHERE tontine_id = ? AND recu = 0 ORDER BY position LIMIT 1",
                (s["tontine_id"],),
            ).fetchone()
            if slot:
                c.execute("UPDATE ordre SET recu = 1 WHERE id = ?", (slot["id"],))
            c.execute("UPDATE seances SET cloturee = 1 WHERE id = ?", (sid,))

    def historique(self, tid: int) -> list[Row]:
        rows = self.db.query(
            "SELECT s.id, s.numero, s.date_seance, m.nom AS beneficiaire_nom, "
            "COALESCE((SELECT SUM(MIN(p.montant_paye, p.montant_du)) FROM paiements p "
            "          WHERE p.seance_id = s.id), 0) AS cagnotte "
            "FROM seances s LEFT JOIN membres m ON m.id = s.beneficiaire_id "
            "WHERE s.tontine_id = ? AND s.cloturee = 1 ORDER BY s.numero DESC",
            (tid,),
        )
        for r in rows:
            r["date_seance"] = date.fromisoformat(r["date_seance"])
        return rows

    # ------------------------------------------------------------------ arriérés
    def arrieres(self, tid: int) -> list[Row]:
        """Ce que chacun doit encore pour les réunions terminées, du plus grand au plus petit."""
        return self.db.query(
            "SELECT m.id AS membre_id, m.nom, m.telephone, "
            "SUM(p.montant_du + p.solidarite_du - p.montant_paye) AS du "
            "FROM paiements p JOIN seances s ON s.id = p.seance_id JOIN membres m ON m.id = p.membre_id "
            "WHERE s.tontine_id = ? AND s.cloturee = 1 AND p.montant_paye < p.montant_du + p.solidarite_du "
            "GROUP BY m.id HAVING du > 0 ORDER BY du DESC, m.nom COLLATE NOCASE",
            (tid,),
        )

    def encaisser_arriere(self, tid: int, mid: int, montant: int | None) -> None:
        """Encaisse un règlement, imputé sur les réunions les plus anciennes d'abord."""
        if not montant or montant <= 0:
            raise ServiceError("montant_invalide")
        with self.db.tx() as c:
            lignes = c.execute(
                "SELECT p.id, p.montant_du + p.solidarite_du AS total_du, p.montant_paye "
                "FROM paiements p JOIN seances s ON s.id = p.seance_id "
                "WHERE s.tontine_id = ? AND p.membre_id = ? AND s.cloturee = 1 "
                "AND p.montant_paye < p.montant_du + p.solidarite_du ORDER BY s.numero",
                (tid, mid),
            ).fetchall()
            if montant > sum(l["total_du"] - l["montant_paye"] for l in lignes):
                raise ServiceError("depasse_arriere")
            reste = montant
            for l in lignes:
                if reste == 0:
                    break
                part = min(reste, l["total_du"] - l["montant_paye"])
                c.execute("UPDATE paiements SET montant_paye = montant_paye + ? WHERE id = ?", (part, l["id"]))
                reste -= part

    # ------------------------------------------------------------------ l'appel (présences)
    def presences(self, sid: int) -> list[Row]:
        return self.db.query(
            "SELECT m.id AS membre_id, m.nom, pr.statut FROM seances s "
            "JOIN membres m ON m.tontine_id = s.tontine_id AND m.actif = 1 "
            "LEFT JOIN presences pr ON pr.seance_id = s.id AND pr.membre_id = m.id "
            "WHERE s.id = ? ORDER BY m.nom COLLATE NOCASE",
            (sid,),
        )

    def basculer_presence(self, sid: int, mid: int) -> str:
        """Non noté -> présent -> absent -> excusé -> présent… Renvoie le nouveau statut."""
        if not self.db.one(
            "SELECT 1 AS x FROM seances s JOIN membres m ON m.tontine_id = s.tontine_id "
            "WHERE s.id = ? AND m.id = ?", (sid, mid)
        ):
            raise ServiceError("introuvable")
        actuel = self.db.one("SELECT statut FROM presences WHERE seance_id = ? AND membre_id = ?", (sid, mid))
        nouveau = _CYCLE_PRESENCE[actuel["statut"] if actuel else None]
        self.db.execute(
            "INSERT INTO presences(seance_id, membre_id, statut) VALUES (?, ?, ?) "
            "ON CONFLICT(seance_id, membre_id) DO UPDATE SET statut = excluded.statut",
            (sid, mid, nouveau),
        )
        return nouveau

    def resume_presences(self, sid: int) -> Row:
        rows = self.presences(sid)
        compte = {"present": 0, "absent": 0, "excuse": 0, "non_note": 0}
        for r in rows:
            compte[r["statut"] or "non_note"] += 1
        compte["total"] = len(rows)
        return compte
