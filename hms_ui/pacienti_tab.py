from __future__ import annotations

from typing import Callable
import tkinter as tk
from tkinter import messagebox, ttk

from hms_main import (
    BazaDateHMS,
    EroareDomeniuHMS,
    FILTRE_DATA_INREGISTRARE,
    actualizeaza_pacient,
    filtreaza_si_sorteaza_pacienti,
    gaseste_pacient_dupa_id,
    inregistreaza_pacient,
)
from hms_ui.selector_programare_dialog import DialogSelectieDataNasterii


class TabPacienti(ttk.Frame):
    """Tab dedicat înregistrării, editării, filtrării și sortării pacienților clinicii."""

    def __init__(
        self,
        parent: tk.Misc,
        baza: BazaDateHMS,
        on_modificat: Callable[[], None],
    ) -> None:
        super().__init__(parent, padding=10)
        self.baza = baza
        self.on_modificat = on_modificat
        self.pacient_in_editare_id: int | None = None

        self._construieste_ui()
        self.reimprospateaza()

    def _construieste_ui(self) -> None:
        # Secțiunea 1: Formular adăugare / actualizare pacient
        form = ttk.LabelFrame(self, text="Înregistrare / Editare pacient", padding=10)
        form.pack(fill="x", pady=(0, 8))
        form.columnconfigure(1, weight=1)
        form.columnconfigure(3, weight=1)

        self.entries_pacient: dict[str, tk.StringVar] = {
            "nume_familie": tk.StringVar(),
            "nume_prenume": tk.StringVar(),
            "nume_mijloc": tk.StringVar(),
            "telefon": tk.StringVar(),
            "data_nasterii": tk.StringVar(),
            "gen": tk.StringVar(value="M"),
        }

        campuri_text: list[tuple[str, str, int, int]] = [
            ("Nume familie:", "nume_familie", 0, 0),
            ("Prenume:", "nume_prenume", 0, 2),
            ("Nume mijloc:", "nume_mijloc", 1, 0),
            ("Telefon:", "telefon", 1, 2),
        ]

        for eticheta, cheie, rand, col in campuri_text:
            ttk.Label(form, text=eticheta).grid(row=rand, column=col, sticky="w", padx=4, pady=4)
            entry = ttk.Entry(form, textvariable=self.entries_pacient[cheie], width=24)
            entry.grid(row=rand, column=col + 1, sticky="ew", padx=4, pady=4)
            if cheie == "nume_familie":
                self.entry_nume_familie = entry

        # Câmpul Data nașterii cu intrare directă și buton de calendar în același stil unificat
        ttk.Label(form, text="Data nașterii (AAAA-LL-ZZ):").grid(
            row=2, column=0, sticky="w", padx=4, pady=4
        )
        cadru_data_nastere = ttk.Frame(form)
        cadru_data_nastere.grid(row=2, column=1, sticky="ew", padx=4, pady=4)
        cadru_data_nastere.columnconfigure(0, weight=1)

        self.entry_data_nasterii = ttk.Entry(
            cadru_data_nastere,
            textvariable=self.entries_pacient["data_nasterii"],
            width=16,
        )
        self.entry_data_nasterii.grid(row=0, column=0, sticky="ew", padx=(0, 6))

        ttk.Button(
            cadru_data_nastere,
            text="Calendar...",
            command=self._deschide_calendar_data_nasterii,
        ).grid(row=0, column=1, sticky="e")

        ttk.Label(form, text="Gen:").grid(row=2, column=2, sticky="w", padx=4, pady=4)
        combo_gen = ttk.Combobox(
            form,
            textvariable=self.entries_pacient["gen"],
            values=["M", "F", "Alt"],
            state="readonly",
            width=21,
        )
        combo_gen.grid(row=2, column=3, sticky="ew", padx=4, pady=4)

        self.lbl_mod_editare_var = tk.StringVar(value="Mod: Pacient nou")
        ttk.Label(
            form,
            textvariable=self.lbl_mod_editare_var,
            font=("TkDefaultFont", 9, "bold"),
            foreground="#1E3A8A",
        ).grid(row=3, column=0, columnspan=2, sticky="w", padx=4, pady=6)

        butoane_form = ttk.Frame(form)
        butoane_form.grid(row=3, column=2, columnspan=2, sticky="e", padx=4, pady=6)

        ttk.Button(butoane_form, text="Golește formular", command=self._goleste_formular).pack(
            side="left", padx=(0, 6)
        )
        self.btn_actualizeaza = ttk.Button(
            butoane_form,
            text="Salvează modificările",
            command=self._on_actualizeaza_pacient,
            state="disabled",
        )
        self.btn_actualizeaza.pack(side="left", padx=(0, 6))
        ttk.Button(butoane_form, text="Adaugă pacient nou", command=self._on_adauga_pacient).pack(
            side="left"
        )

        # Secțiunea 2: Filtrare și sortare
        filtru_pacienti_frame = ttk.LabelFrame(
            self, text="Filtrare și sortare pacienți", padding=8
        )
        filtru_pacienti_frame.pack(fill="x", pady=(0, 8))

        self.filtru_pacient_gen_var = tk.StringVar(value="Toate")
        self.filtru_pacient_data_reg_var = tk.StringVar(value="Toate")
        self.sort_pacient_camp_var = tk.StringVar(value="Nume")
        self.sort_pacient_desc_var = tk.BooleanVar(value=False)
        self.lbl_contor_pacienti_var = tk.StringVar(value="Afișați: 0 / 0")

        self._pacienti_sort_label_to_key: dict[str, str] = {
            "Nume": "nume",
            "Gen": "gen",
            "Data nașterii": "data_nasterii",
            "Data înregistrării": "data_inregistrare",
        }
        self._pacienti_sort_key_to_label: dict[str, str] = {
            v: k for k, v in self._pacienti_sort_label_to_key.items()
        }

        ttk.Label(filtru_pacienti_frame, text="Gen:").pack(side="left", padx=(0, 4))
        combo_f_gen = ttk.Combobox(
            filtru_pacienti_frame,
            textvariable=self.filtru_pacient_gen_var,
            values=["Toate", "M", "F", "Alt"],
            state="readonly",
            width=10,
        )
        combo_f_gen.pack(side="left", padx=(0, 12))
        combo_f_gen.bind("<<ComboboxSelected>>", lambda _e: self.reimprospateaza())

        ttk.Label(filtru_pacienti_frame, text="Data înregistrării:").pack(side="left", padx=(0, 4))
        combo_f_data_reg = ttk.Combobox(
            filtru_pacienti_frame,
            textvariable=self.filtru_pacient_data_reg_var,
            values=list(FILTRE_DATA_INREGISTRARE),
            state="readonly",
            width=16,
        )
        combo_f_data_reg.pack(side="left", padx=(0, 12))
        combo_f_data_reg.bind("<<ComboboxSelected>>", lambda _e: self.reimprospateaza())

        ttk.Label(filtru_pacienti_frame, text="Sortează după:").pack(side="left", padx=(0, 4))
        combo_s_pac = ttk.Combobox(
            filtru_pacienti_frame,
            textvariable=self.sort_pacient_camp_var,
            values=list(self._pacienti_sort_label_to_key.keys()),
            state="readonly",
            width=18,
        )
        combo_s_pac.pack(side="left", padx=(0, 6))
        combo_s_pac.bind("<<ComboboxSelected>>", lambda _e: self.reimprospateaza())

        ttk.Checkbutton(
            filtru_pacienti_frame,
            text="Descrescător",
            variable=self.sort_pacient_desc_var,
            command=self.reimprospateaza,
        ).pack(side="left", padx=(0, 10))

        ttk.Button(
            filtru_pacienti_frame,
            text="Resetează",
            command=self._reseteaza_filtre_pacienti,
        ).pack(side="left", padx=(0, 12))

        ttk.Label(
            filtru_pacienti_frame,
            textvariable=self.lbl_contor_pacienti_var,
            font=("TkDefaultFont", 9, "bold"),
            foreground="#1E3A8A",
        ).pack(side="right")

        # Secțiunea 3: Tabel pacienți
        tabel_frame = ttk.LabelFrame(
            self,
            text="Pacienți înregistrați (selectează un rând pentru a edita)",
            padding=10,
        )
        tabel_frame.pack(fill="both", expand=True)

        coloane = ("id", "nume_complet", "telefon", "data_nasterii", "gen", "data_inregistrare")
        self.tree_pacienti = ttk.Treeview(tabel_frame, columns=coloane, show="headings", height=10)
        self._antete_pacienti: dict[str, str] = {
            "id": "ID",
            "nume_complet": "Nume complet",
            "telefon": "Telefon",
            "data_nasterii": "Data nașterii",
            "gen": "Gen",
            "data_inregistrare": "Data înregistrării",
        }
        latimi = {
            "id": 70,
            "nume_complet": 250,
            "telefon": 135,
            "data_nasterii": 135,
            "gen": 85,
            "data_inregistrare": 165,
        }
        for col in coloane:
            self.tree_pacienti.heading(col, text=self._antete_pacienti[col])
            self.tree_pacienti.column(col, width=latimi[col], anchor="w")

        for col_tree, cheie_s in [
            ("nume_complet", "nume"),
            ("gen", "gen"),
            ("data_nasterii", "data_nasterii"),
            ("data_inregistrare", "data_inregistrare"),
        ]:
            self.tree_pacienti.heading(
                col_tree,
                command=lambda k=cheie_s: self._comuta_sortare_pacienti(k),
            )

        self.tree_pacienti.bind("<<TreeviewSelect>>", self._on_selecteaza_pacient)
        self.tree_pacienti.pack(fill="both", expand=True)

    def _deschide_calendar_data_nasterii(self) -> None:
        """Deschide dialogul unificat de calendar în modul 'data_nasterii'."""
        dialog = DialogSelectieDataNasterii(
            self,
            valoare_initiala=self.entries_pacient["data_nasterii"].get(),
        )
        self.wait_window(dialog)
        if dialog.rezultat:
            self.entries_pacient["data_nasterii"].set(dialog.rezultat)

    def _goleste_formular(self) -> None:
        """Resetează formularul la modul de adăugare a unui pacient nou."""
        self.pacient_in_editare_id = None
        for var in self.entries_pacient.values():
            var.set("")
        self.entries_pacient["gen"].set("M")
        self.lbl_mod_editare_var.set("Mod: Pacient nou")
        self.btn_actualizeaza.configure(state="disabled")

    def _on_selecteaza_pacient(self, _event: object = None) -> None:
        """Încarcă în formular datele pacientului selectat din tabel pentru editare."""
        selectie = self.tree_pacienti.selection()
        if not selectie:
            return
        valori = self.tree_pacienti.item(selectie[0], "values")
        if not valori:
            return
        try:
            pacient = gaseste_pacient_dupa_id(self.baza, int(valori[0]))
        except EroareDomeniuHMS:
            return

        self.pacient_in_editare_id = pacient["id"]
        self.entries_pacient["nume_familie"].set(pacient["nume_familie"])
        self.entries_pacient["nume_prenume"].set(pacient["nume_prenume"])
        self.entries_pacient["nume_mijloc"].set(pacient["nume_mijloc"])
        self.entries_pacient["telefon"].set(pacient["telefon"])
        self.entries_pacient["data_nasterii"].set(pacient["data_nasterii"])
        self.entries_pacient["gen"].set(pacient["gen"])
        self.lbl_mod_editare_var.set(f"Mod: Editare pacient #{pacient['id']}")
        self.btn_actualizeaza.configure(state="normal")

    def _comuta_sortare_pacienti(self, cheie_sortare: str) -> None:
        """Schimbă câmpul sau direcția de sortare la click pe antetul coloanei."""
        eticheta = self._pacienti_sort_key_to_label[cheie_sortare]
        if self.sort_pacient_camp_var.get() == eticheta:
            self.sort_pacient_desc_var.set(not self.sort_pacient_desc_var.get())
        else:
            self.sort_pacient_camp_var.set(eticheta)
            self.sort_pacient_desc_var.set(False)
        self.reimprospateaza()

    def _reseteaza_filtre_pacienti(self) -> None:
        """Reinițializează filtrele și sortarea listei de pacienți."""
        self.filtru_pacient_gen_var.set("Toate")
        self.filtru_pacient_data_reg_var.set("Toate")
        self.sort_pacient_camp_var.set("Nume")
        self.sort_pacient_desc_var.set(False)
        self.reimprospateaza()

    def _actualizeaza_antete_pacienti(self, cheie_activa: str, desc: bool) -> None:
        """Afișează săgeata de sortare activă pe coloana curentă."""
        sageata = " ▼" if desc else " ▲"
        coloana_activa_map = {
            "nume": "nume_complet",
            "gen": "gen",
            "data_nasterii": "data_nasterii",
            "data_inregistrare": "data_inregistrare",
        }
        col_activa = coloana_activa_map.get(cheie_activa, "")
        for col, text_baza in self._antete_pacienti.items():
            sufix = sageata if col == col_activa else ""
            self.tree_pacienti.heading(col, text=f"{text_baza}{sufix}")

    def _on_adauga_pacient(self) -> None:
        """Validează și adaugă un pacient nou în baza de date."""
        try:
            pacient = inregistreaza_pacient(
                self.baza,
                nume_familie=self.entries_pacient["nume_familie"].get(),
                nume_prenume=self.entries_pacient["nume_prenume"].get(),
                nume_mijloc=self.entries_pacient["nume_mijloc"].get(),
                telefon=self.entries_pacient["telefon"].get(),
                data_nasterii=self.entries_pacient["data_nasterii"].get(),
                gen=self.entries_pacient["gen"].get(),
            )
            self._goleste_formular()
            self.on_modificat()
            messagebox.showinfo(
                "Succes",
                f"Pacientul '{pacient['nume_complet']}' a fost adăugat (ID #{pacient['id']}).",
            )
        except (EroareDomeniuHMS, OSError) as exc:
            messagebox.showerror("Eroare", str(exc))

    def _on_actualizeaza_pacient(self) -> None:
        """Validează și salvează modificările pacientului aflat în editare."""
        if self.pacient_in_editare_id is None:
            messagebox.showwarning("Atenție", "Selectează un pacient din tabel pentru a-l modifica.")
            return
        try:
            pacient = actualizeaza_pacient(
                self.baza,
                pacient_id=self.pacient_in_editare_id,
                nume_familie=self.entries_pacient["nume_familie"].get(),
                nume_prenume=self.entries_pacient["nume_prenume"].get(),
                nume_mijloc=self.entries_pacient["nume_mijloc"].get(),
                telefon=self.entries_pacient["telefon"].get(),
                data_nasterii=self.entries_pacient["data_nasterii"].get(),
                gen=self.entries_pacient["gen"].get(),
            )
            self._goleste_formular()
            self.on_modificat()
            messagebox.showinfo(
                "Succes",
                f"Datele pacientului '{pacient['nume_complet']}' (ID #{pacient['id']}) au fost actualizate.",
            )
        except (EroareDomeniuHMS, OSError) as exc:
            messagebox.showerror("Eroare", str(exc))

    def reimprospateaza(self) -> None:
        """Reîncarcă rândurile din tabelul de pacienți pe baza filtrelor și sortării curente."""
        for rand in self.tree_pacienti.get_children():
            self.tree_pacienti.delete(rand)

        cheie_sort = self._pacienti_sort_label_to_key.get(
            self.sort_pacient_camp_var.get(), "nume"
        )
        ordine_desc = self.sort_pacient_desc_var.get()

        lista = filtreaza_si_sorteaza_pacienti(
            self.baza,
            gen=self.filtru_pacient_gen_var.get(),
            filtru_data_inregistrare=self.filtru_pacient_data_reg_var.get(),
            sorteaza_dupa=cheie_sort,
            ordine_desc=ordine_desc,
        )

        self._actualizeaza_antete_pacienti(cheie_sort, ordine_desc)
        total_pacienti = len(self.baza.get("pacienti", []))
        self.lbl_contor_pacienti_var.set(f"Afișați: {len(lista)} / {total_pacienti}")

        for p in lista:
            self.tree_pacienti.insert(
                "",
                "end",
                values=(
                    p["id"],
                    p["nume_complet"],
                    p["telefon"],
                    p["data_nasterii"],
                    p["gen"],
                    p.get("data_inregistrare", ""),
                ),
            )