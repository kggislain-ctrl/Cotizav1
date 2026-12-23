"""Tous les messages que Coutiza prépare pour le groupe WhatsApp.

Chaque fonction prend le traducteur `t` et des données déjà lues en base, et renvoie un texte prêt
à envoyer. Aucun accès à la base ni à l'interface ici : ce sont de simples fonctions, faciles à tester.
Le texte est signé du titulaire du poste concerné (« — Awa, Trésorier(ère) ») quand le bureau est renseigné.
"""
from __future__ import annotations


def _court(d) -> str:
    return f"{d.day:02d}/{d.month:02d}"


def _pied(t, signataire: dict | None) -> list[str]:
    lignes = [""]
    if signataire:
        lignes.append(t("wa_signed", nom=signataire["nom"], poste=t(f"poste_{signataire['code']}")))
    lignes.append(f"_{t('wa_footer')}_")
    return lignes


def _entete(t, tontine: dict, icone: str, titre_cle: str, **kw) -> list[str]:
    return [f"*{icone} {tontine['nom']}*", t(titre_cle, **kw)]


# --------------------------------------------------------------------------- réunion
def point_seance(t, tontine: dict, seance: dict, resume: dict, signataire: dict | None = None) -> str:
    lignes = [f"*{tontine['nom']}*", t("wa_header", n=seance["numero"], date=t.date(seance["date_seance"]))]
    if seance.get("beneficiaire_nom"):
        lignes.append(t("wa_receives", nom=seance["beneficiaire_nom"]))
    lignes += ["", t("wa_collected", collecte=t.money(resume["collecte"]), attendu=t.money(resume["attendu"]),
                     payes=resume["nb_payes"], total=resume["nb_total"])]
    if resume["solidarite_attendue"]:
        lignes.append(t("wa_solidarity", collecte=t.money(resume["solidarite_collectee"]),
                        attendu=t.money(resume["solidarite_attendue"])))
    lignes.append("")
    if resume["payes"]:
        lignes.append(t("wa_paid_title"))
        lignes += [f"• {r['nom']}" for r in resume["payes"]]
        lignes.append("")
    if resume["impayes"]:
        lignes.append(t("wa_unpaid_title"))
        lignes += [f"• {r['nom']} – {t('wa_remaining', montant=t.money(r['reste']))}" for r in resume["impayes"]]
    else:
        lignes.append(t("wa_all_paid"))
    return "\n".join(lignes + _pied(t, signataire))


def ordre_passage(t, tontine: dict, ordre: list[dict], signataire: dict | None = None) -> str:
    lignes = [f"*{tontine['nom']}*", t("wa_order_title", n=tontine["cycle"]), ""]
    prochain_vu = False
    for r in ordre:
        if r["recu"]:
            fin = f"✅ {t('wa_order_received')}"
        else:
            fin = t.date(r["date_prevue"])
            if not prochain_vu:
                fin += f" ← {t('wa_order_next')}"
                prochain_vu = True
        lignes.append(f"{r['position']}. {r['nom']} – {fin}")
    return "\n".join(lignes + _pied(t, signataire))


def rappel(t, tontine: dict, seance: dict, paiement: dict) -> str:
    return t("wa_reminder", nom=paiement["nom"], tontine=tontine["nom"],
             montant=t.money(paiement["reste"]), date=t.date(seance["date_seance"]))


def convocation(t, tontine: dict, apercu: dict | None, lieu: str = "", precision: str = "",
                signataire: dict | None = None) -> str:
    lignes = _entete(t, tontine, "📅", "wa_convocation_title")
    if apercu:
        lignes.append(t("wa_convocation_meeting", n=apercu["numero"], date=t.date(apercu["date"])))
        lignes.append(t("wa_receives", nom=apercu["beneficiaire_nom"]))
    if lieu.strip():
        lignes.append(t("wa_place", lieu=lieu.strip()))
    lignes.append(t("wa_contribution", montant=t.money(tontine["montant_main"])))
    if tontine["montant_solidarite"]:
        lignes.append(t("wa_solidarity_each", montant=t.money(tontine["montant_solidarite"])))
    if precision.strip():
        lignes += ["", precision.strip()]
    return "\n".join(lignes + _pied(t, signataire))


