"""Liste des membres + fenêtre d'ajout / de modification."""
import flet as ft

from .. import theme as th
from ..widgets import (BOLD, avatar, base_view, big_button, card, chip, confirm, error_view, form_dialog, heading,
                       text)


def _dialogue(app, tid: int, membre: dict | None = None) -> None:
    t, svc = app.t, app.svc
    champs = [
        {"key": "nom", "label": t("m_name"), "value": membre["nom"] if membre else ""},
        {"key": "tel", "label": t("m_phone"), "kind": "phone", "hint": t("m_phone_hint"),
         "value": membre["telephone"] if membre else ""},
        {"key": "mains", "label": t("m_mains"), "kind": "number", "value": str(membre["mains"]) if membre else "1"},
    ]

    def enregistrer(v):
        if membre:
            svc.modifier_membre(membre["id"], v["nom"], v["tel"], v["mains"])
        else:
            svc.ajouter_membre(tid, v["nom"], v["tel"], v["mains"])

    def retirer():
        confirm(app, t("m_remove_title", nom=membre["nom"]), t("m_remove_text"),
                lambda: (svc.retirer_membre(membre["id"]), app.refresh()), t("m_remove_yes"), danger=True)

    form_dialog(
        app, t("m_edit_title") if membre else t("m_new_title"), champs, enregistrer,
        extra_actions=[(t("m_remove"), retirer, th.RED)] if membre else None,
        again_label=None if membre else t("m_save_another"),
        again=None if membre else (lambda: _dialogue(app, tid)),
    )


def _ligne(app, tid: int, m: dict, poste: str | None) -> ft.Container:
    t = app.t
    sous = [text(m["telephone"] or "—", size=16)]
    if poste:
        sous.append(text(poste, size=16, color=th.GREEN_DARK, bold=True))
    return card(
        ft.Row([
            avatar(m["nom"]),
            ft.Column([ft.Text(m["nom"], size=21, weight=BOLD, color=th.INK), *sous], spacing=2, expand=True),
            chip(t.plural("mains", m["mains"]), "ok" if m["mains"] > 1 else "neutral"),
        ], spacing=14),
        on_click=lambda e: _dialogue(app, tid, m),
    )


def build(app, tid: int) -> ft.View:
    t = app.t
    route = f"/tontine/{tid}/membres"
    if app.svc.get_tontine(tid) is None:
        return error_view(app, route, "introuvable")
    membres = app.svc.lister_membres(tid)
    postes = {p["membre_id"]: t(f"poste_{p['code']}") for p in app.bureau.lister(tid) if p["membre_id"]}
    controls = [
        big_button(t("mem_add"), lambda e: _dialogue(app, tid), icon=ft.Icons.PERSON_ADD),
        heading(t.plural("membres", len(membres))),
    ]
    if membres:
        controls += [_ligne(app, tid, m, postes.get(m["id"])) for m in membres]
    else:
        controls.append(text(t("mem_empty"), size=20))
    return base_view(app, route, t("mem_title"), controls)
