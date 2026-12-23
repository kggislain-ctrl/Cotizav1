"""Composants réutilisables.

Règles de conception (public peu à l'aise avec le numérique) :
icône + mot sur chaque bouton, texte ≥ 18, cibles tactiles ≥ 64 px, une seule action par écran.

Règles techniques (apprises d'un vrai bug) :
- jamais de touche « OK » du clavier qui déclenche une action : seuls les boutons agissent ;
- on lit la valeur des champs au moment du clic, jamais une copie mémorisée ;
- les choix (fréquence, langue…) se mettent à jour sur place, sans reconstruire l'écran ;
- toute action passe par `safe` : anti double-envoi + les erreurs ne plantent jamais l'application.
"""
from __future__ import annotations

import time as time_module
from datetime import date, datetime, time

import flet as ft

from ..guard import safe
from ..services.tontines import ServiceError
from ..utils import initials, parse_int, picked_date
from . import theme as th

BOLD = ft.FontWeight.BOLD

# kind -> (fond, texte, bordure)
_BUTTONS = {
    "primary": (th.GREEN, th.WHITE, None),
    "secondary": (th.WHITE, th.GREEN, th.GREEN),
    "danger": (th.WHITE, th.RED, th.RED),
    "ghost": (th.BG, th.MUTED, th.LINE),
}
# kind -> (fond, texte)
_CHIPS = {
    "ok": (th.GREEN_LIGHT, th.GREEN_DARK),
    "warn": (th.OCHRE_LIGHT, th.OCHRE_DARK),
    "late": (th.RED_LIGHT, th.RED),
    "neutral": (th.NEUTRAL_LIGHT, th.MUTED),
}


# --------------------------------------------------------------------------- texte
def heading(value: str) -> ft.Text:
    return ft.Text(value, size=28, weight=BOLD, color=th.INK)


def text(value: str, size: int = 18, color: str = th.MUTED, bold: bool = False) -> ft.Text:
    return ft.Text(value, size=size, color=color, weight=BOLD if bold else None)


# --------------------------------------------------------------------------- boutons et cartes
def big_button(label, on_click, icon=None, kind="primary", subtitle=None) -> ft.Container:
    bg, fg, border = _BUTTONS[kind]
    titre = ft.Text(label, size=22, weight=BOLD, color=fg)
    lignes, sous = [titre], None
    if subtitle:
        sous = ft.Text(subtitle, size=16, color=fg)
        lignes.append(sous)
    contenu = []
    if icon:
        contenu.append(ft.Icon(icon, size=32, color=fg))
    contenu.append(ft.Column(lignes, spacing=2, expand=True))
    return ft.Container(
        content=ft.Row(contenu, spacing=16, vertical_alignment=ft.CrossAxisAlignment.CENTER),
        bgcolor=bg,
        border=ft.border.all(2, border) if border else None,
        border_radius=16,
        padding=ft.padding.symmetric(horizontal=20, vertical=16),
        on_click=safe(on_click),
        ink=True,
        data={"title": titre, "subtitle": sous},  # pour modifier le texte sur place
    )


def tile(label: str, icon, on_click, subtitle: str | None = None) -> ft.Container:
    """Grosse vignette carrée (2 par ligne) : icône au-dessus, mot en dessous."""
    lignes = [ft.Icon(icon, size=40, color=th.GREEN),
              ft.Text(label, size=19, weight=BOLD, color=th.INK, text_align=ft.TextAlign.CENTER)]
    if subtitle:
        lignes.append(ft.Text(subtitle, size=15, color=th.MUTED, text_align=ft.TextAlign.CENTER))
    return ft.Container(
        content=ft.Column(lignes, spacing=6, horizontal_alignment=ft.CrossAxisAlignment.CENTER),
        bgcolor=th.WHITE,
        border=ft.border.all(1, th.LINE),
        border_radius=16,
        padding=ft.padding.symmetric(horizontal=8, vertical=18),
        on_click=safe(on_click),
        ink=True,
        expand=True,
    )


def tiles_grid(tiles: list) -> list:
    """Range les vignettes deux par deux."""
    lignes = []
    for i in range(0, len(tiles), 2):
        paire = tiles[i:i + 2]
        if len(paire) == 1:
            paire.append(ft.Container(expand=True))
        lignes.append(ft.Row(paire, spacing=12))
    return lignes


