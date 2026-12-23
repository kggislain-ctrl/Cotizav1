"""Point d'entrée de Coutiza."""
import flet as ft

from coutiza.config import db_path
from coutiza.db import Database
from coutiza.services import Services
from coutiza.ui.app import App


def main(page: ft.Page) -> None:
    App(page, Services.creer(Database(db_path()))).start()


if __name__ == "__main__":
    ft.app(target=main)
