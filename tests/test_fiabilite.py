"""Tests de fiabilité : anti double-envoi, journal, sauvegarde, mise à niveau de la base, textes."""
import os
import re
import tempfile
import unittest
from datetime import date, datetime, timezone
from pathlib import Path

from coutiza import guard
from coutiza.db import MIGRATIONS, Database
from coutiza.i18n import STRINGS
from coutiza.services import ServiceError, Services, sauvegarde
from coutiza.utils import picked_date

RACINE = Path(__file__).resolve().parents[1]


class TestGuard(unittest.TestCase):
    def tearDown(self):
        guard.set_error_hook(None)

    def test_double_envoi_ignore(self):
        appels = []
        action = guard.safe(appels.append, debounce=10)
        action("a")
        action("a")
        self.assertEqual(appels, ["a"])

    def test_erreur_signalee_sans_planter(self):
        vues = []
        guard.set_error_hook(vues.append)
        guard.safe(lambda e: 1 / 0)(None)
        self.assertIsInstance(vues[0], ZeroDivisionError)


class TestJournal(unittest.TestCase):
    def test_ecrire_lire_vider(self):
        with tempfile.TemporaryDirectory() as d:
            ancien = os.environ.get("FLET_APP_STORAGE_DATA")
            os.environ["FLET_APP_STORAGE_DATA"] = d
            try:
                from coutiza import errors
                errors.log_exception(ValueError("boum"))
                self.assertIn("boum", errors.read_log())
                errors.clear_log()
                self.assertEqual(errors.read_log(), "")
            finally:
                if ancien is None:
                    del os.environ["FLET_APP_STORAGE_DATA"]
                else:
                    os.environ["FLET_APP_STORAGE_DATA"] = ancien


def _donnees(services):
    tid = services.tontines.creer_tontine("T", 5000, "weekly", date(2026, 1, 1), 500)
    a = services.tontines.ajouter_membre(tid, "Anne")
    services.tontines.tirer_au_sort(tid)
    sid = services.tontines.ouvrir_seance(tid)["id"]
    services.tontines.basculer_paiement(sid, a)
    services.bureau.attribuer(tid, "president", a)
    services.caisse.accorder_pret(tid, a, 1000)
    return tid


class TestSauvegarde(unittest.TestCase):
    def test_aller_retour(self):
        source = Services.creer(Database(":memory:"))
        tid = _donnees(source)
        texte = sauvegarde.exporter(source.db)
        cible = Services.creer(Database(":memory:"))
        cible.tontines.creer_tontine("Ancienne", 1, "weekly", date(2026, 1, 1))
        coupe = "\n".join(texte[i:i + 70] for i in range(0, len(texte), 70))  # lignes coupées par WhatsApp
        sauvegarde.importer(cible.db, coupe)
        self.assertEqual([t["nom"] for t in cible.tontines.lister_tontines()], ["T"])
        self.assertEqual(cible.caisse.solde(tid)["solde"], source.caisse.solde(tid)["solde"])
        self.assertEqual(cible.bureau.signataire(tid, "president")["nom"], "Anne")

    def test_texte_invalide_ne_touche_a_rien(self):
        s = Services.creer(Database(":memory:"))
        _donnees(s)
        for mauvais in ("", "bonjour", "COUTIZA1:abcd"):
            with self.assertRaises(ServiceError):
                sauvegarde.importer(s.db, mauvais)
        self.assertEqual(len(s.tontines.lister_tontines()), 1)


class TestMigration(unittest.TestCase):
    def test_une_base_de_la_premiere_version_est_conservee(self):
        with tempfile.TemporaryDirectory() as d:
            chemin = Path(d) / "v1.db"
            import sqlite3
            c = sqlite3.connect(chemin)
            c.executescript(MIGRATIONS[0])
            c.executescript(
                "INSERT INTO tontines(nom, montant_main, frequence, date_debut) VALUES ('V1', 5000, 'weekly', '2026-01-01');"
                "INSERT INTO membres(tontine_id, nom) VALUES (1, 'Anne');"
                "INSERT INTO seances(tontine_id, numero, date_seance) VALUES (1, 1, '2026-01-01');"
                "INSERT INTO paiements(seance_id, membre_id, montant_du, paye) VALUES (1, 1, 5000, 1);"
                "PRAGMA user_version = 1;")
            c.commit()
            c.close()
            s = Services.creer(Database(chemin))
            self.assertEqual(s.db.version(), len(MIGRATIONS))
            self.assertEqual(s.tontines.get_tontine(1)["nom"], "V1")
            self.assertTrue(s.tontines.paiements(1)[0]["paye"])
            s.db.close()


class TestDateChoisie(unittest.TestCase):
    def test_le_jour_choisi_ne_recule_pas(self):
        choisi = date(2026, 3, 15)
        for valeur in (
            datetime(2026, 3, 15),                                          # heure locale sans fuseau
            datetime(2026, 3, 14, 23, tzinfo=timezone.utc),                 # Cameroun (UTC+1) exprimé en UTC
            datetime(2026, 3, 15, 5, tzinfo=timezone.utc),                  # fuseau à l'ouest
        ):
            self.assertEqual(picked_date(valeur), choisi, valeur)


class TestTextes(unittest.TestCase):
    def test_chaque_texte_utilise_existe(self):
        source = "".join(p.read_text(encoding="utf-8") for p in (RACINE / "coutiza").rglob("*.py")
                         if p.name != "i18n.py")
        cles = set(re.findall(r"""(?<![\w])t\(\s*["']([a-z0-9_]+)["']\s*[,)]""", source))
        self.assertEqual(sorted(cles - set(STRINGS["fr"])), [])

    def test_pas_de_touche_entree_qui_declenche_une_action(self):
        for fichier in (RACINE / "coutiza" / "ui").rglob("*.py"):
            self.assertNotIn("on_submit=", fichier.read_text(encoding="utf-8"), fichier.name)


if __name__ == "__main__":
    unittest.main()
