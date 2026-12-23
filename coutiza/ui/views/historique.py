"""Historique : les réunions terminées et ce qu'a reçu chaque bénéficiaire."""
import flet as ft

from .. import theme as th
from ..widgets import BOLD, base_view, card, error_view, text


def build(app, tid: int) -> ft.View:
    t = app.t
    route = f"/tontine/{tid}/historique"
    if app.svc.get_tontine(tid) is None:
        return error_view(app, route, "introuvable")
    reunions = app.svc.historique(tid)
    if reunions:
        controls = [
            card(ft.Column([
                ft.Text(t("s_title", n=r["numero"]), size=20, weight=BOLD, color=th.INK),
                text(t.date(r["date_seance"]), size=17),
                ft.Text(t("h_received", nom=r["beneficiaire_nom"] or "—", montant=t.money(r["cagnotte"])),
                        size=19, color=th.GREEN_DARK, weight=BOLD),
            ], spacing=4))
            for r in reunions
        ]
    else:
        controls = [text(t("h_empty"), size=20)]
    return base_view(app, route, t("h_title"), controls)
