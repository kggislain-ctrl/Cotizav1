"""Les amendes : retards, absences, autres sanctions."""
import flet as ft

from ..widgets import (BOLD, action_dialog, avatar, base_view, big_button, card, chip, confirm, error_view,
                       form_dialog, member_options, text, to_int)
from .. import theme as th


def _nouvelle(app, tid: int, tt: dict) -> None:
    t = app.t
    champs = [
        {"key": "membre", "label": t("c_member"), "kind": "choice", "options": member_options(app, tid)},
        {"key": "motif", "label": t("f_reason"), "kind": "choice", "value": "retard",
         "options": [(m, t(f"motif_{m}")) for m in ("retard", "absence", "autre")]},
        {"key": "montant", "label": t("c_amount"), "kind": "number",
         "value": str(tt["amende_retard"]) if tt["amende_retard"] else ""},
        {"key": "libelle", "label": t("c_label"), "value": ""},
    ]
    form_dialog(app, t("f_new"), champs, lambda v: app.caisse.creer_amende(
        tid, to_int(v["membre"]), v["montant"], v["motif"] or "autre", v["libelle"]))


def _encaisser(app, c: dict) -> None:
    t = app.t
    form_dialog(app, t("f_collect_title", nom=c["membre_nom"]),
                [{"key": "montant", "label": t("c_amount"), "kind": "number", "value": str(c["reste"])}],
                lambda v: app.caisse.encaisser_creance(c["id"], v["montant"]), save_label=t("f_collect"))


def _ligne(app, c: dict) -> ft.Container:
    t = app.t
    if c["reste"] == 0:
        etat = chip(t("f_paid"), "ok", ft.Icons.CHECK_CIRCLE)
    else:
        etat = chip(t("f_due", montant=t.money(c["reste"])), "warn" if c["paye"] else "late")
    motif = t(f"motif_{c['motif']}") + (f" {c['libelle']}" if c["libelle"] else "")

    def toucher(e):
        actions = []
        if c["reste"] > 0:
            actions.append((t("f_collect"), lambda: _encaisser(app, c), "primary"))
        if c["paye"] == 0:
            actions.append((t("f_delete"), lambda: confirm(
                app, t("f_delete_title"), t("f_delete_text"),
                lambda: (app.caisse.supprimer_amende(c["id"]), app.refresh()), t("f_delete_yes"), danger=True),
                "danger"))
        if actions:
            action_dialog(app, c["membre_nom"], actions, motif)

    return card(ft.Row([avatar(c["membre_nom"]),
                        ft.Column([ft.Text(c["membre_nom"], size=21, weight=BOLD, color=th.INK),
                                   text(f"{motif} · {t.money(c['montant'])}", size=16)], spacing=2, expand=True),
                        etat], spacing=14), on_click=toucher)


def build(app, tid: int) -> ft.View:
    t = app.t
    route = f"/tontine/{tid}/amendes"
    tt = app.svc.get_tontine(tid)
    if tt is None:
        return error_view(app, route, "introuvable")
    amendes = app.caisse.lister_creances(tid, "amende")
    controls = [big_button(t("f_add"), lambda e: _nouvelle(app, tid, tt), icon=ft.Icons.ADD),
                text(t("f_hint"), size=17)]
    controls += [_ligne(app, c) for c in amendes] or [text(t("f_empty"), size=19)]
    return base_view(app, route, t("m_fines"), controls)
