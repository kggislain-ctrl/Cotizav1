"""Le livre de caisse : solde, entrées, sorties."""
from datetime import date

import flet as ft

from ...services import rapports as rp
from ..widgets import (BOLD, base_view, big_button, card, confirm, error_view, form_dialog, member_options, text,
                       to_int)
from .. import theme as th

_CATEGORIES = {"entree": ("don", "autre_entree"), "sortie": ("depense", "autre_sortie")}


def _saisie(app, tid: int, sens: str) -> None:
    t = app.t
    champs = [
        {"key": "categorie", "label": t("c_category"), "kind": "choice", "value": _CATEGORIES[sens][0],
         "options": [(c, t(f"cat_{c}")) for c in _CATEGORIES[sens]]},
        {"key": "montant", "label": t("c_amount"), "kind": "number", "value": ""},
        {"key": "libelle", "label": t("c_label"), "value": ""},
        {"key": "membre", "label": t("c_member"), "kind": "choice", "value": "0",
         "options": member_options(app, tid, vide=t("c_nobody"))},
        {"key": "jour", "label": t("c_date"), "kind": "date", "value": date.today()},
    ]

    def enregistrer(v):
        app.caisse.enregistrer_mouvement(tid, sens, v["categorie"], v["montant"], v["libelle"],
                                         to_int(v["membre"]), v["jour"])

    form_dialog(app, t("c_new_in") if sens == "entree" else t("c_new_out"), champs, enregistrer)


def _ligne(app, mv: dict) -> ft.Container:
    t = app.t
    entree = mv["sens"] == "entree"
    qui = " · ".join(x for x in (mv["membre_nom"], mv["libelle"]) if x)
    corps = [ft.Text(t(f"cat_{mv['categorie']}"), size=20, weight=BOLD, color=th.INK)]
    if qui:
        corps.append(text(qui, size=16))
    corps.append(text(t.date(mv["date_mvt"]), size=15))

    def toucher(e):
        if mv["modifiable"]:
            confirm(app, t("c_delete_title"), t("c_delete_text"),
                    lambda: (app.caisse.supprimer_mouvement(mv["id"]), app.refresh()), t("c_delete_yes"),
                    danger=True)

    montant = ft.Text(("+ " if entree else "− ") + t.money(mv["montant"]), size=20, weight=BOLD,
                      color=th.GREEN_DARK if entree else th.RED)
    return card(ft.Row([ft.Column(corps, spacing=2, expand=True), montant], spacing=10), on_click=toucher)


def build(app, tid: int) -> ft.View:
    t = app.t
    route = f"/tontine/{tid}/caisse"
    tt = app.svc.get_tontine(tid)
    if tt is None:
        return error_view(app, route, "introuvable")
    s = app.caisse.solde(tid)
    lignes = [
        ft.Text(t("c_balance"), size=17, color=th.MUTED),
        ft.Text(t.money(s["solde"]), size=34, weight=BOLD, color=th.INK if s["solde"] >= 0 else th.RED),
        text(t("c_in_out", entrees=t.money(s["total_entrees"]), sorties=t.money(s["total_sorties"])), size=17),
    ]
    if "solidarite" in s["entrees"]:
        lignes.append(text(t("c_incl_solidarity", montant=t.money(s["entrees"]["solidarite"])), size=16))
    mouvements = app.caisse.lister_mouvements(tid, 60)

    def bilan(e):
        texte = rp.bilan_caisse(t, tt, s, mouvements[:8], date.today(),
                                app.signataire(tid, "tresoriere", "commissaire", "secretaire"))
        app.share_whatsapp(texte)

    controls = [
        card(ft.Column(lignes, spacing=4)),
        big_button(t("c_add_in"), lambda e: _saisie(app, tid, "entree"), icon=ft.Icons.ADD),
        big_button(t("c_add_out"), lambda e: _saisie(app, tid, "sortie"), icon=ft.Icons.REMOVE, kind="danger"),
        big_button(t("c_share"), bilan, icon=ft.Icons.SEND, kind="secondary"),
    ]
    controls += [_ligne(app, mv) for mv in mouvements] or [text(t("c_empty"), size=19)]
    return base_view(app, route, t("m_cash"), controls)
