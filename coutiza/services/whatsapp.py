"""Lien WhatsApp.

Coutiza ne se « connecte » pas aux groupes WhatsApp (l'API officielle ne le permet pas pour les
groupes existants). À la place, l'application prépare un message clair (voir rapports.py) et ouvre
WhatsApp : il ne reste qu'à choisir le groupe et à envoyer.
"""
from __future__ import annotations

from urllib.parse import quote

from ..utils import normalize_phone


def whatsapp_url(texte: str, telephone: str | None = None) -> str:
    """Lien wa.me : sans numéro, WhatsApp demande à qui envoyer (groupe ou contact)."""
    numero = normalize_phone(telephone) if telephone else ""
    return f"https://wa.me/{numero}?text={quote(texte)}"
