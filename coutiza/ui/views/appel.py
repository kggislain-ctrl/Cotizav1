"""L'appel : présent / absent / excusé, et amende automatique des absents."""
import flet as ft

from ...services.tontines import ServiceError
from .. import theme as th
from ..widgets import (BOLD, avatar, base_view, big_button, card, chip, confirm, error_view, text, toast)

_STYLE = {None: ("neutral", "a_unmarked"), "present": ("ok", "a_present"),
          "absent": ("late", "a_absent"), "excuse": ("warn", "a_excused")}


def build(app, tid: int) -> ft.View:
    t, svc = app.t, app.svc
    route = f"/tontine/{tid}/appel"
    tt = svc.get_tontine(tid)
    if tt is None:
        return error_view(app, route, "introuvable")
    try:
        seance = svc.ouvrir_seance(tid)
    except ServiceError as ex:
        return error_view(app, route, ex.code)
    sid = seance["id"]
    resume = text("", size=18, color=th.INK, bold=True)

    def maj_resume() -> None:
        r = svc.resume_presences(sid)
        resume.value = t("a_summary", present=r["present"], absent=r["absent"], excuse=r["excuse"],
                         non_note=r["non_note"])

    def ligne(p: dict) -> ft.Container:
        etat = ft.Container()

        def dessiner() -> None:
            kind, cle = _STYLE[p["statut"]]
            etat.content = chip(t(cle), kind)

        def basculer(e) -> None:
            try:
                p["statut"] = svc.basculer_presence(sid, p["membre_id"])
            except ServiceError as ex:
                return toast(app, t(f"err_{ex.code}"), error=True)
            dessiner()
            maj_resume()
            app.page.update()

        dessiner()
        return card(ft.Row([avatar(p["nom"]),
                            ft.Text(p["nom"], size=21, weight=BOLD, color=th.INK, expand=True), etat], spacing=14),
                    on_click=basculer)

    maj_resume()
    controls = [text(t("a_hint"), size=17), resume] + [ligne(p) for p in svc.presences(sid)]
    if tt["amende_absence"] > 0:
        def amender() -> None:
            try:
                n = app.caisse.amender_absents(sid)
            except ServiceError as ex:
                return toast(app, t(f"err_{ex.code}"), error=True)
            toast(app, t.plural("a_fined", n))

        controls.append(big_button(
            t("a_fine_absent", montant=t.money(tt["amende_absence"])),
            lambda e: confirm(app, t("a_fine_title"), t("a_fine_text", montant=t.money(tt["amende_absence"])),
                              amender, t("a_fine_yes")),
            icon=ft.Icons.GAVEL, kind="danger"))
    return base_view(app, route, t("a_title"), controls)