def card(content, on_click=None, bg=th.WHITE, border_color=th.LINE) -> ft.Container:
    return ft.Container(
        content=content,
        bgcolor=bg,
        border=ft.border.all(1, border_color),
        border_radius=16,
        padding=16,
        on_click=safe(on_click),
        ink=on_click is not None,
    )


def chip(label: str, kind: str = "neutral", icon=None) -> ft.Container:
    bg, fg = _CHIPS[kind]
    contenu = []
    if icon:
        contenu.append(ft.Icon(icon, size=20, color=fg))
    contenu.append(ft.Text(label, size=16, weight=BOLD, color=fg))
    return ft.Container(
        content=ft.Row(contenu, spacing=6, tight=True),
        bgcolor=bg,
        border_radius=20,
        padding=ft.padding.symmetric(horizontal=12, vertical=6),
    )


def avatar(nom: str, radius: int = 26) -> ft.CircleAvatar:
    couleur = th.AVATAR_COLORS[sum(map(ord, nom)) % len(th.AVATAR_COLORS)]
    return ft.CircleAvatar(
        content=ft.Text(initials(nom), size=radius * 0.7, weight=BOLD, color=th.WHITE),
        radius=radius,
        bgcolor=couleur,
    )


def number_badge(n: int, size: int = 44) -> ft.Container:
    return ft.Container(
        content=ft.Text(str(n), size=size * 0.5, weight=BOLD, color=th.WHITE),
        width=size, height=size, border_radius=size / 2, bgcolor=th.GREEN_DARK,
        alignment=ft.alignment.center,
    )


def section(numero: int, titre: str, *contenu) -> ft.Column:
    """Bloc numéroté d'un formulaire : « 1  Comment s'appelle… ? » puis le champ."""
    return ft.Column([
        ft.Row([number_badge(numero, 36), ft.Text(titre, size=21, weight=BOLD, color=th.INK, expand=True)],
               spacing=12, vertical_alignment=ft.CrossAxisAlignment.CENTER),
        *contenu,
    ], spacing=10)


def option_card(label: str, selected: bool, on_click) -> ft.Container:
    return ft.Container(
        content=ft.Row([
            ft.Icon(ft.Icons.CHECK_CIRCLE if selected else ft.Icons.RADIO_BUTTON_UNCHECKED,
                    size=32, color=th.GREEN if selected else th.MUTED),
            ft.Text(label, size=22, weight=BOLD if selected else None, color=th.INK, expand=True),
        ], spacing=16),
        bgcolor=th.GREEN_LIGHT if selected else th.WHITE,
        border=ft.border.all(3 if selected else 1, th.GREEN if selected else th.LINE),
        border_radius=16,
        padding=ft.padding.symmetric(horizontal=20, vertical=18),
        on_click=safe(on_click),
        ink=True,
    )


class OptionGroup:
    """Choix unique entre quelques grosses cartes. Se met à jour sur place (rien n'est reconstruit)."""

    def __init__(self, options: list[tuple[str, str]], value: str, on_change=None) -> None:
        self.value = value
        self._on_change = on_change
        self._items = {}
        boites = []
        for cle, libelle in options:
            icone = ft.Icon(size=32)
            titre = ft.Text(libelle, size=22, color=th.INK, expand=True)
            boite = ft.Container(
                content=ft.Row([icone, titre], spacing=16),
                border_radius=16,
                padding=ft.padding.symmetric(horizontal=20, vertical=18),
                on_click=safe(lambda e, k=cle: self.select(k)),
                ink=True,
            )
            self._items[cle] = (boite, icone, titre)
            boites.append(boite)
        self.control = ft.Column(boites, spacing=10)
        self._dessiner()

    def _dessiner(self) -> None:
        for cle, (boite, icone, titre) in self._items.items():
            choisi = cle == self.value
            boite.bgcolor = th.GREEN_LIGHT if choisi else th.WHITE
            boite.border = ft.border.all(3 if choisi else 1, th.GREEN if choisi else th.LINE)
            icone.name = ft.Icons.CHECK_CIRCLE if choisi else ft.Icons.RADIO_BUTTON_UNCHECKED
            icone.color = th.GREEN if choisi else th.MUTED
            titre.weight = BOLD if choisi else None

    def select(self, cle: str) -> None:
        self.value = cle
        self._dessiner()
        self.control.update()
        if self._on_change:
            self._on_change(cle)


