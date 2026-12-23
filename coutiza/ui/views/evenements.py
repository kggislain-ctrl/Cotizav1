"""Aides et événements : décès, mariage, naissance, maladie, fête…"""
from datetime import date

import flet as ft

from ...services import rapports as rp
from ...services.caisse import TYPES_EVENEMENT
from ..widgets import (BOLD, action_dialog, base_view, big_button, card, chip, confirm, error_view, form_dialog,
                       member_options, text, to_int)
from .. import theme as th

_ICONES = {"deces": ft.Icons.SENTIMENT_VERY_DISSATISFIED, "mariage": ft.Icons.FAVORITE, "naissance": ft.Icons.CHILD_CARE,
           "maladie": ft.Icons.LOCAL_HOSPITAL, "fete": ft.Icons.CELEBRATION, "autre": ft.Icons.EVENT}


def _nouveau(app, tid: int) -> None:
    t = app.t
    champs = [
        {"key": "type", "label": t("e_type"), "kind": "choice", "value": "mariage",
         "options": [(k, t(f"evt_{k}")) for k in TYPES_EVENEMENT]},
        {"key": "membre", "label": t("e_member"), "kind": "choice", "value": "0",
         "options": member_options(app, tid, vide=t("c_nobody"))},
        {"key": "titre", "label": t("e_title"), "value": ""},
        {"key": "aide", "label": t("e_aid"), "kind": "number", "value": ""},
        {"key": "jour", "label": t("c_date"), "kind": "date", "value": date.today()},
        {"key": "notes", "label": t("e_notes"), "kind": "multiline", "value": ""},
    ]
    form_dialog(app, t("e_new"), champs, lambda v: app.caisse.creer_evenement(
        tid, v["type"] or "autre", v["titre"], v["jour"], to_int(v["membre"]), v["aide"], v["notes"]))


def _ligne(app, tid: int, tt: dict, e: dict) -> ft.Container:
    t = app.t
    corps = [ft.Text(f"{t('evt_' + e['type'])} {e['titre']}".strip(), size=20, weight=BOLD, color=th.INK),
             text(t.date(e["date_evt"]), size=16)]
    if e["membre_nom"]:
        corps.append(text(e["membre_nom"], size=16))

    def toucher(ev):
        action_dialog(app, t(f"evt_{e['type']}"), [
            (t("e_share"), lambda: app.share_whatsapp(rp.evenement(
                t, tt, e, app.signataire(tid, "sociale", "secretaire", "president"))), "primary"),
            (t("e_delete"), lambda: confirm(
                app, t("e_delete_title"), t("e_delete_text"),
                lambda: (app.caisse.supprimer_evenement(e["id"]), app.refresh()), t("e_delete_yes"), danger=True),
             "danger"),
        ], e["titre"])

    droite = [chip(t.money(e["montant_aide"]), "ok")] if e["montant_aide"] else []
    return card(ft.Row([ft.Icon(_ICONES[e["type"]], size=32, color=th.GREEN),
                        ft.Column(corps, spacing=2, expand=True), *droite], spacing=14), on_click=toucher)


def build(app, tid: int) -> ft.View:
    t = app.t
    route = f"/tontine/{tid}/aides"
    tt = app.svc.get_tontine(tid)
    if tt is None:
        return error_view(app, route, "introuvable")
    controls = [big_button(t("e_add"), lambda e: _nouveau(app, tid), icon=ft.Icons.ADD), text(t("e_hint"), size=17)]
    controls += [_ligne(app, tid, tt, e) for e in app.caisse.lister_evenements(tid)] or [text(t("e_empty"), size=19)]
    return base_view(app, route, t("m_aid"), controls)
