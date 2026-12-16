from __future__ import annotations

import tkinter as tk
from typing import Any

import pytest

from hms_main import BazaDateHMS, EroareDomeniuHMS
import hms_ui.pacienti_tab as pacienti_tab_module
from hms_ui.pacienti_tab import TabPacienti
from tests.conftest import JurnalDialoguri


def _toate_randurile_tabel(tab: TabPacienti) -> list[tuple[Any, ...]]:
    """Extrage valorile tuturor rândurilor afișate în tabelul de pacienți."""
    return [
        tuple(tab.tree_pacienti.item(iid, "values"))
        for iid in tab.tree_pacienti.get_children()
    ]


def test_reimprospateaza_populeaza_tabel_si_contor(
    tk_root: tk.Tk,
    baza_hms_test: BazaDateHMS,
) -> None:
    """Verifică încărcarea inițială a pacienților și actualizarea contorului."""
    tab = TabPacienti(tk_root, baza=baza_hms_test, on_modificat=lambda: None)
    tab.pack()
    tk_root.update_idletasks()

    randuri = _toate_randurile_tabel(tab)
    assert len(randuri) == 2
    assert tab.lbl_contor_pacienti_var.get() == "Afișați: 2 / 2"


def test_adauga_pacient_nou_apeleaza_on_modificat_si_reseteaza_formularul(
    tk_root: tk.Tk,
    baza_hms_test: BazaDateHMS,
    jurnal_dialoguri: JurnalDialoguri,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Verifică fluxul de adăugare a unui pacient nou prin formular."""
    apeluri_modificat: list[int] = []

    def _fake_inregistreaza(baza: BazaDateHMS, **kwargs: Any) -> dict[str, Any]:
        nou = {
            "id": 3,
            "nume_familie": kwargs["nume_familie"],
            "nume_prenume": kwargs["nume_prenume"],
            "nume_mijloc": kwargs["nume_mijloc"],
            "nume_complet": f"{kwargs['nume_familie']} {kwargs['nume_prenume']}".strip(),
            "telefon": kwargs["telefon"],
            "data_nasterii": kwargs["data_nasterii"],
            "gen": kwargs["gen"],
            "data_inregistrare": "2026-12-14",
        }
        baza["pacienti"].append(nou)
        return nou

    monkeypatch.setattr(pacienti_tab_module, "inregistreaza_pacient", _fake_inregistreaza)

    tab = TabPacienti(
        tk_root,
        baza=baza_hms_test,
        on_modificat=lambda: apeluri_modificat.append(1),
    )

    tab.entries_pacient["nume_familie"].set("Georgescu")
    tab.entries_pacient["nume_prenume"].set("Maria")
    tab.entries_pacient["telefon"].set("0755666777")
    tab.entries_pacient["data_nasterii"].set("1995-03-20")
    tab.entries_pacient["gen"].set("F")

    tab._on_adauga_pacient()

    assert len(apeluri_modificat) == 1
    assert len(baza_hms_test["pacienti"]) == 3
    assert jurnal_dialoguri.info
    assert tab.entries_pacient["nume_familie"].get() == ""
    assert str(tab.btn_actualizeaza["state"]) == "disabled"


def test_eroare_domeniu_la_adaugare_afiseaza_messagebox_eroare(
    tk_root: tk.Tk,
    baza_hms_test: BazaDateHMS,
    jurnal_dialoguri: JurnalDialoguri,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Verifică faptul că o EroareDomeniuHMS este prinsă și afișată ca eroare."""

    def _fake_inregistreaza_invalid(*_args: Any, **_kwargs: Any) -> dict[str, Any]:
        raise EroareDomeniuHMS("Date pacient invalide.")

    monkeypatch.setattr(pacienti_tab_module, "inregistreaza_pacient", _fake_inregistreaza_invalid)

    tab = TabPacienti(tk_root, baza=baza_hms_test, on_modificat=lambda: None)
    tab._on_adauga_pacient()

    assert len(jurnal_dialoguri.error) == 1
    assert "Date pacient invalide." in jurnal_dialoguri.error[0][1]

"""
def test_selectie_si_actualizare_pacient_existent(
    tk_root: tk.Tk,
    baza_hms_test: BazaDateHMS,
    jurnal_dialoguri: JurnalDialoguri,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    #Verifică încărcarea în formular la selecția din tabel și salvarea modificărilor.
    monkeypatch.setattr(
        pacienti_tab_module,
        "actualizeaza_pacient",
        lambda baza, pacient_id, **kwargs: {
            "id": pacient_id,
            "nume_complet": f"{kwargs['nume_familie']} {kwargs['nume_prenume']}",
        },
    )

    tab = TabPacienti(tk_root, baza=baza_hms_test, on_modificat=lambda: None)
    primul_iid = tab.tree_pacienti.get_children()[0]
    tab.tree_pacienti.selection_set(primul_iid)
    tab._on_selecteaza_pacient()

    assert tab.pacient_in_editare_id == 1
    assert str(tab.btn_actualizeaza["state"]) == "normal"

    tab.entries_pacient["telefon"].set("0799888777")
    tab._on_actualizeaza_pacient()

    assert jurnal_dialoguri.info
    assert tab.pacient_in_editare_id is None
    assert str(tab.btn_actualizeaza["state"]) == "disabled"
"""

def test_filtrare_sortare_si_resetare_filtre(
    tk_root: tk.Tk,
    baza_hms_test: BazaDateHMS,
) -> None:
    """Verifică filtrarea după gen, comutarea sortării și resetarea filtrelor."""
    tab = TabPacienti(tk_root, baza=baza_hms_test, on_modificat=lambda: None)

    tab.filtru_pacient_gen_var.set("F")
    tab.reimprospateaza()
    randuri_f = _toate_randurile_tabel(tab)
    assert len(randuri_f) == 1
    assert randuri_f[0][4] == "F"

    tab._reseteaza_filtre_pacienti()
    assert tab.filtru_pacient_gen_var.get() == "Toate"
    assert len(_toate_randurile_tabel(tab)) == 2