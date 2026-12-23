"""Compte rendu (procès-verbal) de la dernière réunion."""
import flet as ft

from ...services import rapports as rp
from ..widgets import base_view, big_button, error_view, field, text, toast


def build(app, tid: int) -> ft.View:
    t, svc = app.t, app.svc
    route = f"/tontine/{tid}/pv"
    tt = svc.get_tontine(tid)
    if tt is None:
        return error_view(app, route, "introuvable")
    seance = svc.derniere_seance(tid)
    if seance is None:
        return error_view(app, route, "aucune_reunion")
    sid = seance["id"]
    champ = field(t("v_label"), seance["compte_rendu"], multiline=True)

    def enregistrer(e):
        svc.definir_compte_rendu(sid, champ.value)
        toast(app, t("v_saved"))

    def envoyer(e):
        svc.definir_compte_rendu(sid, champ.value)
        app.share_whatsapp(rp.compte_rendu(t, tt, seance, svc.resume_presences(sid), champ.value or "",
                                           app.signataire(tid, "secretaire", "president")))

    controls = [
        text(t("s_title", n=seance["numero"]) + f" – {t.date(seance['date_seance'])}", size=20),
        text(t("v_hint")),
        champ,
        big_button(t("save"), enregistrer, icon=ft.Icons.CHECK),
        big_button(t("v_share"), envoyer, icon=ft.Icons.SEND, kind="secondary"),
    ]
    return base_view(app, route, t("x_minutes"), controls)
