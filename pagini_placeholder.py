from __future__ import annotations

from tkinter import messagebox


def actiune_facturi_nelegata() -> None:
    """Acțiune informativă neutră pentru opțiunea Facturi aflată în dezvoltare."""
    messagebox.showinfo(
        "Facturi",
        "Secțiunea Facturi este neconectată (fără nicio legătură în această etapă).",
    )


def actiune_rapoarte_nelegata() -> None:
    """Acțiune informativă păstrată pentru compatibilitate cu apelurile existente."""
    messagebox.showinfo(
        "Rapoarte",
        "Secțiunea Rapoarte este disponibilă în tab-ul Rapoarte.",
    )