# --------------------------------------------------------------------------- champs
def field(label, value="", keyboard=None, hint=None, autofocus=False, words=False,
          multiline=False, on_change=None) -> ft.TextField:
    """Champ de saisie. Pas de on_submit : la touche « OK » du clavier ne fait que fermer le clavier."""
    return ft.TextField(
        label=label,
        value=value or "",
        hint_text=hint,
        text_size=22,
        label_style=ft.TextStyle(size=18),
        keyboard_type=keyboard or (ft.KeyboardType.MULTILINE if multiline else ft.KeyboardType.TEXT),
        capitalization=ft.TextCapitalization.SENTENCES if multiline else
        (ft.TextCapitalization.WORDS if words else ft.TextCapitalization.NONE),
        multiline=multiline,
        min_lines=4 if multiline else None,
        max_lines=10 if multiline else None,
        filled=True,
        bgcolor=th.WHITE,
        border_radius=12,
        border_color=th.LINE,
        focused_border_color=th.GREEN,
        content_padding=ft.padding.all(16),
        autofocus=autofocus,
        on_change=on_change,
    )


def date_button(app, libelle: str, valeur: date, on_change=None) -> ft.Container:
    """Bouton qui affiche une date et ouvre le calendrier ; la date affichée se met à jour sur place."""
    etat = {"d": valeur}
    ref = {}

    def ouvrir(e):
        def choisie(ev):
            if ev.control.value:
                etat["d"] = picked_date(ev.control.value)
                ref["bouton"].data["title"].value = app.t.date(etat["d"])
                app.page.update()
                if on_change:
                    on_change(etat["d"])

        app.page.open(ft.DatePicker(
            value=datetime.combine(etat["d"], time(12)),  # midi : aucun fuseau ne change le jour
            first_date=datetime(2000, 1, 1),
            last_date=datetime(2100, 12, 31),
            on_change=choisie,
        ))

    ref["bouton"] = big_button(app.t.date(valeur), ouvrir, icon=ft.Icons.EVENT, kind="secondary", subtitle=libelle)
    ref["bouton"].data["get"] = lambda: etat["d"]
    return ref["bouton"]


# --------------------------------------------------------------------------- écrans
def base_view(app, route, titre, controls, back=True, on_back=None) -> ft.View:
    """Écran standard : barre verte avec « Retour » (icône + mot), contenu qui défile."""
    leading = None
    if back:
        leading = ft.TextButton(
            text=app.t("back"),
            icon=ft.Icons.ARROW_BACK,
            icon_color=th.WHITE,
            style=ft.ButtonStyle(color=th.WHITE, text_style=ft.TextStyle(size=18, weight=BOLD)),
            on_click=safe(on_back or (lambda e: app.back())),
        )
    appbar = ft.AppBar(
        leading=leading,
        leading_width=130 if back else 0,
        title=ft.Text(titre, size=22, weight=BOLD, color=th.WHITE),
        bgcolor=th.GREEN,
        center_title=False,
        toolbar_height=64,
    )
    return ft.View(
        route=route,
        controls=[ft.Column(controls, spacing=16, scroll=ft.ScrollMode.AUTO, expand=True)],
        appbar=appbar,
        bgcolor=th.BG,
        padding=ft.padding.only(left=20, right=20, top=16, bottom=24),
    )


def error_view(app, route, code) -> ft.View:
    return base_view(app, route, app.t("app_name"), [card(text(app.t(f"err_{code}"), size=20, color=th.INK))])


def hub_view(app, route, titre, items) -> ft.View:
    """Écran-menu : une liste de gros boutons. items = (libellé, sous-titre, icône, action, type)."""
    boutons = [big_button(lib, act, icon=ic, kind=kind, subtitle=sous) for lib, sous, ic, act, kind in items]
    return base_view(app, route, titre, boutons)


def toast(app, message: str, error: bool = False) -> None:
    app.page.open(ft.SnackBar(
        content=ft.Text(message, size=18, color=th.WHITE),
        bgcolor=th.RED if error else th.GREEN_DARK,
        duration=3500,
    ))


