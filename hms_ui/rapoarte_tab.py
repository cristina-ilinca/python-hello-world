from __future__ import annotations

from collections import Counter
from pathlib import Path
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from hms_main import BazaDateHMS, EroareDomeniuHMS, normalizeaza_pacient_prezentare
from hms_pdf import genereaza_pdf_consultatie


class TabRapoarte(ttk.Frame):
    """Tab dedicat statisticilor clinice sintetice și exportului PDF pentru consultații."""

    def __init__(self, parent: tk.Misc, baza: BazaDateHMS) -> None:
        super().__init__(parent, padding=10)
        self.baza = baza
        self._construieste_ui()
        self.reimprospateaza()

    def _construieste_ui(self) -> None:
        # Bară superioară cu titlu de secțiune și acțiune de reîmprospătare
        top_bar = ttk.Frame(self)
        top_bar.pack(fill="x", pady=(0, 8))

        ttk.Label(
            top_bar,
            text="Rapoarte clinice & Export PDF",
            style="TitluSectiune.TLabel",
        ).pack(side="left")

        ttk.Button(top_bar, text="Reîmprospătează", command=self.reimprospateaza).pack(side="right")

        # Sumar statistic al bazei de date (pacienți, programări și consultații)
        self.txt_sumar = tk.Text(
            self,
            height=9,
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
        self.txt_sumar.pack(fill="x", pady=(0, 8))

        # Tabelul consultațiilor din care se poate exporta raportul PDF
        export_frame = ttk.LabelFrame(
            self,
            text="Consultații înregistrate (selectează și exportă PDF)",
            padding=8,
        )
        export_frame.pack(fill="both", expand=True)

        coloane = ("prog_id", "data_ora", "pacient", "sectie", "diagnostic", "stare")
        self.tree_consultatii = ttk.Treeview(
            export_frame, columns=coloane, show="headings", height=8
        )
        self.tree_consultatii.heading("prog_id", text="ID Prog")
        self.tree_consultatii.heading("data_ora", text="Data consultației")
        self.tree_consultatii.heading("pacient", text="Pacient")
        self.tree_consultatii.heading("sectie", text="Secție")
        self.tree_consultatii.heading("diagnostic", text="Diagnostic")
        self.tree_consultatii.heading("stare", text="Stare")

        self.tree_consultatii.column("prog_id", width=80, anchor="w")
        self.tree_consultatii.column("data_ora", width=140, anchor="w")
        self.tree_consultatii.column("pacient", width=210, anchor="w")
        self.tree_consultatii.column("sectie", width=130, anchor="w")
        self.tree_consultatii.column("diagnostic", width=250, anchor="w")
        self.tree_consultatii.column("stare", width=110, anchor="w")
        self.tree_consultatii.pack(fill="both", expand=True, pady=(0, 8))

        ttk.Button(
            export_frame,
            text="Exportă PDF pentru consultația selectată",
            command=self._exporta_pdf_selectat,
        ).pack(anchor="e")

    def reimprospateaza(self) -> None:
        """Recalculează statisticile generale și reîncarcă lista consultațiilor în tabel."""
        pacienti = self.baza.get("pacienti", [])
        programari = self.baza.get("programari", [])
        consultatii = self.baza.get("consultatii", [])

        status_counts = Counter(pr.get("status", "Necunoscut") for pr in programari)
        sectie_counts = Counter(pr.get("sectie", "Necunoscut") for pr in programari)

        linii = [
            f"Total pacienți: {len(pacienti)} | Total programări: {len(programari)} | Total consultații: {len(consultatii)}",
            "Programări pe status: "
            + (
                ", ".join(f"{k}: {v}" for k, v in sorted(status_counts.items()))
                if status_counts
                else "-"
            ),
            "Programări pe secție: "
            + (
                ", ".join(f"{k}: {v}" for k, v in sorted(sectie_counts.items()))
                if sectie_counts
                else "-"
            ),
        ]

        self.txt_sumar.configure(state="normal")
        self.txt_sumar.delete("1.0", "end")
        self.txt_sumar.insert("1.0", "\n".join(linii))
        self.txt_sumar.configure(state="disabled")

        for rand in self.tree_consultatii.get_children():
            self.tree_consultatii.delete(rand)

        mapa_pacienti = {
            normalizeaza_pacient_prezentare(p)["id"]: normalizeaza_pacient_prezentare(p)["nume_complet"]
            for p in pacienti
        }

        for c in consultatii:
            pid = int(c.get("programare_id", 0))
            pac_id = int(c.get("pacient_id", 0))
            self.tree_consultatii.insert(
                "",
                "end",
                values=(
                    pid,
                    c.get("data_ora_consultatie", "-"),
                    mapa_pacienti.get(pac_id, f"ID #{pac_id}"),
                    c.get("sectie", "-"),
                    c.get("diagnostic", "-") or "-",
                    "Finalizată" if c.get("finalizata") else "În lucru",
                ),
            )

    def _exporta_pdf_selectat(self) -> None:
        """Cere locația de salvare și exportă raportul PDF pentru consultația selectată."""
        selectie = self.tree_consultatii.selection()
        if not selectie:
            messagebox.showwarning("Atenție", "Selectează o consultație din tabel.")
            return
        prog_id = int(self.tree_consultatii.item(selectie[0], "values")[0])
        cale = filedialog.asksaveasfilename(
            title="Salvează raportul consultației ca PDF",
            defaultextension=".pdf",
            initialfile=f"consultatie_programare_{prog_id}.pdf",
            filetypes=[("Fișiere PDF", "*.pdf")],
        )
        if not cale:
            return
        try:
            pdf_path = genereaza_pdf_consultatie(self.baza, prog_id, Path(cale))
            messagebox.showinfo("Export PDF reușit", f"PDF-ul a fost salvat în:\n{pdf_path}")
        except EroareDomeniuHMS as exc:
            messagebox.showerror("Eroare export PDF", str(exc))