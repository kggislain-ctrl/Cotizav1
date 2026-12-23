"""Menu « Argent » : caisse, amendes, prêts, aides, arriérés."""
import flet as ft

from ..widgets import error_view, hub_view


def build(app, tid: int) -> ft.View:
    t = app.t
    route = f"/tontine/{tid}/argent"
    if app.svc.get_tontine(tid) is None:
        return error_view(app, route, "introuvable")
    go = lambda sous: (lambda e: app.go(f"/tontine/{tid}/{sous}"))  # noqa: E731
    solde = app.caisse.solde(tid)["solde"]
    amendes = len(app.caisse.lister_creances(tid, "amende", ouvertes=True))
    prets = len(app.caisse.lister_creances(tid, "pret", ouvertes=True))
    arrieres = len(app.svc.arrieres(tid))
    items = [
        (t("m_cash"), t("m_cash_sub", montant=t.money(solde)), ft.Icons.SAVINGS, go("caisse"), "primary"),
        (t("m_fines"), t.plural("m_open", amendes), ft.Icons.GAVEL, go("amendes"), "secondary"),
        (t("m_loans"), t.plural("m_open", prets), ft.Icons.PAYMENTS, go("prets"), "secondary"),
        (t("m_aid"), t("m_aid_sub"), ft.Icons.VOLUNTEER_ACTIVISM, go("aides"), "secondary"),
        (t("m_arrears"), t.plural("m_people", arrieres), ft.Icons.HOURGLASS_BOTTOM, go("arrieres"), "secondary"),
    ]
    return hub_view(app, route, t("tile_money"), items)
