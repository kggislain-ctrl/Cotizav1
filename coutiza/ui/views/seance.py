"""La réunion : un toucher sur un nom = payé / pas payé ; « Autre montant » pour un paiement partiel.

Les lignes sont modifiées sur place (sans reconstruire l'écran) pour que la liste
ne remonte pas en haut à chaque toucher, même avec 40 membres.
"""
import flet as ft

from ...services import rapports as rp
from ...services.tontines import ServiceError
from .. import theme as th
from ..widgets import (BOLD, avatar, base_view, big_button, card, confirm, error_view, form_dialog, text, toast)
from ...guard import safe


class _Ligne:
    """Une ligne de la liste : nom, montant dû, état payé / partiel / pas payé."""

    def __init__(self, app, tt, seance, p, on_change):
        self.app, self.tt, self.seance, self.p, self.on_change = app, tt, seance, p, on_change
        t = app.t
        self.details = text("", size=16)
        self.icone = ft.Icon(size=26)
        self.libelle = ft.Text(size=18, weight=BOLD)
        self.badge = ft.Container(
            content=ft.Row([self.icone, self.libelle], spacing=6, tight=True),
            border_radius=14,
            padding=ft.padding.symmetric(horizontal=12, vertical=10),
        )
        style = ft.ButtonStyle(color=th.GREEN, text_style=ft.TextStyle(size=16, weight=BOLD))
        self.rappel = ft.TextButton(text=t("s_remind"), icon=ft.Icons.CHAT, icon_color=th.GREEN, style=style,
                                    on_click=safe(self._rappeler))
        self.autre = ft.TextButton(text=t("s_other_amount"), icon=ft.Icons.EDIT, icon_color=th.GREEN, style=style,
                                   on_click=safe(self._autre_montant))
        boutons = [self.autre] + ([self.rappel] if p["telephone"] else [])
        colonne = [ft.Text(p["nom"], size=21, weight=BOLD, color=th.INK), self.details, ft.Row(boutons, spacing=0, wrap=True)]
        self.carte = card(
            ft.Row([avatar(p["nom"]), ft.Column(colonne, spacing=2, expand=True), self.badge], spacing=14),
            on_click=self._basculer,
        )
        self.dessiner()

    def _fixer(self, montant: int) -> None:
        self.p["montant_paye"] = montant
        self.p["paye"] = montant >= self.p["total_du"]
        self.p["reste"] = max(self.p["total_du"] - montant, 0)

    def dessiner(self) -> None:
        t, p = self.app.t, self.p
        partiel = not p["paye"] and p["montant_paye"] > 0
        if p["paye"]:
            fond, couleur, icone, libelle = th.GREEN_LIGHT, th.GREEN_DARK, ft.Icons.CHECK_CIRCLE, t("s_paid")
        elif partiel:
            fond, couleur, icone, libelle = th.OCHRE_LIGHT, th.OCHRE_DARK, ft.Icons.TIMELAPSE, t("s_partial")
        else:
            fond, couleur, icone, libelle = th.RED_LIGHT, th.RED, ft.Icons.SCHEDULE, t("s_unpaid")
        self.badge.bgcolor = fond
        self.icone.name, self.icone.color = icone, couleur
        self.libelle.value, self.libelle.color = libelle, couleur
        if partiel:
            self.details.value = t("s_partial_detail", paye=t.money(p["montant_paye"]), total=t.money(p["total_du"]))
        else:
            self.details.value = f"{t.plural('mains', p['mains'])} · {t.money(p['total_du'])}"
        self.carte.border = ft.border.all(2, th.GREEN) if p["paye"] else ft.border.all(1, th.LINE)
        self.rappel.visible = not p["paye"]

    def _basculer(self, e) -> None:
        try:
            paye = self.app.svc.basculer_paiement(self.seance["id"], self.p["membre_id"])
        except ServiceError as ex:
            return toast(self.app, self.app.t(f"err_{ex.code}"), error=True)
        self._fixer(self.p["total_du"] if paye else 0)
        self.dessiner()
        self.on_change()
        self.app.page.update()

    def _autre_montant(self, e) -> None:
        t, p = self.app.t, self.p

        def enregistrer(v):
            montant = v["montant"] or 0
            self.app.svc.definir_paiement(self.seance["id"], p["membre_id"], montant)
            self._fixer(montant)
            self.dessiner()
            self.on_change()
            self.app.page.update()

        form_dialog(self.app, t("s_other_title", nom=p["nom"]),
                    [{"key": "montant", "label": t("s_other_label"), "kind": "number",
                      "value": str(p["montant_paye"]) if p["montant_paye"] else ""}],
                    enregistrer, intro=t("s_other_hint", total=t.money(p["total_du"])), refresh=False)

    def _rappeler(self, e) -> None:
        texte = rp.rappel(self.app.t, self.tt, self.seance, self.p)
        self.app.share_whatsapp(texte, self.p["telephone"])


