"""Ordre de passage : tirage au sort, ajustement manuel, partage WhatsApp."""
import flet as ft

from ...services import rapports as rp
from ...services.tontines import ServiceError
from .. import theme as th
from ..widgets import (BOLD, base_view, big_button, card, chip, confirm, error_view, text, toast)
from ...guard import safe


def build(app, tid: int) -> ft.View:
    t, svc = app.t, app.svc
    route = f"/tontine/{tid}/ordre"
    tt = svc.get_tontine(tid)
    if tt is None:
        return error_view(app, route, "introuvable")

    liste = ft.Column(spacing=10)

    def bouger(slot_id: int, delta: int) -> None:
        try:
            svc.deplacer(slot_id, delta)
        except ServiceError as ex:
            return toast(app, t(f"err_{ex.code}"), error=True)
        dessiner()
        app.page.update()  # sur place : la liste ne remonte pas en haut

    def carte(r: dict, est_prochain: bool, premier: bool, dernier: bool) -> ft.Container:
        if r["recu"]:
            etat = chip(t("o_received"), "ok", ft.Icons.CHECK_CIRCLE)
            detail = None
        else:
            etat = chip(t("o_next"), "warn") if est_prochain else chip(t("o_waiting"), "neutral")
            detail = text(t.date(r["date_prevue"]), size=17)
        gauche = [ft.Text(r["nom"], size=22, weight=BOLD, color=th.INK)]
        if detail:
            gauche.append(detail)
        lignes = [ft.Row([
            ft.Container(
                content=ft.Text(str(r["position"]), size=22, weight=BOLD, color=th.WHITE),
                width=44, height=44, border_radius=22, bgcolor=th.GREEN_DARK,
                alignment=ft.alignment.center,
            ),
            ft.Column(gauche, spacing=2, expand=True),
            etat,
        ], spacing=14)]
        if not r["recu"]:
            style = ft.ButtonStyle(color=th.GREEN, text_style=ft.TextStyle(size=17, weight=BOLD))
            boutons = []
            if not premier:
                boutons.append(ft.TextButton(text=t("o_up"), icon=ft.Icons.ARROW_UPWARD, style=style,
                                             on_click=safe(lambda e, i=r["id"]: bouger(i, -1))))
            if not dernier:
                boutons.append(ft.TextButton(text=t("o_down"), icon=ft.Icons.ARROW_DOWNWARD, style=style,
                                             on_click=safe(lambda e, i=r["id"]: bouger(i, 1))))
            if boutons:
                lignes.append(ft.Row(boutons, spacing=8))
        return card(ft.Column(lignes, spacing=4), border_color=th.OCHRE_DARK if est_prochain else th.LINE)

    def dessiner() -> None:
        rows = svc.ordre_avec_dates(tid)
        attente = [r["id"] for r in rows if not r["recu"]]
        liste.controls = [
            carte(r, bool(attente) and r["id"] == attente[0],
                  premier=bool(attente) and r["id"] == attente[0],
                  dernier=bool(attente) and r["id"] == attente[-1])
            for r in rows
        ]

    def tirer() -> None:
        try:
            svc.tirer_au_sort(tid)
        except ServiceError as ex:
            return toast(app, t(f"err_{ex.code}"), error=True)
        app.refresh()

    def partager(e) -> None:
        app.share_whatsapp(rp.ordre_passage(t, tt, svc.ordre_avec_dates(tid),
                                             app.signataire(tid, "president", "secretaire")))

    ordre = svc.ordre(tid)
    controls = []
    if not ordre:
        controls += [text(t("o_empty"), size=20), big_button(t("o_draw"), lambda e: tirer(), icon=ft.Icons.CASINO)]
    else:
        dessiner()
        verrouille = any(r["recu"] for r in ordre)
        controls += [text(t("o_hint"), size=17), liste,
                     big_button(t("o_share"), partager, icon=ft.Icons.SEND, kind="secondary")]
        if verrouille:
            controls.append(text(t("o_locked"), size=17))
        else:
            controls.append(big_button(
                t("o_redraw"),
                lambda e: confirm(app, t("o_redraw_title"), t("o_redraw_text"), tirer, t("o_redraw_yes")),
                icon=ft.Icons.CASINO, kind="ghost"))
    return base_view(app, route, t("o_title"), controls)
