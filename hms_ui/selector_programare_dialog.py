from __future__ import annotations

import calendar
from datetime import date, datetime, time
from typing import Literal
import tkinter as tk
from tkinter import messagebox, ttk

from hms_main import (
    CONFIGURATIE_HMS,
    EroareDomeniuHMS,
    LUNI_MAXIM_AVANS,
    ORA_DESCHIDERE_CLINICA,
    ULTIMA_ORA_PROGRAMARE,
    VARSTA_MAXIMA_ANI,
    _adauga_luni,
    calculeaza_varsta,
    data_minima_nastere,
    este_zi_lucratoare,
    valideaza_data_nasterii,
    valideaza_data_ora,
)

LUNI_RO: tuple[str, ...] = (
    "Ianuarie",
    "Februarie",
    "Martie",
    "Aprilie",
    "Mai",
    "Iunie",
    "Iulie",
    "August",
    "Septembrie",
    "Octombrie",
    "Noiembrie",
    "Decembrie",
)

ZILE_SAPTAMANA_SCURT: tuple[str, ...] = ("Lu", "Ma", "Mi", "Jo", "Vi", "Sâ", "Du")

ModCalendar = Literal["programare", "data_nasterii"]


class DialogCalendarUnificat(tk.Toplevel):
    """
    Dialog unificat de calendar pentru:
    - mod='programare': data și ora programării/reprogramării (viitor, zile lucrătoare, ore clinică)
    - mod='data_nasterii': data nașterii (trecut, limită vârstă maximă, fără oră/minute)
    """

    def __init__(
        self,
        parent: tk.Misc,
        valoare_initiala: str = "",
        mod: ModCalendar = "programare",
    ) -> None:
        super().__init__(parent)
        self.mod: ModCalendar = mod
        self.title(
            "Selectare dată și oră programare"
            if mod == "programare"
            else "Selectare dată naștere"
        )
        self.resizable(False, False)
        self.configure(bg="#F8FAFC")
        self.transient(parent.winfo_toplevel())
        self.grab_set()

        self.rezultat: str | None = None
        acum = datetime.now()
        self.data_azi: date = acum.date()

        if self.mod == "programare":
            self.data_min: date = self.data_azi
            self.data_max: date = _adauga_luni(self.data_azi, LUNI_MAXIM_AVANS)
            data_init, ora_init = self._parseaza_initial_programare(valoare_initiala)
        else:
            self.data_min = data_minima_nastere(self.data_azi)
            self.data_max = date.fromordinal(self.data_azi.toordinal() - 1)
            data_init, ora_init = self._parseaza_initial_nastere(valoare_initiala)

        self.data_selectata: date | None = data_init
        baza_nav = data_init or (
            self.data_azi
            if self.mod == "programare"
            else date(
                max(self.data_min.year, min(self.data_max.year, self.data_azi.year - 30)),
                self.data_azi.month,
                min(self.data_azi.day, calendar.monthrange(
                    max(self.data_min.year, min(self.data_max.year, self.data_azi.year - 30)),
                    self.data_azi.month,
                )[1]),
            )
        )
        self.an_curent: int = baza_nav.year
        self.luna_curenta: int = baza_nav.month

        self.ora_var = tk.StringVar(value=f"{ora_init.hour:02d}")
        self.minut_var = tk.StringVar(value=f"{ora_init.minute:02d}")
        self.lbl_selectie_var = tk.StringVar()

        self._construieste_ui()
        self._randeaza_calendar()
        self._actualizeaza_eticheta_selectie()
        self.protocol("WM_DELETE_WINDOW", self._on_anuleaza)

        self.update_idletasks()
        toplevel = parent.winfo_toplevel()
        x_pos = toplevel.winfo_rootx() + max(0, (toplevel.winfo_width() - self.winfo_width()) // 2)
        y_pos = toplevel.winfo_rooty() + max(0, (toplevel.winfo_height() - self.winfo_height()) // 2)
        self.geometry(f"+{x_pos}+{y_pos}")

    def _parseaza_initial_programare(self, valoare: str) -> tuple[date | None, time]:
        """Parsează data și ora inițială pentru programare/reprogramare."""
        ora_baza = time(max(ORA_DESCHIDERE_CLINICA.hour, 9), 0)
        if ora_baza > ULTIMA_ORA_PROGRAMARE:
            ora_baza = ORA_DESCHIDERE_CLINICA

        curat = valoare.strip()
        if not curat:
            return None, ora_baza

        try:
            dt = datetime.strptime(curat, "%Y-%m-%d %H:%M")
            d = dt.date()
            data_valida: date | None = (
                d if (self.data_min <= d <= self.data_max and este_zi_lucratoare(d)) else None
            )
            t = dt.time()
            if ORA_DESCHIDERE_CLINICA <= t <= ULTIMA_ORA_PROGRAMARE:
                ora_baza = t
            return data_valida, ora_baza
        except ValueError:
            return None, ora_baza

    def _parseaza_initial_nastere(self, valoare: str) -> tuple[date | None, time]:
        """Parsează data inițială pentru data nașterii."""
        ora_baza = time(0, 0)
        curat = valoare.strip()
        if not curat:
            return None, ora_baza
        try:
            valideaza_data_nasterii(curat)
            d = datetime.strptime(curat, "%Y-%m-%d").date()
            return d, ora_baza
        except EroareDomeniuHMS:
            return None, ora_baza

    def _construieste_ui(self) -> None:
        """Construiește interfața comună a calendarului, adaptată modului ales."""
        container = ttk.Frame(self, padding=12)
        container.pack(fill="both", expand=True)

        if self.mod == "programare":
            text_ghid = (
                f"Alege o zi lucrătoare (Luni–Vineri) și ora programării "
                f"({ORA_DESCHIDERE_CLINICA.strftime('%H:%M')}–{ULTIMA_ORA_PROGRAMARE.strftime('%H:%M')}):"
            )
        else:
            text_ghid = (
                f"Alege data nașterii (înainte de {self.data_azi.strftime('%Y-%m-%d')}, "
                f"max. {VARSTA_MAXIMA_ANI} ani):"
            )

        ttk.Label(
            container,
            text=text_ghid,
            font=("TkDefaultFont", 9, "bold"),
            foreground="#102A43",
        ).pack(anchor="w", pady=(0, 8))

        nav_frame = ttk.Frame(container)
        nav_frame.pack(fill="x", pady=(0, 6))

        ttk.Button(nav_frame, text="<", width=3, command=self._luna_anterioara).pack(side="left")
        self.lbl_luna_an = ttk.Label(
            nav_frame,
            text="",
            font=("TkDefaultFont", 10, "bold"),
            foreground="#102A43",
            anchor="center",
        )
        self.lbl_luna_an.pack(side="left", expand=True, fill="x")

        ttk.Label(nav_frame, text="An:").pack(side="left", padx=(0, 4))
        self.spin_an = tk.Spinbox(
            nav_frame,
            from_=self.data_min.year,
            to=self.data_max.year,
            width=6,
            justify="center",
            bg="#FFFFFF",
            fg="#1A202C",
            command=self._on_schimba_an,
        )
        self.spin_an.pack(side="left", padx=(0, 6))
        self.spin_an.bind("<Return>", lambda _e: self._on_schimba_an())
        self.spin_an.bind("<FocusOut>", lambda _e: self._on_schimba_an())

        ttk.Button(nav_frame, text=">", width=3, command=self._luna_urmatoare).pack(side="right")

        self.grid_zile = ttk.Frame(container)
        self.grid_zile.pack(pady=(0, 8))

        if self.mod == "programare":
            ora_frame = ttk.LabelFrame(container, text="Ora programării", padding=8)
            ora_frame.pack(fill="x", pady=(0, 8))

            ttk.Label(ora_frame, text="Ora:").pack(side="left", padx=(0, 4))
            ore_valide = [
                f"{h:02d}"
                for h in range(ORA_DESCHIDERE_CLINICA.hour, ULTIMA_ORA_PROGRAMARE.hour + 1)
            ]
            self.combo_ora = ttk.Combobox(
                ora_frame, textvariable=self.ora_var, values=ore_valide, width=5
            )
            self.combo_ora.pack(side="left", padx=(0, 10))
            self.combo_ora.bind(
                "<<ComboboxSelected>>", lambda _e: self._actualizeaza_eticheta_selectie()
            )

            ttk.Label(ora_frame, text="Minute:").pack(side="left", padx=(0, 4))
            minute_cfg = CONFIGURATIE_HMS["programari"].get("pas_minute_calendar", [0, 15, 30, 45])
            minute_valide = [f"{int(m):02d}" for m in minute_cfg]
            self.combo_minut = ttk.Combobox(
                ora_frame, textvariable=self.minut_var, values=minute_valide, width=5
            )
            self.combo_minut.pack(side="left", padx=(0, 12))
            self.combo_minut.bind(
                "<<ComboboxSelected>>", lambda _e: self._actualizeaza_eticheta_selectie()
            )

            ttk.Label(
                ora_frame,
                textvariable=self.lbl_selectie_var,
                font=("TkDefaultFont", 9, "bold"),
                foreground="#1E3A8A",
            ).pack(side="right")
        else:
            info_frame = ttk.Frame(container)
            info_frame.pack(fill="x", pady=(0, 8))
            ttk.Label(
                info_frame,
                textvariable=self.lbl_selectie_var,
                font=("TkDefaultFont", 9, "bold"),
                foreground="#1E3A8A",
            ).pack(side="left")

        butoane = ttk.Frame(container)
        butoane.pack(fill="x")
        ttk.Button(butoane, text="Renunță", command=self._on_anuleaza).pack(
            side="right", padx=(6, 0)
        )
        ttk.Button(butoane, text="Confirmă", command=self._confirma).pack(side="right")

    def _este_zi_disponibila(self, zi_dt: date) -> bool:
        """Verifică dacă ziua este eligibilă în funcție de modul calendarului."""
        in_luna = zi_dt.month == self.luna_curenta
        in_interval = self.data_min <= zi_dt <= self.data_max
        if not (in_luna and in_interval):
            return False
        if self.mod == "programare":
            return este_zi_lucratoare(zi_dt)
        return True

    def _luna_anterioara(self) -> None:
        """Mută calendarul cu o lună înapoi, respectând anul minim."""
        if self.luna_curenta == 1:
            if self.an_curent > self.data_min.year:
                self.an_curent -= 1
                self.luna_curenta = 12
        else:
            self.luna_curenta -= 1
        self._randeaza_calendar()

    def _luna_urmatoare(self) -> None:
        """Mută calendarul cu o lună înainte, respectând anul maxim."""
        if self.luna_curenta == 12:
            if self.an_curent < self.data_max.year:
                self.an_curent += 1
                self.luna_curenta = 1
        else:
            self.luna_curenta += 1
        self._randeaza_calendar()

    def _on_schimba_an(self) -> None:
        """Actualizează anul selectat din selectorul numeric."""
        raw_an = self.spin_an.get().strip()
        if not raw_an.isdigit():
            return
        self.an_curent = max(self.data_min.year, min(self.data_max.year, int(raw_an)))
        self._randeaza_calendar()

    def _randeaza_calendar(self) -> None:
        """Redesenă zilele lunii curente folosind același stil grafic unitar."""
        for widget in self.grid_zile.winfo_children():
            widget.destroy()

        self.lbl_luna_an.configure(text=f"{LUNI_RO[self.luna_curenta - 1]} {self.an_curent}")

        self.spin_an.delete(0, "end")
        self.spin_an.insert(0, str(self.an_curent))

        for col_idx, nume_zi in enumerate(ZILE_SAPTAMANA_SCURT):
            lbl = tk.Label(
                self.grid_zile,
                text=nume_zi,
                width=4,
                bg="#F8FAFC",
                font=("TkDefaultFont", 9, "bold"),
                fg="#64748B" if col_idx >= 5 else "#0F172A",
            )
            lbl.grid(row=0, column=col_idx, padx=2, pady=2)

        cal = calendar.Calendar(firstweekday=0)
        for rand_idx, saptamana in enumerate(
            cal.monthdatescalendar(self.an_curent, self.luna_curenta), start=1
        ):
            for col_idx, zi_dt in enumerate(saptamana):
                in_luna = zi_dt.month == self.luna_curenta
                lucratoare = este_zi_lucratoare(zi_dt)
                in_interval = self.data_min <= zi_dt <= self.data_max
                disponibila = self._este_zi_disponibila(zi_dt)

                este_selectata = self.data_selectata == zi_dt
                if este_selectata:
                    bg = "#2563EB"
                    fg = "#FFFFFF"
                elif not in_luna:
                    bg = "#F1F5F9"
                    fg = "#CBD5E1"
                elif self.mod == "programare" and not lucratoare:
                    bg = "#FEF2F2"
                    fg = "#94A3B8"
                elif not in_interval:
                    bg = "#F8FAFC"
                    fg = "#94A3B8"
                else:
                    bg = "#EFF6FF"
                    fg = "#0F172A"

                btn = tk.Button(
                    self.grid_zile,
                    text=str(zi_dt.day),
                    width=4,
                    bg=bg,
                    fg=fg,
                    relief="solid" if este_selectata else "flat",
                    bd=1,
                    state="normal" if disponibila else "disabled",
                    cursor="hand2" if disponibila else "arrow",
                    command=lambda d=zi_dt: self._alege_zi(d),
                )
                btn.grid(row=rand_idx, column=col_idx, padx=2, pady=2)

    def _alege_zi(self, zi_dt: date) -> None:
        """Selectează ziua din calendar și actualizează eticheta de rezumat."""
        self.data_selectata = zi_dt
        self._randeaza_calendar()
        self._actualizeaza_eticheta_selectie()

    def _actualizeaza_eticheta_selectie(self) -> None:
        """Actualizează textul de selecție (cu oră pentru programare sau vârstă pentru naștere)."""
        if self.mod == "programare":
            data_txt = self.data_selectata.strftime("%Y-%m-%d") if self.data_selectata else "---- -- --"
            ora_txt = f"{self.ora_var.get().strip().zfill(2)}:{self.minut_var.get().strip().zfill(2)}"
            self.lbl_selectie_var.set(f"Selectat: {data_txt} {ora_txt}")
        else:
            if self.data_selectata is not None:
                data_txt = self.data_selectata.strftime("%Y-%m-%d")
                varsta = calculeaza_varsta(data_txt, data_referinta=self.data_azi)
                self.lbl_selectie_var.set(f"Selectat: {data_txt}  (Vârstă: {varsta} ani)")
            else:
                self.lbl_selectie_var.set("Selectat: ---- -- --")

    def _confirma(self) -> None:
        """Validează selecția conform regulilor specifice modului și închide dialogul."""
        if self.data_selectata is None:
            mesaj = (
                "Selectează o zi lucrătoare din calendar."
                if self.mod == "programare"
                else "Selectează o dată a nașterii din calendar."
            )
            messagebox.showwarning("Atenție", mesaj, parent=self)
            return

        if self.mod == "programare":
            ora_raw = self.ora_var.get().strip()
            min_raw = self.minut_var.get().strip()
            if not (ora_raw.isdigit() and min_raw.isdigit()):
                messagebox.showerror(
                    "Eroare", "Ora și minutele trebuie să fie numere întregi.", parent=self
                )
                return

            ora_int = int(ora_raw)
            min_int = int(min_raw)
            if not (0 <= min_int <= 59):
                messagebox.showerror(
                    "Eroare", "Minutele trebuie să fie între 00 și 59.", parent=self
                )
                return

            ora_aleasa = time(ora_int, min_int)
            if ora_aleasa < ORA_DESCHIDERE_CLINICA or ora_aleasa > ULTIMA_ORA_PROGRAMARE:
                messagebox.showerror(
                    "Eroare",
                    f"Ora programării trebuie să fie între "
                    f"{ORA_DESCHIDERE_CLINICA.strftime('%H:%M')} și "
                    f"{ULTIMA_ORA_PROGRAMARE.strftime('%H:%M')}.",
                    parent=self,
                )
                return

            candidat = f"{self.data_selectata.strftime('%Y-%m-%d')} {ora_int:02d}:{min_int:02d}"
            try:
                self.rezultat = valideaza_data_ora(candidat)
            except EroareDomeniuHMS as exc:
                messagebox.showerror("Eroare", str(exc), parent=self)
                return
        else:
            candidat = self.data_selectata.strftime("%Y-%m-%d")
            try:
                self.rezultat = valideaza_data_nasterii(candidat)
            except EroareDomeniuHMS as exc:
                messagebox.showerror("Eroare", str(exc), parent=self)
                return

        self.destroy()

    def _on_anuleaza(self) -> None:
        """Închide dialogul fără a returna o valoare."""
        self.rezultat = None
        self.destroy()


class DialogSelectieDataOra(DialogCalendarUnificat):
    """Dialog pentru selectarea datei și orei programării/reprogramării."""

    def __init__(self, parent: tk.Misc, valoare_initiala: str = "") -> None:
        super().__init__(parent=parent, valoare_initiala=valoare_initiala, mod="programare")


class DialogSelectieDataNasterii(DialogCalendarUnificat):
    """Dialog pentru selectarea datei nașterii folosind același stil vizual unificat."""

    def __init__(self, parent: tk.Misc, valoare_initiala: str = "") -> None:
        super().__init__(parent=parent, valoare_initiala=valoare_initiala, mod="data_nasterii")