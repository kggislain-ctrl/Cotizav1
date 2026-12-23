"""Accueil : la liste des tontines."""
import flet as ft

from ...i18n import LANG_NAMES
from .. import theme as th
from ..widgets import BOLD, base_view, big_button, card, heading, text


def _carte(app, x: dict) -> ft.Container:
    t = app.t
    return card(
        ft.Row([
            ft.Column([
                ft.Text(x["nom"], size=24, weight=BOLD, color=th.INK),
                text(t("card_line", montant=t.money(x["montant_main"]), freq=t.freq(x["frequence"]))),
                text(t.plural("membres", x["nb_membres"])),
            ], spacing=4, expand=True),
            ft.Icon(ft.Icons.CHEVRON_RIGHT, size=32, color=th.MUTED),
        ]),
        on_click=lambda e, tid=x["id"]: app.go(f"/tontine/{tid}"),
    )


def build(app) -> ft.View:
    t = app.t
    tontines = app.svc.lister_tontines()
    nouvelle = lambda e: app.go("/nouvelle")  # noqa: E731
    if tontines:
        controls = [heading(t("home_heading"))]
        controls += [_carte(app, x) for x in tontines]
        controls.append(big_button(t("home_new"), nouvelle, icon=ft.Icons.ADD))
    else:
        controls = [
            heading(t("home_empty_title")),
            text(t("home_empty_text"), size=20, color=th.INK),
            big_button(t("home_create_first"), nouvelle, icon=ft.Icons.ADD),
        ]
    controls.append(big_button(t("home_settings"), lambda e: app.go("/reglages"), icon=ft.Icons.SETTINGS,
                               kind="ghost", subtitle=LANG_NAMES[t.lang]))
    return base_view(app, "/", t("app_name"), controls, back=False)
