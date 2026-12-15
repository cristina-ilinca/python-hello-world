from __future__ import annotations

from typing import Callable
import tkinter as tk
from tkinter import messagebox, ttk

from hms_main import (
    BazaDateHMS,
    EroareDomeniuHMS,
    INTERVALE_PROGRAMARI,
    SECTII_DISPONIBILE,
    anuleaza_programare,
    creeaza_programare,
    gaseste_programare_dupa_id,
    listeaza_nume_pacienti_unice,
    listeaza_programari_ordonate,
    normalizeaza_pacient_prezentare,
    reprogrameaza_programare,
    rezolva_pacient_programare,
)
from hms_ui.selector_programare_dialog import DialogSelectieDataOra


class TabProgramari(ttk.Frame):
    def __init__(
        self,
        parent: tk.Misc,
        baza: BazaDateHMS,
        on_modificat: Callable[[], None],
        on_deschide_consultatie: Callable[[int], None],
    ) -> None:
        super().__init__(parent, padding=10)
        self.baza = baza
        self.on_modificat = on_modificat
        self.on_deschide_consultatie = on_deschide_consultatie

        self._construieste_ui()
        self.reimprospateaza()

    def _construieste_ui(self) -> None:
        top = ttk.LabelFrame(
            self,
            text="Programare nouă (doar zile lucrătoare Luni–Vineri, 08:00–17:00)",
            padding=10,
        )
        top.pack(fill="x", pady=(0, 8))
        top.columnconfigure(1, weight=1)
        top.columnconfigure(3, weight=1)

        self.prog_nume_complet = tk.StringVar()
        self.prog_nume_familie = tk.StringVar()
        self.prog_prenume = tk.StringVar()
        self.prog_pacient_id = tk.StringVar()
        self.prog_sectie = tk.StringVar(value=SECTII_DISPONIBILE[0])
        self.prog_data_ora = tk.StringVar()
        self.prog_motiv = tk.StringVar()

        ttk.Label(top, text="Nume complet:").grid(row=0, column=0, sticky="w", padx=4, pady=4)
        self.combo_prog_nume = ttk.Combobox(top, textvariable=self.prog_nume_complet, width=26)
        self.combo_prog_nume.grid(row=0, column=1, sticky="ew", padx=4, pady=4)
        self.combo_prog_nume.bind("<<ComboboxSelected>>", self._on_selecteaza_nume_programare)

        ttk.Label(top, text="Sau Nume familie:").grid(row=0, column=2, sticky="w", padx=4, pady=4)
        ttk.Entry(top, textvariable=self.prog_nume_familie, width=18).grid(
            row=0, column=3, sticky="ew", padx=4, pady=4
        )

        ttk.Label(top, text="Prenume:").grid(row=0, column=4, sticky="w", padx=4, pady=4)
        ttk.Entry(top, textvariable=self.prog_prenume, width=18).grid(
            row=0, column=5, sticky="ew", padx=4, pady=4
        )

        ttk.Label(top, text="ID Pacient (opțional):").grid(
            row=1, column=0, sticky="w", padx=4, pady=4
        )
        self.entry_prog_pacient_id = ttk.Entry(top, textvariable=self.prog_pacient_id, width=12)
        self.entry_prog_pacient_id.grid(row=1, column=1, sticky="w", padx=4, pady=4)

        ttk.Label(top, text="Secție:").grid(row=1, column=2, sticky="w", padx=4, pady=4)
        ttk.Combobox(
            top,
            textvariable=self.prog_sectie,
            values=list(SECTII_DISPONIBILE),
            state="readonly",
            width=22,
        ).grid(row=1, column=3, sticky="ew", padx=4, pady=4)

        ttk.Label(top, text="Data și ora (AAAA-LL-ZZ OO:MM):").grid(
            row=2, column=0, sticky="w", padx=4, pady=4
        )
        data_ora_box = ttk.Frame(top)
        data_ora_box.grid(row=2, column=1, sticky="ew", padx=4, pady=4)
        data_ora_box.columnconfigure(0, weight=1)
        ttk.Entry(data_ora_box, textvariable=self.prog_data_ora, width=18).grid(
            row=0, column=0, sticky="ew"
        )
        ttk.Button(
            data_ora_box,
            text="Calendar",
            command=lambda: self._deschide_calendar_pentru(self.prog_data_ora),
        ).grid(row=0, column=1, padx=(4, 0))

        ttk.Label(top, text="Motiv:").grid(row=2, column=2, sticky="w", padx=4, pady=4)
        ttk.Entry(top, textvariable=self.prog_motiv, width=28).grid(
            row=2, column=3, columnspan=2, sticky="ew", padx=4, pady=4
        )

        ttk.Button(top, text="Creează programare", command=self._on_creeaza_programare).grid(
            row=2, column=5, padx=8, pady=4, sticky="e"
        )

        filtru_bar = ttk.Frame(self)
        filtru_bar.pack(fill="x", pady=(0, 6))

        self.filtru_sectie = tk.StringVar(value="Toate")
        self.filtru_interval_prog_var = tk.StringVar(value="Toate")
        self.sortare_label_var = tk.StringVar(value="Data & Ora")
        self.sortare_desc_var = tk.BooleanVar(value=False)
        self.include_finalizate_var = tk.BooleanVar(value=True)
        self.lbl_contor_programari_var = tk.StringVar(value="Afișate: 0 / 0")

        self._prog_sort_label_to_key: dict[str, str] = {
            "Data & Ora": "data",
            "Nume pacient": "nume",
            "Secție": "sectie",
            "Status": "status",
        }
        self._prog_sort_key_to_label: dict[str, str] = {
            v: k for k, v in self._prog_sort_label_to_key.items()
        }
        self._prog_sort_key_to_col: dict[str, str] = {
            "data": "data_ora",
            "nume": "nume_complet",
            "sectie": "sectie",
            "status": "status",
        }

        ttk.Label(filtru_bar, text="Secție:").pack(side="left", padx=(0, 4))
        combo_filtru = ttk.Combobox(
            filtru_bar,
            textvariable=self.filtru_sectie,
            values=["Toate", *SECTII_DISPONIBILE],
            state="readonly",
            width=15,
        )
        combo_filtru.pack(side="left", padx=(0, 8))
        combo_filtru.bind("<<ComboboxSelected>>", lambda _e: self.reimprospateaza())

        ttk.Label(filtru_bar, text="Perioadă:").pack(side="left", padx=(0, 4))
        combo_interval = ttk.Combobox(
            filtru_bar,
            textvariable=self.filtru_interval_prog_var,
            values=list(INTERVALE_PROGRAMARI),
            state="readonly",
            width=22,
        )
        combo_interval.pack(side="left", padx=(0, 8))
        combo_interval.bind("<<ComboboxSelected>>", lambda _e: self.reimprospateaza())

        ttk.Label(filtru_bar, text="Sortează:").pack(side="left", padx=(0, 4))
        combo_sortare = ttk.Combobox(
            filtru_bar,
            textvariable=self.sortare_label_var,
            values=list(self._prog_sort_label_to_key.keys()),
            state="readonly",
            width=14,
        )
        combo_sortare.pack(side="left", padx=(0, 6))
        combo_sortare.bind("<<ComboboxSelected>>", lambda _e: self.reimprospateaza())

        ttk.Checkbutton(
            filtru_bar,
            text="Desc",
            variable=self.sortare_desc_var,
            command=self.reimprospateaza,
        ).pack(side="left", padx=(0, 8))

        ttk.Checkbutton(
            filtru_bar,
            text="Include Finalizate",
            variable=self.include_finalizate_var,
            command=self.reimprospateaza,
        ).pack(side="left", padx=(0, 8))

        ttk.Button(
            filtru_bar,
            text="Resetează",
            command=self._reseteaza_filtre_programari,
        ).pack(side="left")

        ttk.Label(
            filtru_bar,
            textvariable=self.lbl_contor_programari_var,
            font=("TkDefaultFont", 9, "bold"),
            foreground="#1E3A8A",
        ).pack(side="right")

        dropdown_prog_bar = ttk.Frame(self)
        dropdown_prog_bar.pack(fill="x", pady=(0, 6))

        self.prog_dropdown_map: dict[str, int] = {}
        self.prog_dropdown_var = tk.StringVar()

        ttk.Label(dropdown_prog_bar, text="Selectează din listă (filtrată):").pack(
            side="left", padx=(0, 6)
        )
        self.combo_programari_filtrate = ttk.Combobox(
            dropdown_prog_bar,
            textvariable=self.prog_dropdown_var,
            state="readonly",
            width=62,
        )
        self.combo_programari_filtrate.pack(side="left", fill="x", expand=True, padx=(0, 8))
        self.combo_programari_filtrate.bind(
            "<<ComboboxSelected>>", self._on_selecteaza_programare_din_dropdown
        )

        ttk.Button(
            dropdown_prog_bar,
            text="Deschide în Consultație",
            command=self._deschide_programarea_in_consultatie,
        ).pack(side="left")

        ttk.Separator(self, orient="horizontal").pack(fill="x", pady=(6, 6))

        act_bar = ttk.Frame(self)
        act_bar.pack(fill="x", pady=(0, 10))

        self.noua_data_ora = tk.StringVar()
        ttk.Label(act_bar, text="Noua dată/oră (AAAA-LL-ZZ OO:MM):").pack(side="left", padx=(0, 6))
        self.entry_noua_data_ora = ttk.Entry(act_bar, textvariable=self.noua_data_ora, width=20)
        self.entry_noua_data_ora.pack(side="left", padx=(0, 4))
        ttk.Button(
            act_bar,
            text="Calendar",
            command=lambda: self._deschide_calendar_pentru(self.noua_data_ora),
        ).pack(side="left", padx=(0, 8))
        ttk.Button(act_bar, text="Reprogramează selectata", command=self._on_reprogrameaza).pack(
            side="left", padx=(0, 8)
        )
        ttk.Button(act_bar, text="Anulează selectata", command=self._on_anuleaza).pack(side="left")

        coloane = ("id", "pacient_id", "nume_complet", "sectie", "data_ora", "status", "motiv")
        self.tree_programari = ttk.Treeview(self, columns=coloane, show="headings", height=9)
        self.tree_programari.tag_configure("status_programata", foreground="#1E3A8A")
        self.tree_programari.tag_configure(
            "status_reprogramata", background="#FFFBEB", foreground="#92400E"
        )
        self.tree_programari.tag_configure(
            "status_finalizata", background="#F0FDF4", foreground="#166534"
        )
        self.tree_programari.tag_configure(
            "status_anulata", background="#FEF2F2", foreground="#991B1B"
        )

        self._antete_programari: dict[str, str] = {
            "id": "ID Prog",
            "pacient_id": "ID Pacient",
            "nume_complet": "Nume complet",
            "sectie": "Secție",
            "data_ora": "Data & Ora",
            "status": "Status",
            "motiv": "Motiv",
        }
        latimi = {
            "id": 80,
            "pacient_id": 90,
            "nume_complet": 205,
            "sectie": 130,
            "data_ora": 145,
            "status": 115,
            "motiv": 230,
        }
        for col in coloane:
            self.tree_programari.heading(col, text=self._antete_programari[col])
            self.tree_programari.column(col, width=latimi[col], anchor="w")

        for col_tree, cheie_s in [
            ("data_ora", "data"),
            ("nume_complet", "nume"),
            ("sectie", "sectie"),
            ("status", "status"),
        ]:
            self.tree_programari.heading(
                col_tree,
                command=lambda k=cheie_s: self._comuta_sortare_din_antet(k),
            )
        self.tree_programari.bind("<<TreeviewSelect>>", self._on_selecteaza_rand_programare)
        self.tree_programari.pack(fill="both", expand=True)

    def _deschide_calendar_pentru(self, tinta_var: tk.StringVar) -> None:
        dialog = DialogSelectieDataOra(self, valoare_initiala=tinta_var.get())
        if dialog.rezultat:
            tinta_var.set(dialog.rezultat)

    def _tag_pentru_status(self, status: str) -> str:
        return {
            "Programată": "status_programata",
            "Reprogramată": "status_reprogramata",
            "Finalizată": "status_finalizata",
            "Anulată": "status_anulata",
        }.get(status, "")

    def _reseteaza_filtre_programari(self) -> None:
        self.filtru_sectie.set("Toate")
        self.filtru_interval_prog_var.set("Toate")
        self.include_finalizate_var.set(True)
        self.sortare_label_var.set("Data & Ora")
        self.sortare_desc_var.set(False)
        self.reimprospateaza()

    def _comuta_sortare_din_antet(self, cheie_sortare: str) -> None:
        eticheta = self._prog_sort_key_to_label[cheie_sortare]
        if self.sortare_label_var.get() == eticheta:
            self.sortare_desc_var.set(not self.sortare_desc_var.get())
        else:
            self.sortare_label_var.set(eticheta)
            self.sortare_desc_var.set(False)
        self.reimprospateaza()

    def _actualizeaza_antete_programari(self, cheie_activa: str, desc: bool) -> None:
        sageata = " ▼" if desc else " ▲"
        col_activa = self._prog_sort_key_to_col.get(cheie_activa, "data_ora")
        for col, text_baza in self._antete_programari.items():
            sufix = sageata if col == col_activa else ""
            self.tree_programari.heading(col, text=f"{text_baza}{sufix}")

    def _on_selecteaza_programare_din_dropdown(self, _event: object = None) -> None:
        eticheta = self.prog_dropdown_var.get()
        prog_id = self.prog_dropdown_map.get(eticheta)
        if prog_id is None:
            return
        for iid in self.tree_programari.get_children():
            valori = self.tree_programari.item(iid, "values")
            if valori and str(valori[0]) == str(prog_id):
                self.tree_programari.selection_set(iid)
                self.tree_programari.focus(iid)
                self.tree_programari.see(iid)
                break

    def _on_selecteaza_rand_programare(self, _event: object = None) -> None:
        selectie = self.tree_programari.selection()
        if not selectie:
            return
        prog_id = int(self.tree_programari.item(selectie[0], "values")[0])
        for eticheta, pid in self.prog_dropdown_map.items():
            if pid == prog_id:
                self.prog_dropdown_var.set(eticheta)
                break

    def _deschide_programarea_in_consultatie(self) -> None:
        try:
            prog_id = self._id_programare_selectata()
            pr = gaseste_programare_dupa_id(self.baza, prog_id)
            if pr["status"] == "Anulată":
                messagebox.showwarning(
                    "Atenție",
                    "Programările anulate nu pot fi deschise în tab-ul Consultație.",
                )
                return
            self.on_deschide_consultatie(prog_id)
        except EroareDomeniuHMS as exc:
            messagebox.showerror("Eroare", str(exc))

    def _on_selecteaza_nume_programare(self, _event: object = None) -> None:
        nume_ales = self.prog_nume_complet.get().strip()
        if not nume_ales:
            return
        try:
            pacient = rezolva_pacient_programare(self.baza, nume_complet=nume_ales)
            self.prog_pacient_id.set(str(pacient["id"]))
            self.prog_nume_familie.set("")
            self.prog_prenume.set("")
        except EroareDomeniuHMS:
            pass

    def _id_programare_selectata(self) -> int:
        selectie = self.tree_programari.selection()
        if selectie:
            valori = self.tree_programari.item(selectie[0], "values")
            return int(valori[0])

        prog_id_drop = self.prog_dropdown_map.get(self.prog_dropdown_var.get())
        if prog_id_drop is not None:
            return prog_id_drop

        raise EroareDomeniuHMS("Selectează mai întâi o programare din listă sau din tabel.")

    def _on_creeaza_programare(self) -> None:
        try:
            pacient = rezolva_pacient_programare(
                self.baza,
                pacient_id_str=self.prog_pacient_id.get(),
                nume_complet=self.prog_nume_complet.get(),
                nume_familie=self.prog_nume_familie.get(),
                nume_prenume=self.prog_prenume.get(),
            )
            prog = creeaza_programare(
                self.baza,
                pacient_id=pacient["id"],
                sectie=self.prog_sectie.get(),
                data_ora=self.prog_data_ora.get(),
                motiv=self.prog_motiv.get(),
            )
            self.prog_data_ora.set("")
            self.prog_motiv.set("")
            self.on_modificat()
            messagebox.showinfo(
                "Succes",
                f"Programarea #{prog['id']} a fost creată pentru {pacient['nume_complet']}.",
            )
        except (EroareDomeniuHMS, OSError) as exc:
            messagebox.showerror("Eroare", str(exc))

    def _on_reprogrameaza(self) -> None:
        try:
            prog_id = self._id_programare_selectata()
            prog = reprogrameaza_programare(self.baza, prog_id, self.noua_data_ora.get())
            self.noua_data_ora.set("")
            self.on_modificat()
            messagebox.showinfo("Succes", f"Programarea #{prog['id']} a fost reprogramată.")
        except (EroareDomeniuHMS, OSError) as exc:
            messagebox.showerror("Eroare", str(exc))

    def _on_anuleaza(self) -> None:
        try:
            prog_id = self._id_programare_selectata()
            prog = anuleaza_programare(self.baza, prog_id)
            self.on_modificat()
            messagebox.showinfo("Succes", f"Programarea #{prog['id']} a fost anulată.")
        except (EroareDomeniuHMS, OSError) as exc:
            messagebox.showerror("Eroare", str(exc))

    def reimprospateaza(self) -> None:
        self.combo_prog_nume["values"] = listeaza_nume_pacienti_unice(self.baza)

        for rand in self.tree_programari.get_children():
            self.tree_programari.delete(rand)

        mapa_nume: dict[int, str] = {}
        for p_raw in self.baza["pacienti"]:
            p = normalizeaza_pacient_prezentare(p_raw)
            mapa_nume[p["id"]] = p["nume_complet"]

        criteriu_sortare = self._prog_sort_label_to_key.get(self.sortare_label_var.get(), "data")
        ordine_desc = self.sortare_desc_var.get()

        try:
            lista = listeaza_programari_ordonate(
                self.baza,
                sectie=self.filtru_sectie.get(),
                interval_data=self.filtru_interval_prog_var.get(),
                include_anulate=True,
                include_finalizate=self.include_finalizate_var.get(),
                sorteaza_dupa=criteriu_sortare,
                ordine_desc=ordine_desc,
            )
        except EroareDomeniuHMS:
            lista = list(self.baza["programari"])

        self._actualizeaza_antete_programari(criteriu_sortare, ordine_desc)
        total_programari = len(self.baza.get("programari", []))
        self.lbl_contor_programari_var.set(f"Afișate: {len(lista)} / {total_programari}")

        optiuni_dropdown: list[str] = []
        self.prog_dropdown_map.clear()

        for pr in lista:
            nume_pacient = mapa_nume.get(pr["pacient_id"], f"ID #{pr['pacient_id']}")
            eticheta_drop = (
                f"#{pr['id']} | {pr['data_ora']} | {pr['sectie']} | "
                f"{nume_pacient} [{pr['status']}]"
            )
            optiuni_dropdown.append(eticheta_drop)
            self.prog_dropdown_map[eticheta_drop] = pr["id"]

            tag_status = self._tag_pentru_status(pr["status"])
            tags = (tag_status,) if tag_status else ()

            self.tree_programari.insert(
                "",
                "end",
                values=(
                    pr["id"],
                    pr["pacient_id"],
                    nume_pacient,
                    pr["sectie"],
                    pr["data_ora"],
                    pr["status"],
                    pr["motiv"],
                ),
                tags=tags,
            )

        self.combo_programari_filtrate["values"] = optiuni_dropdown
        if not optiuni_dropdown:
            self.prog_dropdown_var.set("")
        elif self.prog_dropdown_var.get() not in self.prog_dropdown_map:
            self.prog_dropdown_var.set(optiuni_dropdown[0])