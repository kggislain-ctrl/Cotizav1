"""Règles de la tontine : montants, solidarité, amendes."""
import flet as ft

from ...services.tontines import ServiceError
from ...utils import parse_int
from ..widgets import base_view, big_button, error_view, field, text, toast


def build(app, tid: int) -> ft.View:
    t, svc = app.t, app.svc
    route = f"/tontine/{tid}/regles"
    tt = svc.get_tontine(tid)
    if tt is None:
        return error_view(app, route, "introuvable")

    def montant(cle, libelle):
        return field(libelle, str(tt[cle]) if tt[cle] else "", keyboard=ft.KeyboardType.NUMBER)

    nom = field(t("wiz_f_nom"), tt["nom"], words=True)
    cotisation = montant("montant_main", t("g_per_hand"))
    solidarite = montant("montant_solidarite", t("g_solidarity"))
    absence = montant("amende_absence", t("g_fine_absence"))
    retard = montant("amende_retard", t("g_fine_late"))

    def enregistrer(e):
        try:
            svc.modifier_tontine(tid, nom.value, parse_int(cotisation.value), parse_int(solidarite.value),
                                 parse_int(absence.value), parse_int(retard.value))
        except ServiceError as ex:
            return toast(app, t(f"err_{ex.code}"), error=True)
        toast(app, t("g_saved"))
        app.back()

    controls = [text(t("g_rules_hint")), nom, cotisation, solidarite, text(t("g_solidarity_hint"), size=16),
                absence, retard, big_button(t("save"), enregistrer, icon=ft.Icons.CHECK)]
    return base_view(app, route, t("g_rules"), controls)
