from __future__ import annotations

import tkinter as tk
from tkinter import messagebox, ttk

from hms_main import (
    BazaDateHMS,
    EroareDomeniuHMS,
    construieste_text_fisa_pacient,
    listeaza_nume_pacienti_unice,
)


class TabFisaPacient(ttk.Frame):
    """Tab dedicat consultării fișei complete a pacientului (date, programări și consultații)."""

    def __init__(self, parent: tk.Misc, baza: BazaDateHMS) -> None:
        super().__init__(parent, padding=10)
        self.baza = baza
        self._construieste_ui()
        self.reimprospateaza()

    def _construieste_ui(self) -> None:
        # Bara de căutare după nume complet sau componente de nume
        bar = ttk.LabelFrame(self, text="Căutare fișă după nume", padding=10)
        bar.pack(fill="x", pady=(0, 10))
        bar.columnconfigure(1, weight=1)

        self.fisa_nume_complet_var = tk.StringVar()
        self.fisa_nume_familie_var = tk.StringVar()
        self.fisa_prenume_var = tk.StringVar()

        ttk.Label(bar, text="Nume complet:").grid(row=0, column=0, sticky="w", padx=(0, 4), pady=2)
        self.combo_fisa_nume = ttk.Combobox(bar, textvariable=self.fisa_nume_complet_var, width=28)
        self.combo_fisa_nume.grid(row=0, column=1, sticky="ew", padx=(0, 12), pady=2)
        self.combo_fisa_nume.bind("<<ComboboxSelected>>", lambda _e: self.incarca_fisa())

        ttk.Label(bar, text="Sau Nume familie:").grid(
            row=0, column=2, sticky="w", padx=(0, 4), pady=2
        )
        ttk.Entry(bar, textvariable=self.fisa_nume_familie_var, width=18).grid(
            row=0, column=3, sticky="ew", padx=(0, 10), pady=2
        )

        ttk.Label(bar, text="Prenume:").grid(row=0, column=4, sticky="w", padx=(0, 4), pady=2)
        ttk.Entry(bar, textvariable=self.fisa_prenume_var, width=18).grid(
            row=0, column=5, sticky="ew", padx=(0, 10), pady=2
        )

        ttk.Button(bar, text="Încarcă fișa", command=self.incarca_fisa).grid(
            row=0, column=6, padx=(4, 0), pady=2
        )

        # Zona de afișare formatată a fișei medicale
        self.text_fisa = tk.Text(
            self,
            height=22,
            state="disabled",
            wrap="word",
            bg="#FFFFFF",
            fg="#1A202C",
            highlightbackground="#CBD5E1",
            highlightthickness=1,
            relief="flat",
            padx=10,
            pady=8,
        )
        self.text_fisa.tag_configure(
            "titlu_pacient",
            font=("TkDefaultFont", 11, "bold"),
            foreground="#102A43",
        )
        self.text_fisa.tag_configure(
            "antet_sectiune",
            font=("TkDefaultFont", 10, "bold"),
            foreground="#1E3A8A",
        )
        self.text_fisa.pack(fill="both", expand=True)

    def reimprospateaza(self) -> None:
        """Actualizează lista de sugestii cu numele unice ale pacienților."""
        self.combo_fisa_nume["values"] = listeaza_nume_pacienti_unice(self.baza)

    def set_pacient_si_incarca(self, nume_complet: str) -> None:
        """Setează numele complet al pacientului și încarcă imediat fișa acestuia."""
        self.fisa_nume_complet_var.set(nume_complet)
        self.fisa_nume_familie_var.set("")
        self.fisa_prenume_var.set("")
        self.incarca_fisa()

    def _scrie_in_fisa(self, text: str) -> None:
        """Scrie conținutul fișei în widgetul text și aplică tag-urile de evidențiere."""
        self.text_fisa.configure(state="normal")
        self.text_fisa.delete("1.0", "end")
        self.text_fisa.insert("1.0", text)

        for idx, linie in enumerate(text.splitlines(), start=1):
            if linie.startswith("Fișă pacient -"):
                self.text_fisa.tag_add("titlu_pacient", f"{idx}.0", f"{idx}.end")
            elif linie.startswith("Programări (") or linie.startswith(
                "Consultații / Notițe clinice ("
            ):
                self.text_fisa.tag_add("antet_sectiune", f"{idx}.0", f"{idx}.end")

        self.text_fisa.configure(state="disabled")

    def incarca_fisa(self) -> None:
        """Caută pacientul după criteriile introduse și afișează fișa completă."""
        try:
            text_fisa = construieste_text_fisa_pacient(
                self.baza,
                nume_complet=self.fisa_nume_complet_var.get(),
                nume_familie=self.fisa_nume_familie_var.get(),
                nume_prenume=self.fisa_prenume_var.get(),
            )
            self._scrie_in_fisa(text_fisa)
        except EroareDomeniuHMS as exc:
            self._scrie_in_fisa(str(exc))
            messagebox.showerror("Eroare", str(exc))