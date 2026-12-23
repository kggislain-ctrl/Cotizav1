"""Tests des registres : paiements partiels, arriérés, appel, caisse, amendes, prêts, aides, bureau, messages."""
import unittest
from datetime import date

from coutiza.db import Database
from coutiza.i18n import Translator
from coutiza.services import ServiceError, Services
from coutiza.services import rapports as rp


class Base(unittest.TestCase):
    def setUp(self):
        s = Services.creer(Database(":memory:"))
        self.svc, self.caisse, self.bureau, self.db = s.tontines, s.caisse, s.bureau, s.db
        self.tid = self.svc.creer_tontine("Les Amies", 10000, "monthly", date(2026, 1, 10), montant_solidarite=1000)
        self.anne = self.svc.ajouter_membre(self.tid, "Anne", "699000001", 1)
        self.paul = self.svc.ajouter_membre(self.tid, "Paul", "", 2)
        self.marie = self.svc.ajouter_membre(self.tid, "Marie", "", 1)
        self.svc.tirer_au_sort(self.tid)

    def seance(self):
        return self.svc.ouvrir_seance(self.tid)["id"]

    def ligne(self, sid, mid):
        return next(p for p in self.svc.paiements(sid) if p["membre_id"] == mid)

    def code(self, fn, *args, **kw):
        with self.assertRaises(ServiceError) as cm:
            fn(*args, **kw)
        return cm.exception.code


class TestPaiements(Base):
    def test_solidarite_par_membre_et_cotisation_par_main(self):
        sid = self.seance()
        self.assertEqual(self.ligne(sid, self.paul)["total_du"], 21000)
        r = self.svc.resume_seance(sid)
        self.assertEqual((r["attendu"], r["solidarite_attendue"]), (40000, 3000))

    def test_paiement_partiel_cagnotte_d_abord(self):
        sid = self.seance()
        self.svc.definir_paiement(sid, self.anne, 10500)
        r = self.svc.resume_seance(sid)
        self.assertEqual((r["collecte"], r["solidarite_collectee"], r["nb_payes"]), (10000, 500, 0))
        self.assertEqual(self.ligne(sid, self.anne)["reste"], 500)
        self.assertEqual(self.code(self.svc.definir_paiement, sid, self.anne, 11001), "montant_trop_grand")
        self.assertTrue(self.svc.basculer_paiement(sid, self.anne))   # un toucher complète le paiement
        self.assertFalse(self.svc.basculer_paiement(sid, self.anne))  # un second l'annule

    def test_arrieres_et_reglement_du_plus_ancien(self):
        s1 = self.seance()
        self.svc.definir_paiement(s1, self.anne, 4000)
        self.svc.cloturer_seance(s1)
        s2 = self.seance()
        self.svc.cloturer_seance(s2)
        du = {r["nom"]: r["du"] for r in self.svc.arrieres(self.tid)}
        self.assertEqual(du, {"Paul": 42000, "Anne": 18000, "Marie": 22000})
        self.assertEqual(self.code(self.svc.encaisser_arriere, self.tid, self.anne, 18001), "depasse_arriere")
        self.svc.encaisser_arriere(self.tid, self.anne, 9000)
        self.assertEqual(self.ligne(s1, self.anne)["reste"], 0)
        self.assertEqual(self.ligne(s2, self.anne)["reste"], 9000)

    def test_historique_cagnotte(self):
        sid = self.seance()
        self.svc.basculer_paiement(sid, self.paul)
        self.svc.cloturer_seance(sid)
        self.assertEqual(self.svc.historique(self.tid)[0]["cagnotte"], 20000)


class TestAppelEtAmendes(Base):
    def test_cycle_presence(self):
        sid = self.seance()
        etats = [self.svc.basculer_presence(sid, self.anne) for _ in range(4)]
        self.assertEqual(etats, ["present", "absent", "excuse", "present"])
        r = self.svc.resume_presences(sid)
        self.assertEqual((r["present"], r["non_note"], r["total"]), (1, 2, 3))

    def test_amender_les_absents_une_seule_fois(self):
        sid = self.seance()
        self.assertEqual(self.code(self.caisse.amender_absents, sid), "regle_absente")
        self.svc.modifier_tontine(self.tid, "Les Amies", 10000, 1000, amende_absence=2000)
        self.svc.basculer_presence(sid, self.anne)
        self.svc.basculer_presence(sid, self.anne)  # absente
        self.assertEqual(self.caisse.amender_absents(sid), 1)
        self.assertEqual(self.caisse.amender_absents(sid), 0)

    def test_encaisser_une_amende_alimente_la_caisse(self):
        cid = self.caisse.creer_amende(self.tid, self.paul, 2000, "retard")
        self.assertEqual(self.caisse.solde(self.tid)["solde"], 0)  # due, pas encore payée
        self.caisse.encaisser_creance(cid, 500)
        self.assertEqual(self.caisse.solde(self.tid)["solde"], 500)
        self.assertEqual(self.code(self.caisse.encaisser_creance, cid, 1501), "depasse_reste")
        self.assertEqual(self.code(self.caisse.supprimer_amende, cid), "deja_encaissee")
        self.assertEqual(self.code(self.caisse.creer_amende, self.tid, None, 100), "membre_requis")


