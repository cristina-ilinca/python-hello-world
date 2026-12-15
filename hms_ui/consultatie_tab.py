from __future__ import annotations

from pathlib import Path
from typing import Callable
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from hms_main import (
    BazaDateHMS,
    EroareDomeniuHMS,
    INTERVALE_PROGRAMARI,
    MedicamentPrescris,
    NomenclatoareMedicale,
    SECTII_DISPONIBILE,
    construieste_rezumat_consultatie,
    filtreaza_diagnostice_nomenclator,
    gaseste_pacient_dupa_id,
    gaseste_programare_dupa_id,
    listeaza_programari_ordonate,
    normalizeaza_pacient_prezentare,
    obtine_consultatie_dupa_programare,
    salveaza_consultatie_cu_nomenclator,
)
from hms_pdf import genereaza_pdf_consultatie


class TabConsultatie(ttk.Frame):
    """Tab dedicat desfășurării consultației, selectării din nomenclator și exportului PDF."""

    def __init__(
        self,
        parent: tk.Misc,
        baza: BazaDateHMS,
        nomenclatoare: NomenclatoareMedicale,
        on_modificat: Callable[[], None],
        on_deschide_fisa: Callable[[str], None],
    ) -> None:
        super().__init__(parent, padding=10)
        self.baza = baza
        self.nomenclatoare = nomenclatoare
        self.on_modificat = on_modificat
        self.on_deschide_fisa = on_deschide_fisa

        self._construieste_ui()
        self.reimprospateaza()

    def _construieste_ui(self) -> None:
        # Secțiunea 1: Selecția programării active și filtrele rapide
        bara_selectie = ttk.LabelFrame(self, text="Programare activă în cabinet", padding=8)
        bara_selectie.pack(fill="x", pady=(0, 6))
        bara_selectie.columnconfigure(1, weight=1)

        self.consultatie_prog_map: dict[str, int] = {}
        self.consultatie_selectie_var = tk.StringVar()
        self.consultatie_sectie_var = tk.StringVar(value="Toate")
        self.consultatie_interval_var = tk.StringVar(value="Toate")
        self.consultatie_include_finalizate_var = tk.BooleanVar(value=True)

        filtre_stanga = ttk.Frame(bara_selectie)
        filtre_stanga.grid(row=0, column=0, sticky="w", padx=(0, 12))

        rand_sectie = ttk.Frame(filtre_stanga)
        rand_sectie.pack(fill="x", pady=(0, 4))
        ttk.Label(rand_sectie, text="Secție:", width=9, anchor="w").pack(side="left")
        combo_c_sectie = ttk.Combobox(
            rand_sectie,
            textvariable=self.consultatie_sectie_var,
            values=["Toate", *SECTII_DISPONIBILE],
            state="readonly",
            width=22,
        )
        combo_c_sectie.pack(side="left")
        combo_c_sectie.bind("<<ComboboxSelected>>", lambda _e: self.reimprospateaza())

        rand_perioada = ttk.Frame(filtre_stanga)
        rand_perioada.pack(fill="x")
        ttk.Label(rand_perioada, text="Perioadă:", width=9, anchor="w").pack(side="left")
        combo_c_interval = ttk.Combobox(
            rand_perioada,
            textvariable=self.consultatie_interval_var,
            values=list(INTERVALE_PROGRAMARI),
            state="readonly",
            width=22,
        )
        combo_c_interval.pack(side="left")
        combo_c_interval.bind("<<ComboboxSelected>>", lambda _e: self.reimprospateaza())

        centru_prog = ttk.Frame(bara_selectie)
        centru_prog.grid(row=0, column=1, sticky="ew", padx=(0, 10))
        centru_prog.columnconfigure(1, weight=1)

        ttk.Label(centru_prog, text="Programare:").grid(
            row=0, column=0, sticky="w", padx=(0, 6), pady=(0, 4)
        )
        self.combo_consultatie_prog = ttk.Combobox(
            centru_prog,
            textvariable=self.consultatie_selectie_var,
            state="readonly",
            width=64,
        )
        self.combo_consultatie_prog.grid(row=0, column=1, sticky="ew", pady=(0, 4))
        self.combo_consultatie_prog.bind(
            "<<ComboboxSelected>>", lambda _e: self._on_selecteaza_programare_consultatie()
        )

        ttk.Checkbutton(
            centru_prog,
            text="Include Finalizate",
            variable=self.consultatie_include_finalizate_var,
            command=self.reimprospateaza,
        ).grid(row=1, column=1, sticky="w")

        ttk.Button(
            bara_selectie,
            text="Deschide fișa completă",
            command=self._deschide_fisa_din_consultatie,
        ).grid(row=0, column=2, sticky="e", padx=(4, 0))

        # Secțiunea 2: Rezumatul pacientului și al motivului vizitei
        rezumat_frame = ttk.LabelFrame(self, text="Rezumat pacient & motiv", padding=8)
        rezumat_frame.pack(fill="x", pady=(0, 6))

        self.lbl_rezumat_pacient = ttk.Label(
            rezumat_frame,
            text="Selectează o programare pentru a vedea detaliile pacientului.",
            wraplength=1020,
            justify="left",
            font=("TkDefaultFont", 9, "bold"),
            foreground="#102A43",
        )
        self.lbl_rezumat_pacient.pack(anchor="w")

        # Secțiunea 3: Nomenclatoare pentru diagnostic și medicație
        nom_frame = ttk.LabelFrame(
            self,
            text="Nomenclatoare medicale (Diagnostic & Medicamente)",
            padding=8,
        )
        nom_frame.pack(fill="x", pady=(0, 6))
        nom_frame.columnconfigure(1, weight=1)

        self.diag_eticheta_to_cod: dict[str, str] = {}
        self.diag_cod_to_eticheta: dict[str, str] = {}
        self.diagnostic_selectat_var = tk.StringVar()
        self.filtreaza_diag_sectie_var = tk.BooleanVar(value=False)

        ttk.Label(nom_frame, text="Diagnostic (nomenclator):").grid(
            row=0, column=0, sticky="w", padx=(0, 6), pady=(0, 4)
        )
        self.combo_diagnostic = ttk.Combobox(
            nom_frame,
            textvariable=self.diagnostic_selectat_var,
            state="readonly",
            width=64,
        )
        self.combo_diagnostic.grid(row=0, column=1, sticky="ew", padx=(0, 8), pady=(0, 4))

        ttk.Checkbutton(
            nom_frame,
            text="Doar secția programării",
            variable=self.filtreaza_diag_sectie_var,
            command=self._populeaza_combo_diagnostice,
        ).grid(row=0, column=2, sticky="w", pady=(0, 4))

        self.med_eticheta_to_cod: dict[str, str] = {}
        self.medicament_selectat_var = tk.StringVar()
        self.dozaj_medicament_var = tk.StringVar()
        self.medicamente_adaugate: list[MedicamentPrescris] = []

        ttk.Label(nom_frame, text="Medicament (nomenclator):").grid(
            row=1, column=0, sticky="w", padx=(0, 6), pady=(0, 4)
        )
        self.combo_medicament = ttk.Combobox(
            nom_frame,
            textvariable=self.medicament_selectat_var,
            state="readonly",
            width=64,
        )
        self.combo_medicament.grid(row=1, column=1, sticky="ew", padx=(0, 8), pady=(0, 4))

        med_dozaj_box = ttk.Frame(nom_frame)
        med_dozaj_box.grid(row=1, column=2, sticky="ew", pady=(0, 4))

        ttk.Label(med_dozaj_box, text="Dozaj:").pack(side="left", padx=(0, 4))
        ttk.Entry(med_dozaj_box, textvariable=self.dozaj_medicament_var, width=20).pack(
            side="left", padx=(0, 6)
        )
        ttk.Button(
            med_dozaj_box,
            text="Adaugă medicament",
            command=self._on_adauga_medicament,
        ).pack(side="left")

        med_lista_box = ttk.Frame(nom_frame)
        med_lista_box.grid(row=2, column=0, columnspan=3, sticky="ew", pady=(2, 0))
        med_lista_box.columnconfigure(0, weight=1)

        coloane_med = ("cod", "denumire", "dozaj")
        self.tree_medicamente = ttk.Treeview(
            med_lista_box, columns=coloane_med, show="headings", height=3
        )
        self.tree_medicamente.heading("cod", text="Cod")
        self.tree_medicamente.heading("denumire", text="Medicament")
        self.tree_medicamente.heading("dozaj", text="Dozaj / Mod administrare")
        self.tree_medicamente.column("cod", width=100, anchor="w")
        self.tree_medicamente.column("denumire", width=460, anchor="w")
        self.tree_medicamente.column("dozaj", width=260, anchor="w")
        self.tree_medicamente.grid(row=0, column=0, sticky="ew", padx=(0, 8))

        ttk.Button(
            med_lista_box,
            text="Elimină selectat",
            command=self._on_elimina_medicament,
        ).grid(row=0, column=1, sticky="ns")

        self._populeaza_combo_diagnostice()
        self._populeaza_combo_medicamente()

        # Secțiunea 4: Notițe clinice libere (simptome și recomandări)
        notite_frame = ttk.LabelFrame(
            self, text="Notițe clinice (în timpul programării)", padding=8
        )
        notite_frame.pack(fill="both", expand=True, pady=(0, 6))
        notite_frame.columnconfigure(0, weight=1)
        notite_frame.columnconfigure(1, weight=1)
        notite_frame.rowconfigure(1, weight=1)

        ttk.Label(notite_frame, text="Simptome / Anamneză:").grid(
            row=0, column=0, sticky="w", padx=(0, 6)
        )
        self.txt_simptome = tk.Text(
            notite_frame,
            height=4,
            wrap="word",
            bg="#FFFFFF",
            fg="#1A202C",
            highlightbackground="#CBD5E1",
            highlightthickness=1,
            relief="flat",
            padx=6,
            pady=4,
        )
        self.txt_simptome.grid(row=1, column=0, sticky="nsew", padx=(0, 6), pady=(2, 0))

        ttk.Label(notite_frame, text="Recomandări suplimentare / Indicații:").grid(
            row=0, column=1, sticky="w", padx=(6, 0)
        )
        self.txt_recomandari = tk.Text(
            notite_frame,
            height=4,
            wrap="word",
            bg="#FFFFFF",
            fg="#1A202C",
            highlightbackground="#CBD5E1",
            highlightthickness=1,
            relief="flat",
            padx=6,
            pady=4,
        )
        self.txt_recomandari.grid(row=1, column=1, sticky="nsew", padx=(6, 0), pady=(2, 0))

        # Secțiunea 5: Acțiuni salvare, finalizare și export PDF
        actiuni_frame = ttk.Frame(self)
        actiuni_frame.pack(fill="x")

        ttk.Button(
            actiuni_frame,
            text="Salvează notițe",
            command=lambda: self._on_salveaza_consultatie(finalizeaza=False),
        ).pack(side="left", padx=(0, 8))

        ttk.Button(
            actiuni_frame,
            text="Finalizează consultația",
            command=lambda: self._on_salveaza_consultatie(finalizeaza=True),
        ).pack(side="left", padx=(0, 16))

        ttk.Button(
            actiuni_frame,
            text="Exportă PDF consultație",
            command=self._on_exporta_pdf,
        ).pack(side="right")

    def selecteaza_programare_dupa_id(self, programare_id: int) -> None:
        """Selectează programarea indicată în dropdown, lărgind filtrele dacă este necesar."""
        for eticheta, pid in self.consultatie_prog_map.items():
            if pid == programare_id:
                self.consultatie_selectie_var.set(eticheta)
                self._on_selecteaza_programare_consultatie()
                return
        self.consultatie_include_finalizate_var.set(True)
        self.consultatie_sectie_var.set("Toate")
        self.consultatie_interval_var.set("Toate")
        self.reimprospateaza()
        for eticheta, pid in self.consultatie_prog_map.items():
            if pid == programare_id:
                self.consultatie_selectie_var.set(eticheta)
                self._on_selecteaza_programare_consultatie()
                break

    def _sectie_programare_curenta(self) -> str:
        """Returnează secția medicală asociată programării selectate în prezent."""
        prog_id = self.consultatie_prog_map.get(self.consultatie_selectie_var.get())
        if prog_id is None:
            return ""
        try:
            return gaseste_programare_dupa_id(self.baza, prog_id)["sectie"]
        except EroareDomeniuHMS:
            return ""

    def _populeaza_combo_diagnostice(self) -> None:
        """Încarcă lista de diagnostice din nomenclator, opțional filtrată pe secția curentă."""
        sectie_filtru = (
            self._sectie_programare_curenta() if self.filtreaza_diag_sectie_var.get() else ""
        )
        lista_diag = filtreaza_diagnostice_nomenclator(self.nomenclatoare, sectie=sectie_filtru)

        self.diag_eticheta_to_cod.clear()
        self.diag_cod_to_eticheta.clear()
        optiuni: list[str] = []

        for diag in lista_diag:
            eticheta = f"[{diag['cod']}] {diag['denumire']} ({diag['sectie']})"
            optiuni.append(eticheta)
            self.diag_eticheta_to_cod[eticheta] = diag["cod"]
            self.diag_cod_to_eticheta[diag["cod"].upper()] = eticheta

        self.combo_diagnostic["values"] = optiuni
        if self.diagnostic_selectat_var.get() not in self.diag_eticheta_to_cod:
            self.diagnostic_selectat_var.set("")

    def _populeaza_combo_medicamente(self) -> None:
        """Încarcă lista de medicamente din nomenclator în combo-ul de selecție."""
        self.med_eticheta_to_cod.clear()
        optiuni: list[str] = []

        for med in self.nomenclatoare["medicamente"]:
            detalii = " ".join(parte for parte in (med["forma"], med["concentratie"]) if parte)
            eticheta = f"[{med['cod']}] {med['denumire']}" + (f" — {detalii}" if detalii else "")
            optiuni.append(eticheta)
            self.med_eticheta_to_cod[eticheta] = med["cod"]

        self.combo_medicament["values"] = optiuni
        if optiuni and self.medicament_selectat_var.get() not in self.med_eticheta_to_cod:
            self.medicament_selectat_var.set(optiuni[0])

    def _reimprospateaza_tabel_medicamente(self) -> None:
        """Actualizează tabelul medicamentelor adăugate la consultația curentă."""
        for rand in self.tree_medicamente.get_children():
            self.tree_medicamente.delete(rand)
        for med in self.medicamente_adaugate:
            self.tree_medicamente.insert(
                "",
                "end",
                values=(med.get("cod", ""), med.get("denumire", ""), med.get("dozaj", "")),
            )

    def _on_adauga_medicament(self) -> None:
        """Adaugă medicamentul selectat și dozajul său în lista consultației."""
        cod_med = self.med_eticheta_to_cod.get(self.medicament_selectat_var.get())
        if not cod_med:
            messagebox.showwarning("Atenție", "Selectează un medicament din nomenclator.")
            return

        med_nom = next((m for m in self.nomenclatoare["medicamente"] if m["cod"] == cod_med), None)
        if med_nom is None:
            messagebox.showerror("Eroare", "Medicamentul selectat nu există în nomenclator.")
            return

        dozaj = " ".join(self.dozaj_medicament_var.get().strip().split())
        self.medicamente_adaugate.append(
            {"cod": med_nom["cod"], "denumire": med_nom["denumire"], "dozaj": dozaj}
        )
        self.dozaj_medicament_var.set("")
        self._reimprospateaza_tabel_medicamente()

    def _on_elimina_medicament(self) -> None:
        """Elimină din lista consultației medicamentul selectat în tabel."""
        selectie = self.tree_medicamente.selection()
        if not selectie:
            messagebox.showwarning("Atenție", "Selectează un medicament din listă pentru a-l elimina.")
            return
        index_ales = self.tree_medicamente.index(selectie[0])
        if 0 <= index_ales < len(self.medicamente_adaugate):
            self.medicamente_adaugate.pop(index_ales)
            self._reimprospateaza_tabel_medicamente()

    def reimprospateaza(self) -> None:
        """Reîncarcă programările eligibile pentru consultație conform filtrelor curente."""
        programari_active = listeaza_programari_ordonate(
            self.baza,
            sectie=self.consultatie_sectie_var.get(),
            interval_data=self.consultatie_interval_var.get(),
            include_anulate=False,
            include_finalizate=self.consultatie_include_finalizate_var.get(),
        )
        mapa_pacienti: dict[int, str] = {}
        for p_raw in self.baza["pacienti"]:
            p = normalizeaza_pacient_prezentare(p_raw)
            mapa_pacienti[p["id"]] = p["nume_complet"]

        optiuni: list[str] = []
        self.consultatie_prog_map.clear()

        for pr in programari_active:
            nume_pacient = mapa_pacienti.get(pr["pacient_id"], f"ID {pr['pacient_id']}")
            eticheta = (
                f"{nume_pacient} | #{pr['id']} | {pr['data_ora']} | "
                f"{pr['sectie']} [{pr['status']}]"
            )
            optiuni.append(eticheta)
            self.consultatie_prog_map[eticheta] = pr["id"]

        self.combo_consultatie_prog["values"] = optiuni

        if not optiuni:
            self.consultatie_selectie_var.set("")
            self.lbl_rezumat_pacient.configure(
                text="Nu există programări care să corespundă filtrelor selectate."
            )
            self._goleste_campuri_consultatie()
            return

        if self.consultatie_selectie_var.get() not in self.consultatie_prog_map:
            self.consultatie_selectie_var.set(optiuni[0])

        self._on_selecteaza_programare_consultatie()

    def _goleste_campuri_consultatie(self) -> None:
        """Golește câmpurile de notițe, diagnosticul și lista de medicamente din ecran."""
        for widget in (self.txt_simptome, self.txt_recomandari):
            widget.delete("1.0", "end")
        self.diagnostic_selectat_var.set("")
        self.dozaj_medicament_var.set("")
        self.medicamente_adaugate.clear()
        self._reimprospateaza_tabel_medicamente()

    def _on_selecteaza_programare_consultatie(self) -> None:
        """Încarcă rezumatul pacientului și eventualele date deja salvate pentru consultație."""
        prog_id = self.consultatie_prog_map.get(self.consultatie_selectie_var.get())
        if prog_id is None:
            return

        try:
            self.lbl_rezumat_pacient.configure(
                text=construieste_rezumat_consultatie(self.baza, prog_id)
            )
            self._populeaza_combo_diagnostice()
            self._goleste_campuri_consultatie()

            consultatie = obtine_consultatie_dupa_programare(self.baza, prog_id)
            if consultatie is not None:
                self.txt_simptome.insert("1.0", consultatie.get("simptome", ""))

                cod_diag = str(consultatie.get("cod_diagnostic", "")).upper()
                if cod_diag and cod_diag in self.diag_cod_to_eticheta:
                    self.diagnostic_selectat_var.set(self.diag_cod_to_eticheta[cod_diag])

                med_salvate = consultatie.get("medicamente_prescrise", [])
                if isinstance(med_salvate, list):
                    self.medicamente_adaugate = [
                        {
                            "cod": str(m.get("cod", "")),
                            "denumire": str(m.get("denumire", "")),
                            "dozaj": str(m.get("dozaj", "")),
                        }
                        for m in med_salvate
                        if isinstance(m, dict)
                    ]
                    self._reimprospateaza_tabel_medicamente()

                self.txt_recomandari.insert("1.0", str(consultatie.get("recomandari", "")))
        except EroareDomeniuHMS as exc:
            messagebox.showerror("Eroare", str(exc))

    def _deschide_fisa_din_consultatie(self) -> None:
        """Deschide fișa completă a pacientului aferent programării selectate."""
        prog_id = self.consultatie_prog_map.get(self.consultatie_selectie_var.get())
        if prog_id is None:
            return
        try:
            pr = gaseste_programare_dupa_id(self.baza, prog_id)
            pacient = gaseste_pacient_dupa_id(self.baza, pr["pacient_id"])
            self.on_deschide_fisa(pacient["nume_complet"])
        except EroareDomeniuHMS as exc:
            messagebox.showerror("Eroare", str(exc))

    def _on_salveaza_consultatie(self, finalizeaza: bool) -> None:
        """Salvează ca ciornă sau finalizează consultația curentă în baza de date."""
        prog_id = self.consultatie_prog_map.get(self.consultatie_selectie_var.get())
        if prog_id is None:
            messagebox.showwarning("Atenție", "Selectează mai întâi o programare.")
            return

        cod_diag = self.diag_eticheta_to_cod.get(self.diagnostic_selectat_var.get(), "")
        medicamente_payload: list[dict[str, str]] = [
            {"cod": str(med.get("cod", "")), "dozaj": str(med.get("dozaj", ""))}
            for med in self.medicamente_adaugate
        ]

        try:
            salveaza_consultatie_cu_nomenclator(
                baza=self.baza,
                nomenclatoare=self.nomenclatoare,
                programare_id=prog_id,
                simptome=self.txt_simptome.get("1.0", "end"),
                cod_diagnostic=cod_diag,
                medicamente_selectate=medicamente_payload,
                recomandari=self.txt_recomandari.get("1.0", "end"),
                finalizeaza=finalizeaza,
            )
            self.on_modificat()
            mesaj = (
                f"Consultația aferentă programării #{prog_id} a fost finalizată."
                if finalizeaza
                else f"Notițele clinice pentru programarea #{prog_id} au fost salvate."
            )
            messagebox.showinfo("Succes", mesaj)
        except (EroareDomeniuHMS, OSError) as exc:
            messagebox.showerror("Eroare", str(exc))

    def _on_exporta_pdf(self) -> None:
        """Deschide dialogul de salvare și generează raportul PDF al consultației."""
        prog_id = self.consultatie_prog_map.get(self.consultatie_selectie_var.get())
        if prog_id is None:
            messagebox.showwarning("Atenție", "Selectează mai întâi o programare.")
            return

        if obtine_consultatie_dupa_programare(self.baza, prog_id) is None:
            messagebox.showwarning(
                "Atenție",
                "Salvează mai întâi datele consultației înainte de a exporta PDF-ul.",
            )
            return

        cale_aleasa = filedialog.asksaveasfilename(
            title="Salvează raportul consultației ca PDF",
            defaultextension=".pdf",
            initialfile=f"consultatie_programare_{prog_id}.pdf",
            filetypes=[("Fișiere PDF", "*.pdf")],
        )
        if not cale_aleasa:
            return

        try:
            pdf_path = genereaza_pdf_consultatie(self.baza, prog_id, Path(cale_aleasa))
            messagebox.showinfo("Export PDF reușit", f"PDF-ul a fost salvat în:\n{pdf_path}")
        except EroareDomeniuHMS as exc:
            messagebox.showerror("Eroare export PDF", str(exc))