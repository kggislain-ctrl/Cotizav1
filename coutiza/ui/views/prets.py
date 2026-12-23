"""Les prêts de la caisse : capital, intérêts, échéance, remboursements."""
from datetime import date, timedelta

import flet as ft

from ..widgets import (BOLD, action_dialog, avatar, base_view, big_button, card, chip, error_view, form_dialog,
                       member_options, text, to_int, toast)
from .. import theme as th


def _nouveau(app, tid: int) -> None:
    t = app.t
    champs = [
        {"key": "membre", "label": t("c_member"), "kind": "choice", "options": member_options(app, tid)},
        {"key": "capital", "label": t("l_capital"), "kind": "number", "value": ""},
        {"key": "taux", "label": t("l_rate"), "kind": "number", "value": "0"},
        {"key": "echeance", "label": t("l_due_date"), "kind": "date", "value": date.today() + timedelta(days=30)},
        {"key": "libelle", "label": t("c_label"), "value": ""},
    ]

    def accorder(v):
        app.caisse.accorder_pret(tid, to_int(v["membre"]), v["capital"], v["taux"], v["echeance"], v["libelle"])
        if app.caisse.solde(tid)["solde"] < 0:
            toast(app, t("l_negative"), error=True)

    form_dialog(app, t("l_new"), champs, accorder, save_label=t("l_grant"))


def _rembourser(app, c: dict) -> None:
    t = app.t
    form_dialog(app, t("l_repay_title", nom=c["membre_nom"]),
                [{"key": "montant", "label": t("c_amount"), "kind": "number", "value": str(c["reste"])}],
                lambda v: app.caisse.encaisser_creance(c["id"], v["montant"]), save_label=t("l_repay"))


def _ligne(app, c: dict) -> ft.Container:
    t = app.t
    etat = chip(t("l_repaid"), "ok", ft.Icons.CHECK_CIRCLE) if c["reste"] == 0 else \
        chip(t("f_due", montant=t.money(c["reste"])), "warn" if c["paye"] else "late")
    lignes = [ft.Text(c["membre_nom"], size=21, weight=BOLD, color=th.INK),
              text(t("l_detail", capital=t.money(c["capital"]), interets=t.money(c["interets"]),
                     total=t.money(c["montant"])), size=16)]
    if c["echeance"]:
        lignes.append(text(t("l_due", date=t.date(c["echeance"])), size=16))

    def toucher(e):
        if c["reste"] > 0:
            action_dialog(app, c["membre_nom"], [(t("l_repay"), lambda: _rembourser(app, c), "primary")])

    return card(ft.Row([avatar(c["membre_nom"]), ft.Column(lignes, spacing=2, expand=True), etat], spacing=14),
                on_click=toucher)


def build(app, tid: int) -> ft.View:
    t = app.t
    route = f"/tontine/{tid}/prets"
    if app.svc.get_tontine(tid) is None:
        return error_view(app, route, "introuvable")
    prets = app.caisse.lister_creances(tid, "pret")
    controls = [big_button(t("l_add"), lambda e: _nouveau(app, tid), icon=ft.Icons.ADD)]
    controls += [_ligne(app, c) for c in prets] or [text(t("l_empty"), size=19)]
    return base_view(app, route, t("m_loans"), controls)
