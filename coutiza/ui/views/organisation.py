"""Menu « Organisation » : bureau, règles, suppression."""
import flet as ft

from ..widgets import confirm, error_view, hub_view


def build(app, tid: int) -> ft.View:
    t = app.t
    route = f"/tontine/{tid}/organisation"
    if app.svc.get_tontine(tid) is None:
        return error_view(app, route, "introuvable")

    def supprimer():
        app.svc.supprimer_tontine(tid)
        app.go("/")

    pris = sum(1 for p in app.bureau.lister(tid) if p["membre_id"])
    items = [
        (t("g_board"), t.plural("g_posts", pris), ft.Icons.BADGE,
         lambda e: app.go(f"/tontine/{tid}/bureau"), "primary"),
        (t("g_rules"), t("g_rules_sub"), ft.Icons.RULE, lambda e: app.go(f"/tontine/{tid}/regles"), "secondary"),
        (t("btn_delete"), None, ft.Icons.DELETE,
         lambda e: confirm(app, t("del_title"), t("del_text"), supprimer, t("del_yes"), danger=True), "danger"),
    ]
    return hub_view(app, route, t("tile_org"), items)