class TestCaisse(Base):
    def test_entrees_sorties_et_solde(self):
        self.caisse.enregistrer_mouvement(self.tid, "entree", "don", 50000, "Fête")
        mv = self.caisse.enregistrer_mouvement(self.tid, "sortie", "depense", 12000, "Boissons")
        sid = self.seance()
        self.svc.basculer_paiement(sid, self.anne)  # apporte 1000 de solidarité
        s = self.caisse.solde(self.tid)
        self.assertEqual((s["total_entrees"], s["total_sorties"], s["solde"]), (51000, 12000, 39000))
        self.caisse.supprimer_mouvement(mv)
        self.assertEqual(self.caisse.solde(self.tid)["solde"], 51000)

    def test_saisie_manuelle_limitee(self):
        f = self.caisse.enregistrer_mouvement
        self.assertEqual(self.code(f, self.tid, "sortie", "pret", 100), "categorie_invalide")
        self.assertEqual(self.code(f, self.tid, "entree", "don", 0), "montant_invalide")

    def test_pret_interets_et_remboursement(self):
        self.caisse.enregistrer_mouvement(self.tid, "entree", "don", 100000)
        cid = self.caisse.accorder_pret(self.tid, self.marie, 50000, 10, date(2026, 3, 1))
        pret = self.caisse.lister_creances(self.tid, "pret")[0]
        self.assertEqual((pret["montant"], pret["interets"], pret["echeance"]), (55000, 5000, date(2026, 3, 1)))
        self.assertEqual(self.caisse.solde(self.tid)["solde"], 50000)
        self.caisse.encaisser_creance(cid, 55000)
        self.assertEqual(self.caisse.solde(self.tid)["solde"], 105000)
        self.assertEqual(self.caisse.lister_creances(self.tid, "pret", ouvertes=True), [])
        liee = self.caisse.lister_mouvements(self.tid)[0]
        self.assertEqual(self.code(self.caisse.supprimer_mouvement, liee["id"]), "mouvement_lie")

    def test_evenement_avec_aide(self):
        eid = self.caisse.creer_evenement(self.tid, "mariage", "", date(2026, 2, 1), self.anne, 25000)
        self.assertEqual(self.caisse.solde(self.tid)["sorties"], {"aide": 25000})
        self.caisse.supprimer_evenement(eid)
        self.assertEqual(self.caisse.solde(self.tid)["solde"], 0)
        self.assertEqual(self.caisse.lister_evenements(self.tid), [])


class TestBureau(Base):
    def test_attribuer_liberer_et_retrait(self):
        self.bureau.attribuer(self.tid, "tresoriere", self.anne)
        self.bureau.attribuer(self.tid, "tresoriere", self.marie)  # remplace
        self.assertEqual(self.bureau.signataire(self.tid, "president", "tresoriere")["nom"], "Marie")
        self.svc.retirer_membre(self.marie)  # quitte aussi le bureau
        self.assertIsNone(self.bureau.signataire(self.tid, "tresoriere"))
        self.bureau.attribuer(self.tid, "president", self.anne)
        self.bureau.attribuer(self.tid, "president", None)
        self.assertIsNone(self.bureau.signataire(self.tid, "president"))


class TestMessages(Base):
    def test_tous_les_messages_dans_les_deux_langues(self):
        sid = self.seance()
        self.svc.definir_paiement(sid, self.anne, 3000)
        self.svc.basculer_presence(sid, self.anne)
        self.svc.cloturer_seance(sid)
        self.bureau.attribuer(self.tid, "tresoriere", self.anne)
        self.caisse.creer_amende(self.tid, self.anne, 500, "absence", "n°1")
        self.caisse.accorder_pret(self.tid, self.anne, 5000)
        self.caisse.creer_evenement(self.tid, "deces", "", date(2026, 2, 1), self.anne, 1000, "Courage")
        tt = self.svc.get_tontine(self.tid)
        signe = self.bureau.signataire(self.tid, "tresoriere")
        for langue in ("fr", "en"):
            t = Translator(langue, strict=True)
            seance = self.svc.get_seance(sid)
            textes = [
                rp.point_seance(t, tt, seance, self.svc.resume_seance(sid), signe),
                rp.ordre_passage(t, tt, self.svc.ordre_avec_dates(self.tid), signe),
                rp.convocation(t, tt, self.svc.apercu_prochaine(self.tid), "Chez Awa", "Soyez à l'heure", signe),
                rp.compte_rendu(t, tt, seance, self.svc.resume_presences(sid), "Tout va bien", signe),
                rp.annonce(t, tt, "Bonjour à toutes", signe),
                rp.bilan_caisse(t, tt, self.caisse.solde(self.tid), self.caisse.lister_mouvements(self.tid),
                                date(2026, 2, 2), signe),
                rp.arrieres(t, tt, self.svc.arrieres(self.tid), signe),
                rp.releve_membre(t, tt, self.caisse.releve_membre(self.tid, self.anne), signe),
                rp.evenement(t, tt, self.caisse.lister_evenements(self.tid)[0], signe),
            ]
            for texte in textes:
                self.assertIn("Les Amies", texte)
                self.assertIn("Anne, ", texte)  # signature
                self.assertNotIn("{", texte)


if __name__ == "__main__":
    unittest.main()
