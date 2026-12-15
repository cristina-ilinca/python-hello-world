from __future__ import annotations

from pathlib import Path
import tkinter as tk
from tkinter import font as tkfont, messagebox, ttk

from hms_main import (
    BazaDateHMS,
    CONFIG_IMPLICIT,
    CONFIGURATIE_HMS,
    EroareDomeniuHMS,
    FISIER_IMPLICIT,
    NOMENCLATOARE_IMPLICIT,
    NomenclatoareMedicale,
    aplica_configuratie_la_pornire,
    incarca_baza_date,
    incarca_nomenclatoare,
    salveaza_baza_date,
    structura_goala_nomenclatoare,
)
from hms_ui import (
    TabConsultatie,
    TabFisaPacient,
    TabPacienti,
    TabProgramari,
    TabRapoarte,
)
from pagini_placeholder import actiune_facturi_nelegata

# Paletă și repere vizuale comune pentru întreaga interfață grafică
CULOARE_FUNDAL_APP: str = "#F8FAFC"
CULOARE_TEXT_BAZA: str = "#1A202C"
CULOARE_TITLU_PRINC: str = "#102A43"
CULOARE_ACCENT_TITLU: str = "#1E3A8A"
CULOARE_BORDER_SUBTIL: str = "#CBD5E1"
CULOARE_SUPRAFATA_ALBA: str = "#FFFFFF"
CULOARE_ANTET_TABEL: str = "#E2E8F0"
CULOARE_SELECTIE_TABEL: str = "#DBEAFE"
CULOARE_BUTON_START: str = "#DCEBFA"
CULOARE_BUTON_START_ACTIV: str = "#BBD7F5"
CULOARE_BORDER_START: str = "#2B6CB0"