# --------------------------------------------------------------------------- fenêtres
# Flet peut « avaler » une fenêtre ouverte juste après la fermeture d'une autre (problèmes connus
# flet-dev/flet n° 1670 et 5684) : on laisse le temps à la première de disparaître.
PAUSE_ENTRE_FENETRES = 0.3
_derniere_fermeture = 0.0


def open_dialog(page, dlg) -> None:
    attente = PAUSE_ENTRE_FENETRES - (time_module.monotonic() - _derniere_fermeture)
    if attente > 0:
        time_module.sleep(attente)
    page.open(dlg)


def close_dialog(page, dlg) -> None:
    global _derniere_fermeture
    page.close(dlg)
    _derniere_fermeture = time_module.monotonic()


_TAILLE_BOUTON = ft.ButtonStyle(text_style=ft.TextStyle(size=18))


def _bouton_principal(label, on_click, danger=False) -> ft.FilledButton:
    return ft.FilledButton(
        text=label, on_click=safe(on_click),
        style=ft.ButtonStyle(bgcolor=th.RED if danger else th.GREEN, color=th.WHITE,
                             text_style=ft.TextStyle(size=18, weight=BOLD)),
    )


def confirm(app, titre, message, on_yes, yes_label, danger=False) -> None:
    page = app.page
    ref = {}

    def oui(e):
        close_dialog(page, ref["dlg"])
        on_yes()

    ref["dlg"] = ft.AlertDialog(
        modal=True,
        title=ft.Text(titre, size=24, weight=BOLD),
        content=ft.Text(message, size=19),
        actions=[
            ft.TextButton(text=app.t("cancel"), on_click=safe(lambda e: close_dialog(page, ref["dlg"])),
                          style=_TAILLE_BOUTON),
            _bouton_principal(yes_label, oui, danger),
        ],
        actions_alignment=ft.MainAxisAlignment.END,
    )
    open_dialog(page, ref["dlg"])


def action_dialog(app, titre: str, actions: list[tuple[str, object, str]], sous_titre: str = "") -> None:
    """Petit menu d'actions sur un élément touché. actions = (libellé, fonction, type de bouton)."""
    page = app.page
    ref = {}

    def lancer(fn):
        def run(e):
            close_dialog(page, ref["dlg"])
            fn()
        return run

    contenu = [text(sous_titre, size=18)] if sous_titre else []
    contenu += [big_button(lib, lancer(fn), kind=kind) for lib, fn, kind in actions]
    ref["dlg"] = ft.AlertDialog(
        modal=True,
        title=ft.Text(titre, size=24, weight=BOLD),
        content=ft.Column(contenu, tight=True, spacing=12),
        actions=[ft.TextButton(text=app.t("cancel"), on_click=safe(lambda e: close_dialog(page, ref["dlg"])),
                               style=_TAILLE_BOUTON)],
        actions_alignment=ft.MainAxisAlignment.END,
        scrollable=True,
    )
    open_dialog(page, ref["dlg"])


def pick_dialog(app, titre: str, choix: list[tuple[str, str]], on_pick, vider: str | None = None) -> None:
    """Liste de choix à toucher (ex. choisir un membre). `vider` ajoute une ligne « libérer »."""
    page = app.page
    ref = {}

    def choisir(cle):
        def run(e):
            close_dialog(page, ref["dlg"])
            on_pick(cle)
        return run

    lignes = [card(ft.Row([avatar(lib, 22), ft.Text(lib, size=21, weight=BOLD, color=th.INK, expand=True)],
                          spacing=12), on_click=choisir(cle)) for cle, lib in choix]
    if vider:
        lignes.append(big_button(vider, choisir(None), kind="danger"))
    if not choix:
        lignes.insert(0, text(app.t("mem_empty"), size=19))
    ref["dlg"] = ft.AlertDialog(
        modal=True,
        title=ft.Text(titre, size=24, weight=BOLD),
        content=ft.Container(ft.Column(lignes, spacing=10, scroll=ft.ScrollMode.AUTO), width=340, height=420),
        actions=[ft.TextButton(text=app.t("cancel"), on_click=safe(lambda e: close_dialog(page, ref["dlg"])),
                               style=_TAILLE_BOUTON)],
        actions_alignment=ft.MainAxisAlignment.END,
    )
    open_dialog(page, ref["dlg"])