def compte_rendu(t, tontine: dict, seance: dict, presences: dict, texte: str,
                 signataire: dict | None = None) -> str:
    lignes = _entete(t, tontine, "📝", "wa_minutes_title")
    lignes.append(t("wa_header", n=seance["numero"], date=t.date(seance["date_seance"])))
    if presences["total"]:
        lignes.append(t("wa_attendance", present=presences["present"], total=presences["total"]))
        if presences["absent"]:
            lignes.append(t("wa_absent_count", n=presences["absent"]))
    lignes += ["", texte.strip() or t("wa_no_minutes")]
    return "\n".join(lignes + _pied(t, signataire))


def annonce(t, tontine: dict, message: str, signataire: dict | None = None) -> str:
    return "\n".join(_entete(t, tontine, "📢", "wa_announce_title") + ["", message.strip()] + _pied(t, signataire))


# --------------------------------------------------------------------------- argent
def bilan_caisse(t, tontine: dict, solde: dict, mouvements: list[dict], jour,
                 signataire: dict | None = None) -> str:
    lignes = _entete(t, tontine, "💰", "wa_bilan_title") + [t("wa_bilan_date", date=t.date(jour)), "",
              f"*{t('wa_balance', montant=t.money(solde['solde']))}*",
              t("wa_in", montant=t.money(solde["total_entrees"])),
              t("wa_out", montant=t.money(solde["total_sorties"]))]
    for titre, detail in (("wa_in_title", solde["entrees"]), ("wa_out_title", solde["sorties"])):
        if detail:
            lignes += ["", t(titre)] + [f"• {t('cat_' + c)} : {t.money(m)}" for c, m in detail.items()]
    if mouvements:
        lignes += ["", t("wa_last_title")]
        for mv in mouvements:
            signe = "+" if mv["sens"] == "entree" else "−"
            qui = f" ({mv['membre_nom']})" if mv.get("membre_nom") else ""
            lignes.append(f"{_court(mv['date_mvt'])}  {signe} {t.money(mv['montant'])} – {t('cat_' + mv['categorie'])}{qui}")
    return "\n".join(lignes + _pied(t, signataire))


def arrieres(t, tontine: dict, lignes_dues: list[dict], signataire: dict | None = None) -> str:
    lignes = _entete(t, tontine, "⏳", "wa_arrears_title")
    if not lignes_dues:
        lignes += ["", t("wa_arrears_none")]
    else:
        lignes.append("")
        lignes += [f"• {r['nom']} : {t.money(r['du'])}" for r in lignes_dues]
        lignes += ["", f"*{t('wa_arrears_total', montant=t.money(sum(r['du'] for r in lignes_dues)))}*"]
    return "\n".join(lignes + _pied(t, signataire))


def releve_membre(t, tontine: dict, releve: dict, signataire: dict | None = None) -> str:
    lignes = [f"*{tontine['nom']}*", t("wa_statement_title", nom=releve["membre"]["nom"]), ""]
    for r in releve["reunions"]:
        icone = "✅" if r["paye"] >= r["du"] else ("🟡" if r["paye"] else "❌")
        detail = t("wa_statement_meeting", n=r["numero"], date=_court(r["date_seance"]),
                   paye=t.money(r["paye"]), du=t.money(r["du"]))
        lignes.append(f"{icone} {detail}")
    for r in releve["recus"]:
        lignes.append(f"🎁 {t('wa_statement_received', n=r['numero'], montant=t.money(r['cagnotte']))}")
    amendes = sum(c["reste"] for c in releve["amendes"])
    prets = sum(c["reste"] for c in releve["prets"])
    if releve["arriere"] or amendes or prets:
        lignes.append("")
        if releve["arriere"]:
            lignes.append(t("wa_statement_arrears", montant=t.money(releve["arriere"])))
        if amendes:
            lignes.append(t("wa_statement_fines", montant=t.money(amendes)))
        if prets:
            lignes.append(t("wa_statement_loans", montant=t.money(prets)))
    else:
        lignes += ["", t("wa_statement_clear")]
    return "\n".join(lignes + _pied(t, signataire))


def evenement(t, tontine: dict, evt: dict, signataire: dict | None = None) -> str:
    lignes = _entete(t, tontine, "📌", "wa_event_title", type=t("evt_" + evt["type"]), titre=evt["titre"] or "")
    lignes.append(t("wa_event_date", date=t.date(evt["date_evt"])))
    if evt.get("membre_nom"):
        lignes.append(t("wa_event_member", nom=evt["membre_nom"]))
    if evt["montant_aide"]:
        lignes.append(t("wa_event_aid", montant=t.money(evt["montant_aide"])))
    if evt["notes"]:
        lignes += ["", evt["notes"]]
    return "\n".join(lignes + _pied(t, signataire))
