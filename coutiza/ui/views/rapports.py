"""« Messages et rapports » : tout ce qu'on envoie au groupe WhatsApp, en un seul endroit."""
from datetime import date

import flet as ft

from ...services import rapports as rp
from ..widgets import error_view, form_dialog, hub_view, pick_dialog, toast


def _annonce(app, tid: int, tt: dict) -> None:
    t = app.t

    def envoyer(v):
        if v["message"].strip():
            app.share_whatsapp(rp.annonce(t, tt, v["message"],
                                          app.signataire(tid, "president", "vice_president", "secretaire")))

    form_dialog(app, t("x_announce"), [{"key": "message", "label": t("x_message"), "kind": "multiline"}],
                envoyer, save_label=t("x_send"), refresh=False)


def _convocation(app, tid: int, tt: dict) -> None:
    t = app.t

    def envoyer(v):
        app.share_whatsapp(rp.convocation(t, tt, app.svc.apercu_prochaine(tid), v["lieu"], v["precision"],
                                          app.signataire(tid, "president", "secretaire")))

    form_dialog(app, t("x_convocation"),
                [{"key": "lieu", "label": t("x_place"), "value": ""},
                 {"key": "precision", "label": t("x_extra"), "kind": "multiline"}],
                envoyer, save_label=t("x_send"), refresh=False)


def _releve(app, tid: int, tt: dict) -> None:
    t = app.t

    def envoyer(cle):
        releve = app.caisse.releve_membre(tid, int(cle))
        app.share_whatsapp(rp.releve_membre(t, tt, releve, app.signataire(tid, "tresoriere", "secretaire")))

    pick_dialog(app, t("x_statement"), [(str(m["id"]), m["nom"]) for m in app.svc.lister_membres(tid)], envoyer)


def build(app, tid: int) -> ft.View:
    t = app.t
    route = f"/tontine/{tid}/rapports"
    tt = app.svc.get_tontine(tid)
    if tt is None:
        return error_view(app, route, "introuvable")

    def bilan(e):
        app.share_whatsapp(rp.bilan_caisse(
            t, tt, app.caisse.solde(tid), app.caisse.lister_mouvements(tid, 8), date.today(),
            app.signataire(tid, "tresoriere", "commissaire", "secretaire")))

    def arrieres(e):
        app.share_whatsapp(rp.arrieres(t, tt, app.svc.arrieres(tid),
                                       app.signataire(tid, "tresoriere", "secretaire")))

    def ordre(e):
        if not app.svc.ordre(tid):
            return toast(app, t("err_pas_d_ordre"), error=True)
        app.share_whatsapp(rp.ordre_passage(t, tt, app.svc.ordre_avec_dates(tid),
                                            app.signataire(tid, "president", "secretaire")))

    items = [
        (t("x_announce"), t("x_announce_sub"), ft.Icons.CAMPAIGN, lambda e: _annonce(app, tid, tt), "primary"),
        (t("x_convocation"), t("x_convocation_sub"), ft.Icons.EVENT, lambda e: _convocation(app, tid, tt),
         "secondary"),
        (t("x_minutes"), t("x_minutes_sub"), ft.Icons.DESCRIPTION, lambda e: app.go(f"/tontine/{tid}/pv"),
         "secondary"),
        (t("x_cash"), None, ft.Icons.SAVINGS, bilan, "secondary"),
        (t("x_arrears"), None, ft.Icons.HOURGLASS_BOTTOM, arrieres, "secondary"),
        (t("x_statement"), t("x_statement_sub"), ft.Icons.PERSON, lambda e: _releve(app, tid, tt), "secondary"),
        (t("x_order"), None, ft.Icons.FORMAT_LIST_NUMBERED, ordre, "secondary"),
    ]
    return hub_view(app, route, t("tile_reports"), items)
