from __future__ import annotations

from dataclasses import dataclass, field
import json
from pathlib import Path
import tkinter as tk
from tkinter import filedialog, messagebox
from typing import Any

import pytest

from hms_main import BazaDateHMS, NomenclatoareMedicale


@dataclass
class JurnalDialoguri:
    """Colectează mesajele și dialogurile apelate în timpul unui test UI."""

    info: list[tuple[str, str]] = field(default_factory=list)
    warning: list[tuple[str, str]] = field(default_factory=list)
    error: list[tuple[str, str]] = field(default_factory=list)
    save_as_paths: list[str] = field(default_factory=list)
    next_save_as: str = ""


@pytest.fixture
def tk_root() -> tk.Tk:
    """Oferă o rădăcină Tkinter ascunsă pentru instanțierea widget-urilor UI."""
    try:
        root = tk.Tk()
    except tk.TclError as exc:
        pytest.skip(f"Mediul grafic Tkinter nu este disponibil: {exc}")

    root.withdraw()
    root.update_idletasks()
    yield root
    try:
        root.update_idletasks()
        root.destroy()
    except tk.TclError:
        pass


@pytest.fixture
def nomenclatoare_test() -> NomenclatoareMedicale:
    """Încarcă nomenclatoarele medicale din fișierul anexat al proiectului."""
    cale_nom = Path(__file__).resolve().parent.parent / "nomenclatoare_medicale.json"
    with cale_nom.open(encoding="utf-8") as fisier:
        return json.load(fisier)


@pytest.fixture
def baza_hms_test() -> BazaDateHMS:
    """Creează o bază de date HMS izolată în memorie pentru fiecare test."""
    return {
        "pacienti": [
            {
                "id": 1,
                "nume_familie": "Popescu",
                "nume_prenume": "Andrei",
                "nume_mijloc": "Mihai",
                "telefon": "0722111222",
                "data_nasterii": "1990-05-14",
                "gen": "M",
                "data_inregistrare": "2026-01-10",
            },
            {
                "id": 2,
                "nume_familie": "Ionescu",
                "nume_prenume": "Elena",
                "nume_mijloc": "",
                "telefon": "0744333444",
                "data_nasterii": "1985-11-22",
                "gen": "F",
                "data_inregistrare": "2026-02-15",
            },
        ],
        "programari": [],
        "consultatii": [],
    }


@pytest.fixture
def jurnal_dialoguri(monkeypatch: pytest.MonkeyPatch) -> JurnalDialoguri:
    """Înlocuiește messagebox și filedialog pentru a testa fluxurile UI fără blocaje."""
    jurnal = JurnalDialoguri()

    monkeypatch.setattr(
        messagebox,
        "showinfo",
        lambda title, message, **_kw: jurnal.info.append((title, message)),
    )
    monkeypatch.setattr(
        messagebox,
        "showwarning",
        lambda title, message, **_kw: jurnal.warning.append((title, message)),
    )
    monkeypatch.setattr(
        messagebox,
        "showerror",
        lambda title, message, **_kw: jurnal.error.append((title, message)),
    )

    def _fake_asksaveasfilename(**kwargs: Any) -> str:
        jurnal.save_as_paths.append(str(kwargs.get("initialfile", "")))
        return jurnal.next_save_as

    monkeypatch.setattr(filedialog, "asksaveasfilename", _fake_asksaveasfilename)
    return jurnal