class AplicatieHMS(tk.Tk):
    """Fereastra principală a aplicației grafice Clinica HMS."""

    def __init__(
        self,
        cale_fisier: Path = FISIER_IMPLICIT,
        cale_nomenclatoare: Path = NOMENCLATOARE_IMPLICIT,
        cale_config: Path = CONFIG_IMPLICIT,
    ) -> None:
        super().__init__()
        self.cale_fisier: Path = cale_fisier
        self.cale_nomenclatoare: Path = cale_nomenclatoare
        self.cale_config: Path = cale_config

        aplica_configuratie_la_pornire(
            self.cale_config,
            on_avertisment=lambda msg: messagebox.showwarning("Atenție configurare", msg),
        )
        self.nume_clinica: str = str(CONFIGURATIE_HMS["clinica"]["nume"])

        self.title(f"{self.nume_clinica} — Interfață Grafică")
        self.geometry("1160x760")
        self.minsize(1000, 660)
        self.configure(bg=CULOARE_FUNDAL_APP)

        self.baza: BazaDateHMS = incarca_baza_date(
            self.cale_fisier,
            on_avertisment=lambda msg: messagebox.showwarning("Atenție bază date", msg),
        )
        self.nomenclatoare: NomenclatoareMedicale = self._incarca_nomenclatoare_sigur()

        self.protocol("WM_DELETE_WINDOW", self._on_inchidere_aplicatie)

        self._construieste_ui()
        self.actualizeaza_tot()

    def _incarca_nomenclatoare_sigur(self) -> NomenclatoareMedicale:
        """Încarcă nomenclatoarele medicale și revine la o structură goală dacă fișierul lipsește/e invalid."""
        try:
            return incarca_nomenclatoare(self.cale_nomenclatoare)
        except EroareDomeniuHMS as exc:
            messagebox.showwarning("Atenție nomenclatoare", str(exc))
            return structura_goala_nomenclatoare()

    def _on_inchidere_aplicatie(self) -> None:
        """Cere confirmarea utilizatorului, salvează baza de date JSON și închide aplicația."""
        confirma = messagebox.askyesno(
            "Confirmare ieșire",
            "Ești sigur că vrei să închizi aplicația?",
        )
        if not confirma:
            return

        try:
            salveaza_baza_date(self.baza, self.cale_fisier)
        except EroareDomeniuHMS as exc:
            messagebox.showwarning("Atenție la salvare", str(exc))

        self.destroy()

    def _construieste_meniu(self) -> None:
        """Configurează bara de meniu superioară cu scurtături către modulele aplicației."""
        menubar = tk.Menu(self)

        meniu_aplicatie = tk.Menu(menubar, tearoff=0)
        meniu_aplicatie.add_command(
            label="Închide aplicația",
            command=self._on_inchidere_aplicatie,
        )
        menubar.add_cascade(label="Aplicație", menu=meniu_aplicatie)

        meniu_pacienti = tk.Menu(menubar, tearoff=0)
        meniu_pacienti.add_command(
            label="Înregistrare / Editare",
            command=lambda: self.notebook.select(self.tab_pacienti),
        )
        meniu_pacienti.add_command(
            label="Vezi fișă pacient",
            command=lambda: self.notebook.select(self.tab_fisa),
        )
        menubar.add_cascade(label="Pacienți", menu=meniu_pacienti)

        meniu_programari = tk.Menu(menubar, tearoff=0)
        meniu_programari.add_command(
            label="Programare",
            command=lambda: self.notebook.select(self.tab_programari),
        )
        menubar.add_cascade(label="Programări", menu=meniu_programari)

        meniu_consultatie = tk.Menu(menubar, tearoff=0)
        meniu_consultatie.add_command(
            label="Deschide consultație",
            command=lambda: self.notebook.select(self.tab_consultatie),
        )
        menubar.add_cascade(label="Consultație", menu=meniu_consultatie)

        meniu_rapoarte = tk.Menu(menubar, tearoff=0)
        meniu_rapoarte.add_command(
            label="Vezi rapoarte",
            command=lambda: self.notebook.select(self.tab_rapoarte),
        )
        meniu_rapoarte.add_command(
            label="Facturi (în curând)",
            command=actiune_facturi_nelegata,
        )
        menubar.add_cascade(label="Rapoarte", menu=meniu_rapoarte)

        self.config(menu=menubar)

    def _aplica_design_sistem(self) -> None:
        """Aplică tema și stilurile TTK comune pentru toate taburile și controalele."""
        stil = ttk.Style(self)
        if "clam" in stil.theme_names():
            stil.theme_use("clam")

        font_baza = tkfont.nametofont("TkDefaultFont")
        familie = font_baza.cget("family")
        marime_baza = abs(int(font_baza.cget("size"))) or 10

        stil.configure(
            ".",
            font=(familie, marime_baza),
            background=CULOARE_FUNDAL_APP,
            foreground=CULOARE_TEXT_BAZA,
        )
        stil.configure("TFrame", background=CULOARE_FUNDAL_APP)
        stil.configure("TLabel", background=CULOARE_FUNDAL_APP, foreground=CULOARE_TEXT_BAZA)
        stil.configure(
            "TitluSectiune.TLabel",
            background=CULOARE_FUNDAL_APP,
            foreground=CULOARE_ACCENT_TITLU,
            font=(familie, marime_baza, "bold"),
        )
        stil.configure(
            "TLabelframe",
            background=CULOARE_FUNDAL_APP,
            bordercolor=CULOARE_BORDER_SUBTIL,
        )
        stil.configure(
            "TLabelframe.Label",
            background=CULOARE_FUNDAL_APP,
            foreground=CULOARE_ACCENT_TITLU,
            font=(familie, marime_baza, "bold"),
        )
        stil.configure(
            "TNotebook",
            background=CULOARE_FUNDAL_APP,
            bordercolor=CULOARE_BORDER_SUBTIL,
        )
        stil.configure(
            "TNotebook.Tab",
            font=(familie, marime_baza + 1, "bold"),
            padding=(14, 6),
        )
        stil.configure(
            "TButton",
            padding=(8, 4),
        )
        stil.configure(
            "Treeview",
            rowheight=24,
            fieldbackground=CULOARE_SUPRAFATA_ALBA,
            background=CULOARE_SUPRAFATA_ALBA,
            foreground=CULOARE_TEXT_BAZA,
            bordercolor=CULOARE_BORDER_SUBTIL,
        )
        stil.configure(
            "Treeview.Heading",
            font=(familie, marime_baza, "bold"),
            background=CULOARE_ANTET_TABEL,
            foreground=CULOARE_TITLU_PRINC,
            padding=(6, 4),
        )
        stil.map(
            "Treeview",
            background=[("selected", CULOARE_SELECTIE_TABEL)],
            foreground=[("selected", CULOARE_TITLU_PRINC)],
        )

    def _construieste_ui(self) -> None:
        """Construiește meniul, aplică stilul comun și inițializează toate taburile aplicației."""
        self._construieste_meniu()
        self._aplica_design_sistem()

        self.notebook = ttk.Notebook(self)
        self.notebook.pack(fill="both", expand=True, padx=10, pady=10)

        self.tab_start = ttk.Frame(self.notebook, padding=16)
        self.tab_pacienti = TabPacienti(
            self.notebook, self.baza, on_modificat=self._salveaza_si_reimprospateaza
        )
        self.tab_programari = TabProgramari(
            self.notebook,
            self.baza,
            on_modificat=self._salveaza_si_reimprospateaza,
            on_deschide_consultatie=self._deschide_consultatie_pentru_programare,
        )
        self.tab_fisa = TabFisaPacient(self.notebook, self.baza)
        self.tab_consultatie = TabConsultatie(
            self.notebook,
            self.baza,
            self.nomenclatoare,
            on_modificat=self._salveaza_si_reimprospateaza,
            on_deschide_fisa=self._deschide_fisa_pentru_pacient,
        )
        self.tab_rapoarte = TabRapoarte(self.notebook, self.baza)

        self.notebook.add(self.tab_start, text="Acasă")
        self.notebook.add(self.tab_pacienti, text="Pacienți")
        self.notebook.add(self.tab_programari, text="Programări")
        self.notebook.add(self.tab_fisa, text="Fișă pacient")
        self.notebook.add(self.tab_consultatie, text="Consultație")
        self.notebook.add(self.tab_rapoarte, text="Rapoarte")

        self._construieste_pagina_start()
        self.notebook.select(self.tab_start)

    def _deschide_consultatie_pentru_programare(self, programare_id: int) -> None:
        """Navighează la tabul Consultație și selectează programarea indicată."""
        self.notebook.select(self.tab_consultatie)
        self.tab_consultatie.selecteaza_programare_dupa_id(programare_id)

    def _deschide_fisa_pentru_pacient(self, nume_complet: str) -> None:
        """Navighează la tabul Fișă pacient și încarcă fișa pacientului selectat."""
        self.notebook.select(self.tab_fisa)
        self.tab_fisa.set_pacient_si_incarca(nume_complet)

    def _salveaza_si_reimprospateaza(self) -> None:
        """Salvează datele pe disc și reîmprospătează toate taburile dependente."""
        salveaza_baza_date(self.baza, self.cale_fisier)
        self.actualizeaza_tot()

    def actualizeaza_tot(self) -> None:
        """Reîncarcă datele afișate în toate taburile active."""
        self.tab_pacienti.reimprospateaza()
        self.tab_programari.reimprospateaza()
        self.tab_fisa.reimprospateaza()
        self.tab_consultatie.reimprospateaza()
        self.tab_rapoarte.reimprospateaza()

    def _construieste_pagina_start(self) -> None:
        """Construiește ecranul de start cu acces rapid către modulele principale."""
        self.tab_start.columnconfigure(0, weight=1)
        self.tab_start.rowconfigure(0, weight=1)

        panou_central = ttk.Frame(self.tab_start, padding=24)
        panou_central.grid(row=0, column=0)

        ttk.Label(
            panou_central,
            text=self.nume_clinica,
            font=("TkDefaultFont", 16, "bold"),
            foreground=CULOARE_TITLU_PRINC,
        ).grid(row=0, column=0, columnspan=2, pady=(0, 16))

        latura_patrat = 140
        font_buton = ("TkDefaultFont", 13, "bold")

        butoane_start: list[tuple[str, object, int, int]] = [
            ("Pacienți", lambda: self.notebook.select(self.tab_pacienti), 1, 0),
            ("Programări", lambda: self.notebook.select(self.tab_programari), 1, 1),
            ("Consultații", lambda: self.notebook.select(self.tab_consultatie), 2, 0),
            ("Rapoarte", lambda: self.notebook.select(self.tab_rapoarte), 2, 1),
        ]

        for text_buton, comanda, rand, col in butoane_start:
            cadru_patrat = tk.Frame(
                panou_central,
                width=latura_patrat,
                height=latura_patrat,
                bg=CULOARE_BUTON_START,
                highlightbackground=CULOARE_BORDER_START,
                highlightthickness=1,
                bd=0,
            )
            cadru_patrat.grid(row=rand, column=col, padx=6, pady=6)
            cadru_patrat.grid_propagate(False)
            cadru_patrat.pack_propagate(False)

            btn = tk.Button(
                cadru_patrat,
                text=text_buton,
                command=comanda,
                font=font_buton,
                bg=CULOARE_BUTON_START,
                fg=CULOARE_TITLU_PRINC,
                activebackground=CULOARE_BUTON_START_ACTIV,
                activeforeground=CULOARE_TITLU_PRINC,
                bd=1,
                relief="groove",
                cursor="hand2",
            )
            btn.pack(fill="both", expand=True)


if __name__ == "__main__":
    app = AplicatieHMS()
    app.mainloop()