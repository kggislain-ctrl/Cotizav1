"""« Qui doit quoi » : les arriérés des réunions terminées."""
import flet as ft

from ...services import rapports as rp
from ..widgets import (BOLD, action_dialog, avatar, base_view, big_button, card, error_view, form_dialog, text)
from .. import theme as th


def _encaisser(app, tid: int, r: dict) -> None:
    t = app.t
    form_dialog(app, t("r_collect_title", nom=r["nom"]),
                [{"key": "montant", "label": t("c_amount"), "kind": "number", "value": str(r["du"])}],
                lambda v: app.svc.encaisser_arriere(tid, r["membre_id"], v["montant"]), save_label=t("f_collect"))


def build(app, tid: int) -> ft.View:
    t = app.t
    route = f"/tontine/{tid}/arrieres"
    tt = app.svc.get_tontine(tid)
    if tt is None:
        return error_view(app, route, "introuvable")
    dus = app.svc.arrieres(tid)

    def toucher(r):
        def run(e):
            actions = [(t("f_collect"), lambda: _encaisser(app, tid, r), "primary")]
            if r["telephone"]:
                actions.append((t("s_remind"), lambda: app.share_whatsapp(
                    t("r_reminder", nom=r["nom"], tontine=tt["nom"], montant=t.money(r["du"])), r["telephone"]),
                    "secondary"))
            action_dialog(app, r["nom"], actions, t.money(r["du"]))
        return run

    controls = []
    if dus:
        controls.append(card(ft.Column([text(t("r_total"), size=17),
                                        ft.Text(t.money(sum(r["du"] for r in dus)), size=30, weight=BOLD,
                                                color=th.RED)], spacing=2)))
        controls += [card(ft.Row([avatar(r["nom"]),
                                  ft.Text(r["nom"], size=21, weight=BOLD, color=th.INK, expand=True),
                                  ft.Text(t.money(r["du"]), size=20, weight=BOLD, color=th.RED)], spacing=14),
                          on_click=toucher(r)) for r in dus]
        controls.append(big_button(
            t("r_share"), lambda e: app.share_whatsapp(rp.arrieres(
                t, tt, dus, app.signataire(tid, "tresoriere", "secretaire"))), icon=ft.Icons.SEND, kind="secondary"))
    else:
        controls.append(text(t("r_none"), size=20, color=th.GREEN_DARK, bold=True))
    return base_view(app, route, t("m_arrears"), controls)