def build(app, tid: int) -> ft.View:
    t, svc = app.t, app.svc
    route = f"/tontine/{tid}/seance"
    tt = svc.get_tontine(tid)
    if tt is None:
        return error_view(app, route, "introuvable")
    try:
        seance = svc.ouvrir_seance(tid)
    except ServiceError as ex:
        return error_view(app, route, ex.code)
    sid = seance["id"]

    barre = ft.ProgressBar(color=th.GREEN, bgcolor=th.LINE, bar_height=14)
    montants = ft.Text(size=22, weight=BOLD, color=th.INK)
    compte = text("", size=18)
    solidarite = text("", size=17)

    def maj_entete() -> None:
        r = svc.resume_seance(sid)
        barre.value = r["collecte"] / r["attendu"] if r["attendu"] else 0
        montants.value = t("s_collected", collecte=t.money(r["collecte"]), attendu=t.money(r["attendu"]))
        compte.value = t("s_count", payes=r["nb_payes"], total=r["nb_total"])
        if r["solidarite_attendue"]:
            solidarite.value = t("s_solidarity", collecte=t.money(r["solidarite_collectee"]),
                                 attendu=t.money(r["solidarite_attendue"]))

    maj_entete()
    lignes = [_Ligne(app, tt, seance, p, maj_entete) for p in svc.paiements(sid)]

    def partager(e) -> None:
        texte = rp.point_seance(t, tt, svc.get_seance(sid), svc.resume_seance(sid),
                                app.signataire(tid, "tresoriere", "secretaire", "president"))
        app.share_whatsapp(texte)

    def terminer(e) -> None:
        n = len(svc.resume_seance(sid)["impayes"])
        message = t("s_finish_all") if n == 0 else t.plural("s_finish_unpaid", n)

        def faire() -> None:
            try:
                svc.cloturer_seance(sid)
            except ServiceError as ex:
                return toast(app, t(f"err_{ex.code}"), error=True)
            toast(app, t("s_done"))
            app.go(f"/tontine/{tid}")

        confirm(app, t("s_finish_title"), message, faire, t("s_finish_yes"))

    entete = card(ft.Column([
        text(t("s_receives"), size=17),
        ft.Row([
            avatar(seance["beneficiaire_nom"] or "?"),
            ft.Text(seance["beneficiaire_nom"] or "—", size=26, weight=BOLD, color=th.GREEN_DARK, expand=True),
        ], spacing=14),
        text(t.date(seance["date_seance"]), size=17),
        barre, montants, compte, solidarite,
    ], spacing=8))

    controls = [entete, text(t("s_hint"), size=17)] + [ligne.carte for ligne in lignes] + [
        big_button(t("s_roll_call"), lambda e: app.go(f"{route[:-7]}/appel"), icon=ft.Icons.CHECKLIST,
                   kind="secondary"),
        big_button(t("s_share"), partager, icon=ft.Icons.SEND, kind="secondary"),
        big_button(t("s_finish"), terminer, icon=ft.Icons.CHECK_CIRCLE),
    ]
    return base_view(app, route, t("s_title", n=seance["numero"]), controls)
