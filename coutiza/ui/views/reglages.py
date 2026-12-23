"""Réglages : langue, sauvegarde / restauration, journal des problèmes."""
import flet as ft

from ...config import SUPPORTED_LANGS, VERSION
from ...errors import clear_log, read_log
from ...i18n import LANG_NAMES
from ...services import sauvegarde
from ..widgets import base_view, big_button, card, form_dialog, heading, option_card, text, toast


def _restaurer(app) -> None:
    t = app.t

    def restaurer(v):
        sauvegarde.importer(app.db, v["texte"])
        app.recharger_langue()
        app.go("/")
        toast(app, t("z_restored"))

    form_dialog(app, t("z_restore"), [{"key": "texte", "label": t("z_paste"), "kind": "multiline"}], restaurer,
                save_label=t("z_restore_yes"), intro=t("z_restore_warning"), refresh=False)


def build(app) -> ft.View:
    t = app.t

    def sauvegarder(e):
        app.page.set_clipboard(sauvegarde.exporter(app.db))
        toast(app, t("z_copied"))

    controls = [heading(t("set_choose"))]
    controls += [option_card(LANG_NAMES[code], t.lang == code, lambda e, c=code: app.set_lang(c))
                 for code in SUPPORTED_LANGS]
    controls += [
        heading(t("z_title")),
        text(t("z_hint")),
        big_button(t("z_backup"), sauvegarder, icon=ft.Icons.CONTENT_COPY),
        big_button(t("z_restore"), lambda e: _restaurer(app), icon=ft.Icons.RESTORE, kind="secondary"),
        heading(t("z_log")),
    ]
    journal = read_log()
    if journal:
        def effacer(e):
            clear_log()
            app.refresh()

        controls += [
            card(ft.Text(journal, size=13, selectable=True)),
            big_button(t("z_log_send"), lambda e: app.share_whatsapp(f"Coutiza {VERSION}\n{journal}"),
                       icon=ft.Icons.SEND, kind="secondary"),
            big_button(t("z_log_clear"), effacer, icon=ft.Icons.DELETE, kind="ghost"),
        ]
    else:
        controls.append(text(t("z_log_empty")))
    controls += [text(t("set_note")), text(t("set_version", v=VERSION), size=16)]
    return base_view(app, "/reglages", t("home_settings"), controls)
