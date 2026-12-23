"""Tests de la logique métier. Lancer : python -m unittest discover -s tests -v"""
import unittest
from datetime import date

from coutiza.db import Database
from coutiza.i18n import STRINGS, Translator
from coutiza.services import rapports as rp
from coutiza.services import whatsapp as wa
from coutiza.services.tontines import ServiceError, TontineService
from coutiza.utils import add_months, date_seance, format_money, normalize_phone, parse_int


class Base(unittest.TestCase):
    def setUp(self):
        self.svc = TontineService(Database(":memory:"))
        self.tid = self.svc.creer_tontine("Les Amies", 5000, "monthly", date(2026, 1, 31))

    def membres(self, *specs):
        return [self.svc.ajouter_membre(self.tid, nom, "", mains) for nom, mains in specs]


class TestUtils(unittest.TestCase):
    def test_dates(self):
        self.assertEqual(add_months(date(2026, 1, 31), 1), date(2026, 2, 28))
        self.assertEqual(date_seance(date(2026, 1, 31), "monthly", 2), date(2026, 2, 28))
        self.assertEqual(date_seance(date(2026, 1, 31), "monthly", 3), date(2026, 3, 31))
        self.assertEqual(date_seance(date(2026, 1, 3), "weekly", 3), date(2026, 1, 17))
        self.assertEqual(date_seance(date(2026, 1, 3), "biweekly", 2), date(2026, 1, 17))

    def test_montants_et_telephones(self):
        self.assertEqual(format_money(5000), "5\u00a0000\u00a0FCFA")
        self.assertEqual(parse_int("5 000"), 5000)
        self.assertEqual(parse_int("abc"), None)
        self.assertEqual(normalize_phone("6 99 12 34 56"), "237699123456")
        self.assertEqual(normalize_phone("+237 699 12 34 56"), "237699123456")
        self.assertEqual(normalize_phone("00237699123456"), "237699123456")
        self.assertEqual(normalize_phone(""), "")


class TestTontine(Base):
    def test_validation(self):
        with self.assertRaises(ServiceError):
            self.svc.creer_tontine(" ", 5000, "monthly", date.today())
        with self.assertRaises(ServiceError):
            self.svc.creer_tontine("X", 0, "monthly", date.today())
        with self.assertRaises(ServiceError):
            self.svc.ajouter_membre(self.tid, "A", "", 25)

    def test_action_suivante(self):
        self.assertEqual(self.svc.prochaine_action(self.tid), "ajouter_membres")
        self.membres(("Anne", 1))
        self.assertEqual(self.svc.prochaine_action(self.tid), "tirage")
        self.svc.tirer_au_sort(self.tid)
        self.assertEqual(self.svc.prochaine_action(self.tid), "reunion")

    def test_tirage_une_ligne_par_main(self):
        self.membres(("Anne", 1), ("Paul", 2), ("Marie", 1))
        self.svc.tirer_au_sort(self.tid)
        ordre = self.svc.ordre(self.tid)
        self.assertEqual([o["position"] for o in ordre], [1, 2, 3, 4])
        self.assertEqual(sorted(o["nom"] for o in ordre), ["Anne", "Marie", "Paul", "Paul"])

    def test_tirage_sans_membre(self):
        with self.assertRaises(ServiceError) as cm:
            self.svc.tirer_au_sort(self.tid)
        self.assertEqual(cm.exception.code, "aucun_membre")

    def test_cycle_complet(self):
        self.membres(("Anne", 1), ("Paul", 2))
        self.svc.tirer_au_sort(self.tid)
        recus = []
        for numero in (1, 2, 3):
            s = self.svc.ouvrir_seance(self.tid)
            self.assertEqual(s["numero"], numero)
            self.assertEqual(self.svc.ouvrir_seance(self.tid)["id"], s["id"])  # idempotent
            recus.append(s["beneficiaire_nom"])
            self.svc.cloturer_seance(s["id"])
        self.assertEqual(sorted(recus), ["Anne", "Paul", "Paul"])
        self.assertTrue(self.svc.cycle_termine(self.tid))
        self.assertEqual(self.svc.prochaine_action(self.tid), "nouveau_cycle")
        with self.assertRaises(ServiceError) as cm:
            self.svc.ouvrir_seance(self.tid)
        self.assertEqual(cm.exception.code, "cycle_termine")
        self.svc.nouveau_cycle(self.tid)
        self.assertEqual(self.svc.get_tontine(self.tid)["cycle"], 2)
        self.assertEqual(self.svc.ouvrir_seance(self.tid)["numero"], 4)
        self.assertEqual(len(self.svc.historique(self.tid)), 3)

    def test_nouveau_cycle_refuse_si_en_cours(self):
        self.membres(("Anne", 1))
        self.svc.tirer_au_sort(self.tid)
        with self.assertRaises(ServiceError):
            self.svc.nouveau_cycle(self.tid)

    def test_tirage_verrouille_apres_une_reunion(self):
        self.membres(("Anne", 1), ("Paul", 1))
        self.svc.tirer_au_sort(self.tid)
        self.svc.cloturer_seance(self.svc.ouvrir_seance(self.tid)["id"])
        with self.assertRaises(ServiceError) as cm:
            self.svc.tirer_au_sort(self.tid)
        self.assertEqual(cm.exception.code, "tirage_impossible")


