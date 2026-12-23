"""Tableau de bord d'une tontine : l'écran dit lui-même quoi faire ensuite."""
import flet as ft

from ...services.tontines import ServiceError
from .. import theme as th
from ..widgets import (BOLD, base_view, big_button, card, chip, confirm, error_view, text, tile, tiles_grid,
                       toast)


def _action_principale(app, tid, action):
    t = app.t
    if action == "ajouter_membres":
        return big_button(t("act_add_members"), lambda e: app.go(f"/tontine/{tid}/membres"),
                          icon=ft.Icons.PERSON_ADD, subtitle=t("act_add_members_sub"))
    if action == "tirage":
        def tirer(e):
            try:
                app.svc.tirer_au_sort(tid)
            except ServiceError as ex:
                return toast(app, t(f"err_{ex.code}"), error=True)
            app.go(f"/tontine/{tid}/ordre")
        return big_button(t("act_draw"), tirer, icon=ft.Icons.CASINO, subtitle=t("act_draw_sub"))
    if action == "nouveau_cycle":
        def faire():
            try:
                app.svc.nouveau_cycle(tid)
            except ServiceError as ex:
                return toast(app, t(f"err_{ex.code}"), error=True)
            app.go(f"/tontine/{tid}/ordre")
        return big_button(
            t("act_new_cycle"),
            lambda e: confirm(app, t("cycle_title"), t("cycle_text"), faire, t("cycle_yes")),
            icon=ft.Icons.REPLAY, subtitle=t("act_new_cycle_sub"))
    return big_button(t("act_meeting"), lambda e: app.go(f"/tontine/{tid}/seance"),
                      icon=ft.Icons.PLAY_ARROW, subtitle=t("act_meeting_sub"))


def build(app, tid: int) -> ft.View:
    t, svc = app.t, app.svc
    tt = svc.get_tontine(tid)
    route = f"/tontine/{tid}"
    if tt is None:
        return error_view(app, route, "introuvable")

    action = svc.prochaine_action(tid)
    resume = [
        ft.Text(t("t_per_main", montant=t.money(tt["montant_main"]), freq=t.freq(tt["frequence"])),
                size=20, weight=BOLD, color=th.INK),
        text(f"{t.plural('membres', tt['nb_membres'])} · {t('t_cycle', n=tt['cycle'])}"),
    ]
    if action == "reunion":
        prochaine = svc.apercu_prochaine(tid)
        if prochaine:
            resume += [
                text(t("t_next", n=prochaine["numero"]) + f" – {t.date(prochaine['date'])}", color=th.INK),
                ft.Text(t("t_receives", nom=prochaine["beneficiaire_nom"]), size=22, weight=BOLD,
                        color=th.GREEN_DARK),
            ]
    elif action == "nouveau_cycle":
        resume.append(chip(t("t_cycle_done"), "ok", ft.Icons.CHECK_CIRCLE))
    solde = app.caisse.solde(tid)["solde"]
    resume.append(text(t("t_cash", montant=t.money(solde)), color=th.INK if solde >= 0 else th.RED, bold=True))

    go = lambda sous: (lambda e: app.go(f"{route}/{sous}"))  # noqa: E731
    vignettes = tiles_grid([
        tile(t("tile_members"), ft.Icons.GROUPS, go("membres")),
        tile(t("tile_order"), ft.Icons.FORMAT_LIST_NUMBERED, go("ordre")),
        tile(t("tile_money"), ft.Icons.SAVINGS, go("argent")),
        tile(t("tile_reports"), ft.Icons.CHAT, go("rapports")),
        tile(t("tile_history"), ft.Icons.HISTORY, go("historique")),
        tile(t("tile_org"), ft.Icons.SETTINGS, go("organisation")),
    ])
    return base_view(app, route, tt["nom"], [card(ft.Column(resume, spacing=6)),
                                            _action_principale(app, tid, action), *vignettes])
