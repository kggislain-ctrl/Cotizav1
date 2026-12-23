"""Le bureau : toucher un poste puis choisir le membre."""
import flet as ft

from .. import theme as th
from ..widgets import BOLD, base_view, card, error_view, pick_dialog, text


def build(app, tid: int) -> ft.View:
    t = app.t
    route = f"/tontine/{tid}/bureau"
    if app.svc.get_tontine(tid) is None:
        return error_view(app, route, "introuvable")

    def choisir(p):
        def run(e):
            def attribuer(cle):
                app.bureau.attribuer(tid, p["code"], int(cle) if cle else None)
                app.refresh()

            pick_dialog(app, t(f"poste_{p['code']}"),
                        [(str(m["id"]), m["nom"]) for m in app.svc.lister_membres(tid)], attribuer,
                        vider=t("g_free") if p["membre_id"] else None)
        return run

    controls = [text(t("g_hint"), size=17)]
    controls += [card(ft.Column([
        text(t(f"poste_{p['code']}"), size=16),
        ft.Text(p["nom"] or t("g_vacant"), size=22, weight=BOLD,
                color=th.INK if p["nom"] else th.MUTED),
    ], spacing=2), on_click=choisir(p)) for p in app.bureau.lister(tid)]
    return base_view(app, route, t("g_board"), controls)
