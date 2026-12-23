"""Couleurs et tailles : fort contraste, grosses cibles tactiles, texte lisible."""
import flet as ft

GREEN = "#0F6B4B"
GREEN_DARK = "#0A4D36"
GREEN_LIGHT = "#E2F0E8"
OCHRE_LIGHT = "#FFF3CF"
OCHRE_DARK = "#6B4A00"
RED = "#B3261E"
RED_LIGHT = "#FBE4E2"
INK = "#14211B"
MUTED = "#53625A"
BG = "#F4F6F3"
WHITE = "#FFFFFF"
LINE = "#D3DBD5"
NEUTRAL_LIGHT = "#E6EBE8"

AVATAR_COLORS = ["#0F6B4B", "#8A5A00", "#1F5F8B", "#8E3B6B", "#5B4A9E", "#9C3D2E", "#2E6F6F"]


def apply(page: ft.Page) -> None:
    page.title = "Coutiza"
    page.bgcolor = BG
    page.padding = 0
    page.theme_mode = ft.ThemeMode.LIGHT
    page.theme = ft.Theme(color_scheme_seed=GREEN)
