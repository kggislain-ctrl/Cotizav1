"""Contrôleur de l'application : navigation, langue, partage WhatsApp, gestion des erreurs."""
from __future__ import annotations

import re

import flet as ft

from ..config import DEFAULT_LANG, SUPPORTED_LANGS
from ..errors import log_exception, log_text
from ..guard import set_error_hook
from ..i18n import Translator
from ..services import Services
from ..services.whatsapp import whatsapp_url
from . import theme
from .views import (evenements, amendes, appel, argent, arrieres, bureau, caisse, historique, home, membres,
                    ordre, organisation, prets, pv, rapports, regles, reglages, seance, tontine, wizard)
from .widgets import toast

_TONTINE_ROUTE = re.compile(r"^/tontine/(\d+)(?:/(\w+))?$")
_SOUS_ECRANS = {
    None: tontine.build,
    "membres": membres.build,
    "seance": seance.build,
    "appel": appel.build,
    "ordre": ordre.build,
    "historique": historique.build,
    "argent": argent.build,
    "caisse": caisse.build,
    "amendes": amendes.build,
    "prets": prets.build,
    "aides": evenements.build,
    "arrieres": arrieres.build,
    "rapports": rapports.build,
    "pv": pv.build,
    "organisation": organisation.build,
    "bureau": bureau.build,
    "regles": regles.build,
}


class App:
    def __init__(self, page: ft.Page, services: Services) -> None:
        self.page = page
        self.services = services
        self.svc = services.tontines     # raccourcis utilisés par les écrans
        self.caisse = services.caisse
        self.bureau = services.bureau
        self.db = services.db
        self.t = Translator(self.svc.get_setting("lang", DEFAULT_LANG))
        theme.apply(page)
        page.on_route_change = self._on_route_change
        page.on_view_pop = self._on_view_pop
        page.on_error = lambda e: log_text(f"Erreur Flet : {getattr(e, 'data', e)}")
        set_error_hook(self.report_error)

    # ---------------------------------------------------------------- navigation
    def start(self) -> None:
        self.page.go(self.page.route or "/")

    def go(self, route: str) -> None:
        self.page.go(route)

    def back(self) -> None:
        self._on_view_pop(None)

    def refresh(self) -> None:
        """Reconstruit les écrans (après une modification des données) comme à chaque navigation :
        c'est le mécanisme standard de Flet, le plus fiable."""
        self._on_route_change(None)

    @staticmethod
    def _stack(route: str) -> list[str]:
        """« /tontine/3/seance » -> ['/', '/tontine/3', '/tontine/3/seance'] : le bouton Retour marche partout."""
        if route == "/":
            return ["/"]
        m = _TONTINE_ROUTE.match(route)
        if m and m.group(2):
            return ["/", f"/tontine/{m.group(1)}", route]
        return ["/", route]

    def _make_view(self, route: str) -> ft.View:
        if route == "/nouvelle":
            return wizard.build(self)
        if route == "/reglages":
            return reglages.build(self)
        m = _TONTINE_ROUTE.match(route)
        if m and m.group(2) in _SOUS_ECRANS:
            return _SOUS_ECRANS[m.group(2)](self, int(m.group(1)))
        return home.build(self)

    def _on_route_change(self, e) -> None:
        try:
            vues = [self._make_view(r) for r in self._stack(self.page.route or "/")]
        except Exception as exc:  # noqa: BLE001 : un écran défaillant ne doit pas bloquer l'application
            self.report_error(exc)
            vues = [home.build(self)]
        self.page.views.clear()
        self.page.views.extend(vues)
        self.page.update()

    def _on_view_pop(self, e) -> None:
        if len(self.page.views) > 1:
            self.page.views.pop()
            self.page.go(self.page.views[-1].route)

    # ---------------------------------------------------------------- langue
    def set_lang(self, lang: str) -> None:
        if lang in SUPPORTED_LANGS:
            self.svc.set_setting("lang", lang)
            self.t = Translator(lang)
            self.refresh()

    def recharger_langue(self) -> None:
        self.t = Translator(self.svc.get_setting("lang", DEFAULT_LANG))

    # ---------------------------------------------------------------- erreurs
    def report_error(self, exc: Exception) -> None:
        """Journalise l'erreur et la montre à l'écran sans jamais planter."""
        log_exception(exc)
        try:
            toast(self, f"{self.t('err_inconnue')} ({type(exc).__name__}: {exc})", error=True)
        except Exception:  # noqa: BLE001
            pass

    # ---------------------------------------------------------------- WhatsApp
    def share_whatsapp(self, texte: str, telephone: str | None = None) -> None:
        """Ouvre WhatsApp avec le message prêt ; le texte est aussi copié, au cas où."""
        try:
            self.page.set_clipboard(texte)
        except Exception:  # noqa: BLE001
            pass
        self.page.launch_url(whatsapp_url(texte, telephone))

    def signataire(self, tid: int, *codes: str) -> dict | None:
        return self.bureau.signataire(tid, *codes)