class TestPaiements(Base):
    def setUp(self):
        super().setUp()
        self.membres(("Anne", 1), ("Paul", 2), ("Marie", 1))
        self.svc.tirer_au_sort(self.tid)
        self.seance = self.svc.ouvrir_seance(self.tid)
        self.sid = self.seance["id"]

    def test_montants_dus(self):
        dus = {p["nom"]: p["montant_du"] for p in self.svc.paiements(self.sid)}
        self.assertEqual(dus, {"Anne": 5000, "Paul": 10000, "Marie": 5000})
        self.assertEqual(self.svc.resume_seance(self.sid)["attendu"], 20000)

    def test_basculer(self):
        paul = next(p for p in self.svc.paiements(self.sid) if p["nom"] == "Paul")
        self.assertTrue(self.svc.basculer_paiement(self.sid, paul["membre_id"]))
        r = self.svc.resume_seance(self.sid)
        self.assertEqual((r["collecte"], r["nb_payes"], len(r["impayes"])), (10000, 1, 2))
        self.assertFalse(self.svc.basculer_paiement(self.sid, paul["membre_id"]))
        self.assertEqual(self.svc.resume_seance(self.sid)["collecte"], 0)

    def test_reunion_terminee_verrouillee(self):
        self.svc.cloturer_seance(self.sid)
        mid = self.svc.paiements(self.sid)[0]["membre_id"]
        with self.assertRaises(ServiceError):
            self.svc.basculer_paiement(self.sid, mid)
        with self.assertRaises(ServiceError):
            self.svc.cloturer_seance(self.sid)

    def test_membre_ajoute_pendant_la_reunion(self):
        self.svc.ajouter_membre(self.tid, "Jean", "", 1)
        self.assertEqual(len(self.svc.paiements(self.sid)), 4)
        self.assertEqual(len(self.svc.ordre(self.tid)), 5)  # ses mains rejoignent l'ordre

    def test_membre_retire_pendant_la_reunion(self):
        paul = next(m for m in self.svc.lister_membres(self.tid) if m["nom"] == "Paul")
        self.svc.retirer_membre(paul["id"])
        self.assertEqual([p["nom"] for p in self.svc.paiements(self.sid)], ["Anne", "Marie"])
        self.assertEqual(sorted(o["nom"] for o in self.svc.ordre(self.tid)), ["Anne", "Marie"])
        self.assertEqual(self.svc.get_seance(self.sid)["beneficiaire_nom"] in ("Anne", "Marie"), True)

    def test_changer_le_nombre_de_mains(self):
        anne = next(m for m in self.svc.lister_membres(self.tid) if m["nom"] == "Anne")
        self.svc.modifier_membre(anne["id"], "Anne", "", 3)
        self.assertEqual(len([o for o in self.svc.ordre(self.tid) if o["nom"] == "Anne"]), 3)
        dus = {p["nom"]: p["montant_du"] for p in self.svc.paiements(self.sid)}
        self.assertEqual(dus["Anne"], 15000)
        self.svc.modifier_membre(anne["id"], "Anne", "", 1)
        self.assertEqual(len([o for o in self.svc.ordre(self.tid) if o["nom"] == "Anne"]), 1)


