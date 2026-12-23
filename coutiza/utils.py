"""Fonctions utilitaires : dates, montants, téléphones."""
from __future__ import annotations

import calendar
import re
from datetime import date, datetime, timedelta

from .config import CURRENCY, DEFAULT_COUNTRY_CODE

NBSP = "\u00a0"
FREQUENCES = ("weekly", "biweekly", "monthly")


def add_months(d: date, n: int) -> date:
    index = d.month - 1 + n
    year, month = d.year + index // 12, index % 12 + 1
    return date(year, month, min(d.day, calendar.monthrange(year, month)[1]))


def date_seance(debut: date, frequence: str, numero: int) -> date:
    """Date de la réunion n°`numero` (la première a lieu à `debut`)."""
    k = numero - 1
    if frequence == "weekly":
        return debut + timedelta(weeks=k)
    if frequence == "biweekly":
        return debut + timedelta(weeks=2 * k)
    return add_months(debut, k)


def picked_date(valeur: datetime) -> date:
    """Jour réellement choisi dans le calendrier Flet.

    Flet peut renvoyer « minuit, heure locale » exprimé en UTC : à l'est de Greenwich (Cameroun,
    UTC+1) on obtient alors 23 h LA VEILLE (flet-dev/flet, problème n° 6145). Ajouter 12 heures
    retombe sur le bon jour dans tous les cas, sans dépendre du fuseau réglé sur le téléphone.
    """
    return (valeur + timedelta(hours=12)).date()


def format_money(montant: int) -> str:
    return f"{montant:,}".replace(",", NBSP) + NBSP + CURRENCY


def parse_int(texte: str | None) -> int | None:
    """« 5 000 », « 5.000 » ou « 5000 » -> 5000. Renvoie None si aucun chiffre."""
    chiffres = re.sub(r"\D", "", texte or "")
    return int(chiffres) if chiffres else None


def normalize_phone(brut: str | None, indicatif: str = DEFAULT_COUNTRY_CODE) -> str:
    """Numéro au format international sans « + » (ex. 237699123456), prêt pour wa.me."""
    chiffres = re.sub(r"\D", "", brut or "")
    if chiffres.startswith("00"):
        chiffres = chiffres[2:]
    if len(chiffres) == 9:  # numéro national camerounais
        chiffres = indicatif + chiffres
    return chiffres


def initials(nom: str) -> str:
    return "".join(p[0] for p in nom.split()[:2]).upper() or "?"
