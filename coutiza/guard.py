"""Protection des actions de l'interface (sans dépendance à Flet, donc testable).

- anti double-envoi : une même action déclenchée deux fois en quelques instants
  (double toucher, touche « OK » du clavier + bouton, événement répété) n'est exécutée qu'une fois ;
- erreurs : une exception dans une action n'arrête jamais l'application, elle est journalisée
  et signalée à l'écran.
"""
from __future__ import annotations

import time
from typing import Callable

DEBOUNCE_SECONDS = 0.4
_error_hook: Callable[[Exception], None] | None = None


def set_error_hook(hook: Callable[[Exception], None] | None) -> None:
    global _error_hook
    _error_hook = hook


def safe(handler, debounce: float | None = None):
    """Enveloppe un gestionnaire d'événement (anti double-envoi + capture des erreurs)."""
    if handler is None:
        return None
    dernier = [None]

    def run(e=None):
        delai = DEBOUNCE_SECONDS if debounce is None else debounce
        maintenant = time.monotonic()
        if dernier[0] is not None and maintenant - dernier[0] < delai:
            return None
        dernier[0] = maintenant
        try:
            return handler(e)
        except Exception as exc:  # noqa: BLE001 : on ne veut jamais planter devant l'utilisatrice
            if _error_hook is None:
                raise
            _error_hook(exc)
            return None

    return run