class TestOrdre(Base):
    def setUp(self):
        super().setUp()
        self.membres(("Anne", 1), ("Paul", 1), ("Marie", 1))
        self.svc.tirer_au_sort(self.tid)

    def test_deplacer(self):
        avant = [o["nom"] for o in self.svc.ordre(self.tid)]
        deuxieme = self.svc.ordre(self.tid)[1]
        self.svc.deplacer(deuxieme["id"], -1)
        apres = [o["nom"] for o in self.svc.ordre(self.tid)]
        self.assertEqual(apres, [avant[1], avant[0], avant[2]])
        self.svc.deplacer(self.svc.ordre(self.tid)[0]["id"], -1)  # déjà premier : sans effet
        self.assertEqual([o["nom"] for o in self.svc.ordre(self.tid)], apres)

    def test_beneficiaire_suit_l_ordre(self):
        s = self.svc.ouvrir_seance(self.tid)
        dernier = self.svc.ordre(self.tid)[-1]
        self.svc.deplacer(dernier["id"], -1)
        self.svc.deplacer(self.svc.ordre(self.tid)[1]["id"], -1)
        self.assertEqual(self.svc.get_seance(s["id"])["beneficiaire_nom"], dernier["nom"])

    def test_main_deja_recue_ne_bouge_pas(self):
        self.svc.cloturer_seance(self.svc.ouvrir_seance(self.tid)["id"])
        premier = self.svc.ordre(self.tid)[0]
        with self.assertRaises(ServiceError):
            self.svc.deplacer(premier["id"], 1)

    def test_dates_prevues(self):
        rows = self.svc.ordre_avec_dates(self.tid)
        self.assertEqual([r["date_prevue"] for r in rows],
                         [date(2026, 1, 31), date(2026, 2, 28), date(2026, 3, 31)])
        self.svc.cloturer_seance(self.svc.ouvrir_seance(self.tid)["id"])
        rows = self.svc.ordre_avec_dates(self.tid)
        self.assertIsNone(rows[0]["date_prevue"])
        self.assertEqual(rows[1]["numero_prevu"], 2)
        self.assertEqual(self.svc.apercu_prochaine(self.tid)["numero"], 2)

    def test_suppression_en_cascade(self):
        self.svc.ouvrir_seance(self.tid)
        self.svc.supprimer_tontine(self.tid)
        self.assertIsNone(self.svc.get_tontine(self.tid))
        self.assertEqual(self.svc.db.query("SELECT * FROM paiements"), [])


class TestWhatsApp(Base):
    def test_textes(self):
        t = Translator("fr", strict=True)
        self.membres(("Anne", 1), ("Paul", 1))
        self.svc.tirer_au_sort(self.tid)
        s = self.svc.ouvrir_seance(self.tid)
        anne = next(p for p in self.svc.paiements(s["id"]) if p["nom"] == "Anne")
        self.svc.basculer_paiement(s["id"], anne["membre_id"])
        tontine = self.svc.get_tontine(self.tid)
        texte = rp.point_seance(t, tontine, self.svc.get_seance(s["id"]), self.svc.resume_seance(s["id"]))
        self.assertIn("*Les Amies*", texte)
        self.assertIn("• Anne", texte)
        self.assertIn("• Paul – reste 5\u00a0000\u00a0FCFA", texte)
        self.assertIn("1/2", texte)
        ordre = rp.ordre_passage(t, tontine, self.svc.ordre_avec_dates(self.tid))
        self.assertIn("← prochain", ordre)
        paul = next(p for p in self.svc.paiements(s["id"]) if p["nom"] == "Paul")
        self.assertIn("Bonjour Paul", rp.rappel(t, tontine, self.svc.get_seance(s["id"]), paul))

    def test_url(self):
        self.assertTrue(wa.whatsapp_url("Bonjour é").startswith("https://wa.me/?text=Bonjour%20%C3%A9"))
        self.assertTrue(wa.whatsapp_url("x", "6 99 12 34 56").startswith("https://wa.me/237699123456?text="))


class TestI18n(unittest.TestCase):
    def test_memes_cles(self):
        self.assertEqual(set(STRINGS["fr"]), set(STRINGS["en"]))

    def test_pluriels(self):
        t = Translator("fr", strict=True)
        self.assertEqual(t.plural("membres", 0), "0 membre")
        self.assertEqual(t.plural("membres", 12), "12 membres")
        self.assertEqual(Translator("en").plural("membres", 0), "0 members")


if __name__ == "__main__":
    unittest.main()
