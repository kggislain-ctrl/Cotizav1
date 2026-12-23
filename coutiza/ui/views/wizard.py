"""Création d'une tontine : UN seul formulaire, cinq blocs numérotés (le dernier est facultatif).

Choix de conception : pas d'étapes qui se remplacent les unes les autres. Un écran unique n'a pas
d'état caché à désynchroniser, et rien n'est reconstruit pendant la saisie.
"""
from datetime import date

import flet as ft

from ...services.tontines import ServiceError
from ...utils import FREQUENCES, parse_int
from .. import theme as th
from ..widgets import (OptionGroup, base_view, big_button, date_button, field, section, text, toast)


def build(app) -> ft.View:
    t, svc = app.t, app.svc
    etat = {"freq": "monthly", "date": date.today()}

    nom = field(t("wiz_f_nom"), hint=t("wiz_h_nom"), words=True)
    montant = field(t("wiz_f_montant"), keyboard=ft.KeyboardType.NUMBER)
    solidarite = field(t("g_solidarity"), keyboard=ft.KeyboardType.NUMBER)
    apercu = text("", size=20, color=th.GREEN_DARK, bold=True)
    frequence = OptionGroup([(f, t(f"freq_{f}").capitalize()) for f in FREQUENCES], etat["freq"],
                            on_change=lambda cle: etat.__setitem__("freq", cle))
    bouton_date = date_button(app, t("wiz_pick_date"), etat["date"],
                              on_change=lambda d: etat.__setitem__("date", d))

    def saisie(e):
        valeur = parse_int(montant.value)
        apercu.value = t("wiz_preview", montant=t.money(valeur)) if valeur else ""
        apercu.update()  # on ne met à jour que ce texte, jamais le champ en cours de saisie

    montant.on_change = saisie

    def creer(e):
        nom.error_text = montant.error_text = None
        if not (nom.value or "").strip():
            nom.error_text = t("err_nom_vide")
        if not parse_int(montant.value):
            montant.error_text = t("err_montant_invalide")
        if nom.error_text or montant.error_text:
            app.page.update()
            return
        try:
            tid = svc.creer_tontine(nom.value, parse_int(montant.value), etat["freq"], etat["date"],
                                    parse_int(solidarite.value))
        except ServiceError as ex:
            return toast(app, t(f"err_{ex.code}"), error=True)
        app.go(f"/tontine/{tid}/membres")  # on enchaîne sur l'ajout des membres

    controls = [
        section(1, t("wiz_q_nom"), nom),
        section(2, t("wiz_q_montant"), text(t("wiz_h_montant")), montant, apercu),
        section(3, t("wiz_q_freq"), frequence.control),
        section(4, t("wiz_q_date"), bouton_date),
        section(5, t("wiz_q_solidarity"), text(t("g_solidarity_hint")), solidarite),
        big_button(t("wiz_create"), creer, icon=ft.Icons.CHECK),
    ]
    return base_view(app, "/nouvelle", t("wiz_title"), controls)