def form_dialog(app, titre, champs, on_save, save_label=None, intro=None, refresh=True,
                extra_actions=None, again_label=None, again=None) -> None:
    """Fenêtre de saisie générique.

    champs : liste de dict(key, label, kind, value, hint, options)
        kind : text | number | phone | multiline | choice | date
    on_save(valeurs) : lève ServiceError pour afficher l'erreur dans la fenêtre ; sinon la fenêtre se ferme.
    Les valeurs sont lues au moment du clic : number -> int | None, choice -> clé | None, date -> date.
    """
    t, page = app.t, app.page
    ref = {}
    controles = {}
    blocs = []
    if intro:
        blocs.append(text(intro, size=18, color=th.INK))
    for ch in champs:
        genre = ch.get("kind", "text")
        if genre == "choice":
            ctl = ft.Dropdown(
                label=ch["label"], value=ch.get("value"), text_size=20, border_radius=12, filled=True,
                bgcolor=th.WHITE,
                options=[ft.dropdown.Option(key=cle, text=lib) for cle, lib in ch["options"]],
            )
        elif genre == "date":
            ctl = date_button(app, ch["label"], ch.get("value") or date.today())
        else:
            ctl = field(
                ch["label"], ch.get("value", ""), hint=ch.get("hint"),
                keyboard={"number": ft.KeyboardType.NUMBER, "phone": ft.KeyboardType.PHONE}.get(genre),
                words=genre == "text", multiline=genre == "multiline",
            )
        controles[ch["key"]] = (genre, ctl)
        blocs.append(ctl)
    erreur = text("", size=17, color=th.RED, bold=True)
    blocs.append(erreur)

    def valeurs() -> dict:
        v = {}
        for cle, (genre, ctl) in controles.items():
            if genre == "number":
                v[cle] = parse_int(ctl.value)
            elif genre == "choice":
                v[cle] = ctl.value or None
            elif genre == "date":
                v[cle] = ctl.data["get"]()
            else:
                v[cle] = ctl.value or ""
        return v

    def enregistrer(e, encore=False):
        try:
            on_save(valeurs())
        except ServiceError as ex:
            erreur.value = t(f"err_{ex.code}")
            erreur.update()
            return
        close_dialog(page, ref["dlg"])
        if refresh:
            app.refresh()
        if encore and again:
            again()  # rouvre une fenêtre vide : pratique pour saisir plusieurs membres de suite

    actions = []
    for lib, fn, couleur in (extra_actions or []):
        actions.append(ft.TextButton(
            text=lib, on_click=safe(lambda e, fn=fn: (close_dialog(page, ref["dlg"]), fn())),
            style=ft.ButtonStyle(color=couleur, text_style=ft.TextStyle(size=18)),
        ))
    actions.append(ft.TextButton(text=t("cancel"), on_click=safe(lambda e: close_dialog(page, ref["dlg"])),
                                 style=_TAILLE_BOUTON))
    if again_label and again:
        actions.append(ft.TextButton(text=again_label, on_click=safe(lambda e: enregistrer(e, True)),
                                     style=_TAILLE_BOUTON))
    actions.append(_bouton_principal(save_label or t("save"), enregistrer))
    ref["dlg"] = ft.AlertDialog(
        modal=True,
        title=ft.Text(titre, size=24, weight=BOLD),
        content=ft.Column(blocs, tight=True, spacing=14),
        actions=actions,
        actions_alignment=ft.MainAxisAlignment.END,
        scrollable=True,
    )
    open_dialog(page, ref["dlg"])


AUCUN = "0"  # clé du choix « aucun » : une clé vide est ambiguë dans une liste déroulante


def member_options(app, tid: int, vide: str | None = None) -> list[tuple[str, str]]:
    """Choix « membre » pour les formulaires : (id en texte, nom). `vide` ajoute un choix « aucun »."""
    opts = [(str(m["id"]), m["nom"]) for m in app.svc.lister_membres(tid)]
    return ([(AUCUN, vide)] if vide else []) + opts


def to_int(valeur) -> int | None:
    """Clé d'un choix (texte) -> entier ; vide ou « aucun » -> None."""
    try:
        return int(valeur) or None
    except (TypeError, ValueError):
        return None
