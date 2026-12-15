from __future__ import annotations

import calendar
from datetime import date, datetime, time, timedelta
import json
from pathlib import Path
import re
import shutil
from typing import Any, Literal, TypedDict


# =====================================================================
# Tipuri de date (Data Types)
# =====================================================================
StatusProgramare = Literal["Programată", "Reprogramată", "Anulată", "Finalizată"]
IntervalProgramari = Literal["Toate", "Ziua curentă", "Săpt. precedentă + viitoare"]
FiltruDataInregistrare = Literal["Toate", "Astăzi", "Ultimele 7 zile", "Ultimele 30 zile"]


class Pacient(TypedDict):
    id: int
    nume_complet: str
    nume_familie: str
    nume_prenume: str
    nume_mijloc: str
    telefon: str
    data_nasterii: str
    gen: str
    data_inregistrare: str


class Programare(TypedDict):
    id: int
    pacient_id: int
    sectie: str
    data_ora: str
    motiv: str
    status: StatusProgramare


class DiagnosticNomenclator(TypedDict):
    cod: str
    denumire: str
    sectie: str


class MedicamentNomenclator(TypedDict):
    cod: str
    denumire: str
    forma: str
    concentratie: str


class MedicamentPrescris(TypedDict, total=False):
    cod: str
    denumire: str
    dozaj: str


class NomenclatoareMedicale(TypedDict):
    diagnostice: list[DiagnosticNomenclator]
    medicamente: list[MedicamentNomenclator]


class Consultatie(TypedDict, total=False):
    id: int
    programare_id: int
    pacient_id: int
    sectie: str
    data_ora_consultatie: str
    simptome: str
    cod_diagnostic: str
    diagnostic: str
    medicamente_prescrise: list[MedicamentPrescris]
    recomandari: str
    finalizata: bool


class BazaDateHMS(TypedDict, total=False):
    pacienti: list[Pacient]
    programari: list[Programare]
    consultatii: list[Consultatie]


SECTII_DISPONIBILE: tuple[str, ...] = (
    "Cardiologie",
    "Dermatologie",
    "Neurologie",
    "Ortopedie",
    "Pediatrie",
    "Medicina Interna",
)

INTERVALE_PROGRAMARI: tuple[str, ...] = (
    "Toate",
    "Ziua curentă",
    "Săpt. precedentă + viitoare",
)

FILTRE_DATA_INREGISTRARE: tuple[str, ...] = (
    "Toate",
    "Astăzi",
    "Ultimele 7 zile",
    "Ultimele 30 zile",
)

FISIER_IMPLICIT: Path = Path("clinici_hms.json")
NOMENCLATOARE_IMPLICIT: Path = Path("nomenclatoare_medicale.json")
CONFIG_IMPLICIT: Path = Path("config_hms.json")


# =====================================================================
# Stratul de persistență JSON și excepții specifice domeniului
# =====================================================================
class EroareDomeniuHMS(Exception):
    """Excepție de bază pentru erori de validare sau reguli de business."""


def structura_goala_hms() -> BazaDateHMS:
    """Returnează structura inițială a bazei de date JSON."""
    return {"pacienti": [], "programari": [], "consultatii": []}


def structura_goala_nomenclatoare() -> NomenclatoareMedicale:
    """Returnează structura goală a nomenclatoarelor medicale."""
    return {"diagnostice": [], "medicamente": []}


def configuratie_implicita_hms() -> dict[str, Any]:
    """Returnează configurația implicită folosită ca fallback dacă lipsește config_hms.json."""
    return {
        "clinica": {"nume": "Clinica HMS"},
        "pacienti": {
            "varsta_maxima_ani": 125,
            "lungime_minima_nume": 3,
            "cifre_minime_telefon": 6,
        },
        "programari": {
            "ora_deschidere": "08:00",
            "ultima_ora_programare": "17:00",
            "luni_maxim_avans": 6,
            "lungime_minima_motiv": 3,
            "pas_minute_calendar": [0, 15, 30, 45],
        },
        "pdf_consultatie": {
            "dimensiune_pagina": [595, 842],
            "marja_stanga": 50.0,
            "marja_dreapta": 50.0,
            "marja_sus": 52.0,
            "marja_jos": 52.0,
            "marime_titlu": 16,
            "marime_subtitlu": 11,
            "marime_sectiune": 11,
            "marime_text": 10,
            "marime_meta": 9,
        },
    }


def _parseaza_ora_hhmm(valoare: Any, fallback: time) -> time:
    """Parsează un șir 'HH:MM' din configurație sau revine la valoarea implicită."""
    if isinstance(valoare, str):
        try:
            return datetime.strptime(valoare.strip(), "%H:%M").time()
        except ValueError:
            pass
    return fallback


def _int_pozitiv_sau_fallback(valoare: Any, fallback: int, minim: int = 1) -> int:
    """Validează un întreg din configurație peste un prag minim."""
    if isinstance(valoare, bool):
        return fallback
    try:
        num = int(valoare)
        return num if num >= minim else fallback
    except (TypeError, ValueError):
        return fallback


def _float_pozitiv_sau_fallback(valoare: Any, fallback: float, minim: float = 0.0) -> float:
    """Validează un număr real din configurație peste un prag minim."""
    if isinstance(valoare, bool):
        return fallback
    try:
        num = float(valoare)
        return num if num >= minim else fallback
    except (TypeError, ValueError):
        return fallback


def _fuzioneaza_configuratie(raw: Any) -> dict[str, Any]:
    """Combină JSON-ul citit cu valorile implicite, validând fiecare câmp."""
    cfg = configuratie_implicita_hms()
    if not isinstance(raw, dict):
        return cfg

    clinica_raw = raw.get("clinica")
    if isinstance(clinica_raw, dict) and isinstance(clinica_raw.get("nume"), str):
        nume_clinica = clinica_raw["nume"].strip()
        if nume_clinica:
            cfg["clinica"]["nume"] = nume_clinica

    pac_raw = raw.get("pacienti")
    if isinstance(pac_raw, dict):
        cfg["pacienti"]["varsta_maxima_ani"] = _int_pozitiv_sau_fallback(
            pac_raw.get("varsta_maxima_ani"), cfg["pacienti"]["varsta_maxima_ani"], minim=1
        )
        cfg["pacienti"]["lungime_minima_nume"] = _int_pozitiv_sau_fallback(
            pac_raw.get("lungime_minima_nume"), cfg["pacienti"]["lungime_minima_nume"], minim=1
        )
        cfg["pacienti"]["cifre_minime_telefon"] = _int_pozitiv_sau_fallback(
            pac_raw.get("cifre_minime_telefon"), cfg["pacienti"]["cifre_minime_telefon"], minim=1
        )

    prog_raw = raw.get("programari")
    if isinstance(prog_raw, dict):
        ora_start = _parseaza_ora_hhmm(prog_raw.get("ora_deschidere"), time(8, 0))
        ora_stop = _parseaza_ora_hhmm(prog_raw.get("ultima_ora_programare"), time(17, 0))
        if ora_start < ora_stop:
            cfg["programari"]["ora_deschidere"] = ora_start.strftime("%H:%M")
            cfg["programari"]["ultima_ora_programare"] = ora_stop.strftime("%H:%M")

        cfg["programari"]["luni_maxim_avans"] = _int_pozitiv_sau_fallback(
            prog_raw.get("luni_maxim_avans"), cfg["programari"]["luni_maxim_avans"], minim=1
        )
        cfg["programari"]["lungime_minima_motiv"] = _int_pozitiv_sau_fallback(
            prog_raw.get("lungime_minima_motiv"), cfg["programari"]["lungime_minima_motiv"], minim=1
        )

        minute_raw = prog_raw.get("pas_minute_calendar")
        if isinstance(minute_raw, list) and minute_raw:
            minute_valide = sorted(
                {
                    int(m)
                    for m in minute_raw
                    if not isinstance(m, bool)
                    and isinstance(m, (int, str))
                    and str(m).strip().isdigit()
                    and 0 <= int(str(m).strip()) <= 59
                }
            )
            if minute_valide:
                cfg["programari"]["pas_minute_calendar"] = minute_valide

    pdf_raw = raw.get("pdf_consultatie")
    if isinstance(pdf_raw, dict):
        dim_raw = pdf_raw.get("dimensiune_pagina")
        if (
            isinstance(dim_raw, list)
            and len(dim_raw) == 2
            and not isinstance(dim_raw[0], bool)
            and not isinstance(dim_raw[1], bool)
        ):
            w_pt = _float_pozitiv_sau_fallback(dim_raw[0], 595.0, minim=200.0)
            h_pt = _float_pozitiv_sau_fallback(dim_raw[1], 842.0, minim=200.0)
            cfg["pdf_consultatie"]["dimensiune_pagina"] = [w_pt, h_pt]

        for cheie_f in ("marja_stanga", "marja_dreapta", "marja_sus", "marja_jos"):
            if cheie_f in pdf_raw:
                cfg["pdf_consultatie"][cheie_f] = _float_pozitiv_sau_fallback(
                    pdf_raw[cheie_f], cfg["pdf_consultatie"][cheie_f], minim=10.0
                )

        for cheie_i in (
            "marime_titlu",
            "marime_subtitlu",
            "marime_sectiune",
            "marime_text",
            "marime_meta",
        ):
            if cheie_i in pdf_raw:
                cfg["pdf_consultatie"][cheie_i] = _int_pozitiv_sau_fallback(
                    pdf_raw[cheie_i], cfg["pdf_consultatie"][cheie_i], minim=6
                )

    return cfg


def incarca_configuratie(
    cale_fisier: Path = CONFIG_IMPLICIT,
    on_avertisment: Any = None,
) -> dict[str, Any]:
    """
    Încarcă configurația aplicației din JSON la pornirea programului.
    Dacă fișierul lipsește sau este invalid, folosește valorile implicite.
    """
    if not cale_fisier.exists():
        return configuratie_implicita_hms()

    try:
        continut = cale_fisier.read_text(encoding="utf-8")
        if not continut.strip():
            return configuratie_implicita_hms()
        date = json.loads(continut)
        return _fuzioneaza_configuratie(date)
    except (json.JSONDecodeError, OSError, ValueError) as exc:
        if callable(on_avertisment):
            on_avertisment(
                f"Fișierul de configurare '{cale_fisier}' nu a putut fi citit ({exc}). "
                "Se folosesc valorile implicite."
            )
        return configuratie_implicita_hms()


# Configurația globală încărcată o singură dată la pornirea modulului
CONFIGURATIE_HMS: dict[str, Any] = incarca_configuratie()


def aplica_configuratie_la_pornire(
    cale_fisier: Path = CONFIG_IMPLICIT,
    on_avertisment: Any = None,
) -> dict[str, Any]:
    """Reîncarcă și sincronizează constantele derivate din fișierul JSON la inițializarea aplicației."""
    global CONFIGURATIE_HMS
    global VARSTA_MAXIMA_ANI, LUNGIME_MINIMA_NUME, CIFRE_MINIME_TELEFON
    global ORA_DESCHIDERE_CLINICA, ULTIMA_ORA_PROGRAMARE, LUNI_MAXIM_AVANS, LUNGIME_MINIMA_MOTIV

    CONFIGURATIE_HMS = incarca_configuratie(cale_fisier, on_avertisment=on_avertisment)

    VARSTA_MAXIMA_ANI = int(CONFIGURATIE_HMS["pacienti"]["varsta_maxima_ani"])
    LUNGIME_MINIMA_NUME = int(CONFIGURATIE_HMS["pacienti"]["lungime_minima_nume"])
    CIFRE_MINIME_TELEFON = int(CONFIGURATIE_HMS["pacienti"]["cifre_minime_telefon"])

    ORA_DESCHIDERE_CLINICA = _parseaza_ora_hhmm(
        CONFIGURATIE_HMS["programari"]["ora_deschidere"], time(8, 0)
    )
    ULTIMA_ORA_PROGRAMARE = _parseaza_ora_hhmm(
        CONFIGURATIE_HMS["programari"]["ultima_ora_programare"], time(17, 0)
    )
    LUNI_MAXIM_AVANS = int(CONFIGURATIE_HMS["programari"]["luni_maxim_avans"])
    LUNGIME_MINIMA_MOTIV = int(CONFIGURATIE_HMS["programari"]["lungime_minima_motiv"])

    return CONFIGURATIE_HMS


# Inițializare la import
VARSTA_MAXIMA_ANI: int = int(CONFIGURATIE_HMS["pacienti"]["varsta_maxima_ani"])
LUNGIME_MINIMA_NUME: int = int(CONFIGURATIE_HMS["pacienti"]["lungime_minima_nume"])
CIFRE_MINIME_TELEFON: int = int(CONFIGURATIE_HMS["pacienti"]["cifre_minime_telefon"])

ORA_DESCHIDERE_CLINICA: time = _parseaza_ora_hhmm(
    CONFIGURATIE_HMS["programari"]["ora_deschidere"], time(8, 0)
)
ULTIMA_ORA_PROGRAMARE: time = _parseaza_ora_hhmm(
    CONFIGURATIE_HMS["programari"]["ultima_ora_programare"], time(17, 0)
)
LUNI_MAXIM_AVANS: int = int(CONFIGURATIE_HMS["programari"]["luni_maxim_avans"])
LUNGIME_MINIMA_MOTIV: int = int(CONFIGURATIE_HMS["programari"]["lungime_minima_motiv"])


# =====================================================================
# Formatare și normalizare nume pacienți
# =====================================================================
def _curata_spatii(valoare: str) -> str:
    """Elimină spațiile de la capete și comprimă spațiile multiple interne."""
    return " ".join(valoare.strip().split())


def formateaza_nume_familie(nume_familie: str) -> str:
    """Formatează numele de familie integral cu majuscule."""
    return _curata_spatii(nume_familie).upper()


def _capitalizeaza_cuvant_compus(segment: str) -> str:
    """Capitalizează doar prima literă a fiecărui subsegment (ex. 'ana-maria' -> 'Ana-Maria')."""
    parti: list[str] = re.split(r"([-'])", segment.lower())
    return "".join(
        parte.capitalize() if parte and parte not in ("-", "'") else parte
        for parte in parti
    )


def formateaza_prenume_sau_mijloc(valoare: str) -> str:
    """Formatează prenumele/numele mijlociu: prima literă majusculă, restul minuscule."""
    curat: str = _curata_spatii(valoare)
    if not curat:
        return ""
    return " ".join(_capitalizeaza_cuvant_compus(cuvant) for cuvant in curat.split(" "))


def compune_nume_complet(
    nume_familie: str,
    nume_prenume: str,
    nume_mijloc: str = "",
) -> str:
    """Compune numele complet folosind formatarea standard a părților numelui."""
    fam: str = formateaza_nume_familie(nume_familie)
    pren: str = formateaza_prenume_sau_mijloc(nume_prenume)
    mijl: str = formateaza_prenume_sau_mijloc(nume_mijloc)
    return " ".join(parte for parte in (fam, pren, mijl) if parte)


def _extrage_parti_nume_din_inregistrare(pacient: dict[str, Any]) -> tuple[str, str, str]:
    """Extrage și formatează (nume_familie, nume_prenume, nume_mijloc) chiar și din JSON vechi."""
    complet_raw: str = _curata_spatii(str(pacient.get("nume_complet", "")))
    parti_complet: list[str] = complet_raw.split(" ") if complet_raw else []

    familie_raw: str = _curata_spatii(str(pacient.get("nume_familie", "")))
    if not familie_raw and parti_complet:
        familie_raw = parti_complet[0]

    prenume_raw: str = _curata_spatii(str(pacient.get("nume_prenume", "")))
    mijloc_raw: str = _curata_spatii(str(pacient.get("nume_mijloc", "")))

    if not prenume_raw and len(parti_complet) >= 2:
        prenume_raw = parti_complet[1]
        if not mijloc_raw and len(parti_complet) >= 3:
            mijloc_raw = " ".join(parti_complet[2:])

    return (
        formateaza_nume_familie(familie_raw),
        formateaza_prenume_sau_mijloc(prenume_raw),
        formateaza_prenume_sau_mijloc(mijloc_raw),
    )


def normalizeaza_pacient_prezentare(pacient: Pacient) -> Pacient:
    """Returnează o copie a pacientului cu numele formatat consistent pentru afișare/căutare."""
    fam, pren, mijl = _extrage_parti_nume_din_inregistrare(dict(pacient))
    complet: str = compune_nume_complet(fam, pren, mijl)
    if not complet:
        complet = _curata_spatii(str(pacient.get("nume_complet", "")))

    copie: Pacient = dict(pacient)  # type: ignore[assignment]
    copie["nume_familie"] = fam
    copie["nume_prenume"] = pren
    copie["nume_mijloc"] = mijl
    copie["nume_complet"] = complet
    copie["data_inregistrare"] = _curata_spatii(str(pacient.get("data_inregistrare", "")))
    return copie


def incarca_baza_date(
    cale_fisier: Path = FISIER_IMPLICIT,
    on_avertisment: Any = None,
) -> BazaDateHMS:
    """
    Încarcă datele HMS dintr-un fișier JSON.
    Dacă fișierul nu există, inițializează o structură goală.
    Dacă JSON-ul este corupt, creează un fișier .bak și returnează structura goală.
    """
    if not cale_fisier.exists():
        return structura_goala_hms()

    try:
        continut: str = cale_fisier.read_text(encoding="utf-8")
        if not continut.strip():
            return structura_goala_hms()

        date: Any = json.loads(continut)
        if not isinstance(date, dict):
            raise ValueError("Structura rădăcină JSON trebuie să fie un obiect.")

        pacienti_raw: Any = date.get("pacienti", [])
        programari_raw: Any = date.get("programari", [])
        consultatii_raw: Any = date.get("consultatii", [])

        if (
            not isinstance(pacienti_raw, list)
            or not isinstance(programari_raw, list)
            or not isinstance(consultatii_raw, list)
        ):
            raise ValueError(
                "Câmpurile 'pacienti', 'programari' și 'consultatii' trebuie să fie liste."
            )

        pacienti_normalizati: list[Pacient] = [
            normalizeaza_pacient_prezentare(p) for p in pacienti_raw if isinstance(p, dict)
        ]

        return {
            "pacienti": pacienti_normalizati,
            "programari": programari_raw,
            "consultatii": consultatii_raw,
        }

    except (json.JSONDecodeError, OSError, ValueError) as exc:
        backup_path: Path = cale_fisier.with_suffix(f"{cale_fisier.suffix}.corrupt.bak")
        try:
            shutil.copy2(cale_fisier, backup_path)
        except OSError:
            pass
        mesaj = (
            f"Fișierul '{cale_fisier}' nu a putut fi citit ({exc}). "
            "S-a creat o copie de siguranță (dacă a fost posibil) și s-a pornit cu bază goală."
        )
        if callable(on_avertisment):
            on_avertisment(mesaj)
        return structura_goala_hms()


def salveaza_baza_date(date: BazaDateHMS, cale_fisier: Path = FISIER_IMPLICIT) -> None:
    """
    Salvează structura HMS în fișierul JSON folosind un fișier temporar
    pentru a reduce riscul de corupere la întreruperi neașteptate.
    """
    fisier_temporar: Path = cale_fisier.with_suffix(".tmp")
    try:
        text_json: str = json.dumps(date, indent=2, ensure_ascii=False)
        fisier_temporar.write_text(text_json, encoding="utf-8")
        fisier_temporar.replace(cale_fisier)
    except OSError as exc:
        if fisier_temporar.exists():
            try:
                fisier_temporar.unlink()
            except OSError:
                pass
        raise EroareDomeniuHMS(f"Nu s-a putut salva fișierul JSON '{cale_fisier}': {exc}") from exc


def incarca_nomenclatoare(
    cale_fisier: Path = NOMENCLATOARE_IMPLICIT,
) -> NomenclatoareMedicale:
    """Încarcă nomenclatoarele de diagnostice și medicamente dintr-un fișier JSON."""
    if not cale_fisier.exists():
        raise EroareDomeniuHMS(f"Fișierul de nomenclatoare '{cale_fisier}' nu există.")

    try:
        continut: str = cale_fisier.read_text(encoding="utf-8")
        if not continut.strip():
            raise ValueError("Fișierul de nomenclatoare este gol.")

        date: Any = json.loads(continut)
        if not isinstance(date, dict):
            raise ValueError("Structura rădăcină a nomenclatoarelor trebuie să fie un obiect.")

        diag_raw: Any = date.get("diagnostice", [])
        med_raw: Any = date.get("medicamente", [])

        if not isinstance(diag_raw, list) or not isinstance(med_raw, list):
            raise ValueError("Câmpurile 'diagnostice' și 'medicamente' trebuie să fie liste.")

        diagnostice: list[DiagnosticNomenclator] = []
        for item in diag_raw:
            if isinstance(item, dict):
                cod: str = _curata_spatii(str(item.get("cod", ""))).upper()
                denumire: str = _curata_spatii(str(item.get("denumire", "")))
                sectie: str = _curata_spatii(str(item.get("sectie", "General")))
                if cod and denumire:
                    diagnostice.append({"cod": cod, "denumire": denumire, "sectie": sectie})

        medicamente: list[MedicamentNomenclator] = []
        for item in med_raw:
            if isinstance(item, dict):
                cod_med: str = _curata_spatii(str(item.get("cod", ""))).upper()
                denumire_med: str = _curata_spatii(str(item.get("denumire", "")))
                forma_med: str = _curata_spatii(str(item.get("forma", "")))
                conc_med: str = _curata_spatii(str(item.get("concentratie", "")))
                if cod_med and denumire_med:
                    medicamente.append(
                        {
                            "cod": cod_med,
                            "denumire": denumire_med,
                            "forma": forma_med,
                            "concentratie": conc_med,
                        }
                    )

        if not diagnostice:
            raise ValueError("Nomenclatorul de diagnostice nu conține intrări valide.")
        if not medicamente:
            raise ValueError("Nomenclatorul de medicamente nu conține intrări valide.")

        return {"diagnostice": diagnostice, "medicamente": medicamente}
    except (json.JSONDecodeError, OSError, ValueError) as exc:
        raise EroareDomeniuHMS(
            f"Nu s-au putut încărca nomenclatoarele din '{cale_fisier}': {exc}"
        ) from exc


def gaseste_diagnostic_dupa_cod(
    nomenclatoare: NomenclatoareMedicale,
    cod_diagnostic: str,
) -> DiagnosticNomenclator:
    """Caută un diagnostic în nomenclator după codul său."""
    cod_cautat: str = _curata_spatii(cod_diagnostic).upper()
    diag: DiagnosticNomenclator | None = next(
        (d for d in nomenclatoare["diagnostice"] if d["cod"].upper() == cod_cautat),
        None,
    )
    if diag is None:
        raise EroareDomeniuHMS(f"Diagnosticul cu codul '{cod_cautat}' nu există în nomenclator.")
    return diag


def gaseste_medicament_dupa_cod(
    nomenclatoare: NomenclatoareMedicale,
    cod_medicament: str,
) -> MedicamentNomenclator:
    """Caută un medicament în nomenclator după codul său."""
    cod_cautat: str = _curata_spatii(cod_medicament).upper()
    med: MedicamentNomenclator | None = next(
        (m for m in nomenclatoare["medicamente"] if m["cod"].upper() == cod_cautat),
        None,
    )
    if med is None:
        raise EroareDomeniuHMS(f"Medicamentul cu codul '{cod_cautat}' nu există în nomenclator.")
    return med


def filtreaza_diagnostice_nomenclator(
    nomenclatoare: NomenclatoareMedicale,
    sectie: str = "",
    text_cautare: str = "",
) -> list[DiagnosticNomenclator]:
    """Filtrează diagnosticele după secție și text de căutare (cod sau denumire)."""
    sectie_curata: str = _curata_spatii(sectie).lower()
    cautare_curata: str = _curata_spatii(text_cautare).lower()

    rezultate: list[DiagnosticNomenclator] = []
    for diag in nomenclatoare["diagnostice"]:
        if sectie_curata and sectie_curata != "toate":
            if diag["sectie"].lower() != sectie_curata:
                continue
        if cautare_curata:
            in_cod: bool = cautare_curata in diag["cod"].lower()
            in_den: bool = cautare_curata in diag["denumire"].lower()
            if not (in_cod or in_den):
                continue
        rezultate.append(diag)

    return rezultate


def filtreaza_medicamente_nomenclator(
    nomenclatoare: NomenclatoareMedicale,
    text_cautare: str = "",
) -> list[MedicamentNomenclator]:
    """Filtrează medicamentele după cod, denumire, formă sau concentrație."""
    cautare_curata: str = _curata_spatii(text_cautare).lower()
    if not cautare_curata:
        return list(nomenclatoare["medicamente"])

    rezultate: list[MedicamentNomenclator] = []
    for med in nomenclatoare["medicamente"]:
        campuri: str = " ".join(
            (med["cod"], med["denumire"], med["forma"], med["concentratie"])
        ).lower()
        if cautare_curata in campuri:
            rezultate.append(med)

    return rezultate


def genereaza_urmatorul_id(
    inregistrari: list[Pacient] | list[Programare] | list[Consultatie],
) -> int:
    """Generează următorul ID numeric incremental pe baza maximului existent."""
    if not inregistrari:
        return 1
    return max(item["id"] for item in inregistrari) + 1


# =====================================================================
# Funcții de business (fără input/print sau UI)
# =====================================================================
def normalizeaza_sectie(sectie: str) -> str:
    """Validează și normalizează denumirea secției la forma canonică."""
    sectie_curata: str = sectie.strip()
    sectii_lowercase: dict[str, str] = {s.lower(): s for s in SECTII_DISPONIBILE}
    if sectie_curata.lower() not in sectii_lowercase:
        raise EroareDomeniuHMS(
            f"Secția '{sectie_curata}' nu este validă. Alege dintre: {', '.join(SECTII_DISPONIBILE)}."
        )
    return sectii_lowercase[sectie_curata.lower()]


normaliseaza_sectie = normalizeaza_sectie


def gaseste_pacient_dupa_id(baza: BazaDateHMS, pacient_id: int) -> Pacient:
    """Returnează pacientul normalizat după ID sau ridică EroareDomeniuHMS."""
    pacient: Pacient | None = next(
        (p for p in baza["pacienti"] if p["id"] == pacient_id),
        None,
    )
    if pacient is None:
        raise EroareDomeniuHMS(f"Nu există niciun pacient cu ID-ul {pacient_id}.")
    return normalizeaza_pacient_prezentare(pacient)


def _extrage_data_din_timestamp(valoare: str) -> date | None:
    """Extrage obiectul `date` dintr-un șir de tip 'AAAA-LL-ZZ OO:MM' sau 'AAAA-LL-ZZ'."""
    curat: str = _curata_spatii(valoare)
    if not curat:
        return None
    for fmt in ("%Y-%m-%d %H:%M", "%Y-%m-%d"):
        try:
            return datetime.strptime(curat, fmt).date()
        except ValueError:
            continue
    return None


def filtreaza_si_sorteaza_pacienti(
    baza: BazaDateHMS,
    gen: str = "Toate",
    filtru_data_inregistrare: str = "Toate",
    sorteaza_dupa: str = "nume",
    ordine_desc: bool = False,
    data_referinta: date | None = None,
) -> list[Pacient]:
    """Filtrează și sortează pacienții după gen, interval de înregistrare și câmpul ales."""
    gen_curat: str = _curata_spatii(gen)
    filtru_data_curat: str = _curata_spatii(filtru_data_inregistrare)
    ref_date: date = data_referinta or datetime.now().date()

    rezultat: list[Pacient] = []
    for p_raw in baza.get("pacienti", []):
        p: Pacient = normalizeaza_pacient_prezentare(p_raw)

        if gen_curat and gen_curat.lower() != "toate":
            if p["gen"].lower() != gen_curat.lower():
                continue

        if filtru_data_curat and filtru_data_curat.lower() != "toate":
            data_reg: date | None = _extrage_data_din_timestamp(p.get("data_inregistrare", ""))
            if data_reg is None:
                continue

            if filtru_data_curat == "Astăzi":
                if data_reg != ref_date:
                    continue
            elif filtru_data_curat == "Ultimele 7 zile":
                if not (ref_date - timedelta(days=7) <= data_reg <= ref_date):
                    continue
            elif filtru_data_curat == "Ultimele 30 zile":
                if not (ref_date - timedelta(days=30) <= data_reg <= ref_date):
                    continue

        rezultat.append(p)

    cheie_map = {
        "nume": lambda item: (item["nume_complet"].lower(), item["id"]),
        "gen": lambda item: (item["gen"].lower(), item["nume_complet"].lower(), item["id"]),
        "data_nasterii": lambda item: (
            item["data_nasterii"],
            item["nume_complet"].lower(),
            item["id"],
        ),
        "data_inregistrare": lambda item: (
            item.get("data_inregistrare", ""),
            item["nume_complet"].lower(),
            item["id"],
        ),
    }
    cheie_fn = cheie_map.get(sorteaza_dupa, cheie_map["nume"])
    rezultat.sort(key=cheie_fn, reverse=ordine_desc)
    return rezultat


def cauta_pacienti_dupa_nume(
    baza: BazaDateHMS,
    nume_complet: str = "",
    nume_familie: str = "",
    nume_prenume: str = "",
) -> list[Pacient]:
    """Caută pacienți după potrivire parțială insensibilă la majuscule."""
    cautare_complet: str = _curata_spatii(nume_complet).lower()
    cautare_familie: str = _curata_spatii(nume_familie).lower()
    cautare_prenume: str = _curata_spatii(nume_prenume).lower()

    if not any((cautare_complet, cautare_familie, cautare_prenume)):
        raise EroareDomeniuHMS("Introdu numele complet sau numele de familie / prenumele pacientului.")

    rezultate: list[Pacient] = []
    for p_raw in baza["pacienti"]:
        p: Pacient = normalizeaza_pacient_prezentare(p_raw)
        complet_p: str = p["nume_complet"].lower()
        familie_p: str = p["nume_familie"].lower()
        prenume_p: str = p["nume_prenume"].lower()

        if cautare_complet and cautare_complet not in complet_p:
            continue
        if cautare_familie and cautare_familie not in familie_p:
            continue
        if cautare_prenume and cautare_prenume not in prenume_p:
            continue

        rezultate.append(p)

    return rezultate


def rezolva_pacient_unic_dupa_nume(
    baza: BazaDateHMS,
    nume_complet: str = "",
    nume_familie: str = "",
    nume_prenume: str = "",
) -> Pacient:
    """Returnează un singur pacient după nume sau ridică eroare dacă sunt 0 sau mai multe potriviri."""
    potriviri: list[Pacient] = cauta_pacienti_dupa_nume(
        baza,
        nume_complet=nume_complet,
        nume_familie=nume_familie,
        nume_prenume=nume_prenume,
    )
    if not potriviri:
        raise EroareDomeniuHMS("Nu a fost găsit niciun pacient care să corespundă numelui introdus.")

    if len(potriviri) > 1:
        optiuni: str = "\n".join(
            f"• {p['nume_complet']} — Născut: {p['data_nasterii']} | Tel: {p['telefon']}"
            for p in potriviri
        )
        raise EroareDomeniuHMS(
            f"S-au găsit {len(potriviri)} pacienți cu acest nume. "
            f"Precizează mai detaliat numele complet:\n{optiuni}"
        )

    return potriviri[0]


def rezolva_pacient_programare(
    baza: BazaDateHMS,
    pacient_id_str: str = "",
    nume_complet: str = "",
    nume_familie: str = "",
    nume_prenume: str = "",
) -> Pacient:
    """Identifică pacientul după ID, nume sau ambele (verificând corespondența)."""
    id_curat: str = pacient_id_str.strip()
    are_nume: bool = any(
        _curata_spatii(val) for val in (nume_complet, nume_familie, nume_prenume)
    )

    if id_curat:
        if not id_curat.isdigit() or int(id_curat) <= 0:
            raise EroareDomeniuHMS("ID-ul pacientului trebuie să fie un număr întreg pozitiv.")
        pacient_dupa_id: Pacient = gaseste_pacient_dupa_id(baza, int(id_curat))
        if are_nume:
            pacient_dupa_nume: Pacient = rezolva_pacient_unic_dupa_nume(
                baza,
                nume_complet=nume_complet,
                nume_familie=nume_familie,
                nume_prenume=nume_prenume,
            )
            if pacient_dupa_id["id"] != pacient_dupa_nume["id"]:
                raise EroareDomeniuHMS(
                    f"ID-ul #{pacient_dupa_id['id']} ({pacient_dupa_id['nume_complet']}) "
                    f"nu corespunde pacientului '{pacient_dupa_nume['nume_complet']}'."
                )
        return pacient_dupa_id

    if are_nume:
        return rezolva_pacient_unic_dupa_nume(
            baza,
            nume_complet=nume_complet,
            nume_familie=nume_familie,
            nume_prenume=nume_prenume,
        )

    raise EroareDomeniuHMS(
        "Selectează sau introdu numele pacientului (ori ID-ul acestuia) pentru programare."
    )


def gaseste_programare_dupa_id(baza: BazaDateHMS, programare_id: int) -> Programare:
    """Returnează programarea după ID sau ridică EroareDomeniuHMS."""
    programare: Programare | None = next(
        (pr for pr in baza["programari"] if pr["id"] == programare_id),
        None,
    )
    if programare is None:
        raise EroareDomeniuHMS(f"Nu există nicio programare cu ID-ul {programare_id}.")
    return programare


def valideaza_data(data_str: str) -> str:
    """Validează o dată calendaristică în formatul 'AAAA-LL-ZZ'."""
    curat: str = data_str.strip()
    try:
        dt: datetime = datetime.strptime(curat, "%Y-%m-%d")
    except ValueError as exc:
        raise EroareDomeniuHMS(
            "Data trebuie să respecte formatul AAAA-LL-ZZ (ex: 1990-12-01)."
        ) from exc

    return dt.strftime("%Y-%m-%d")


def data_minima_nastere(data_referinta: date | None = None) -> date:
    """Calculează cea mai veche dată de naștere admisă pe baza vârstei maxime din config."""
    ref: date = data_referinta or datetime.now().date()
    an_minim: int = ref.year - VARSTA_MAXIMA_ANI
    ultima_zi: int = calendar.monthrange(an_minim, ref.month)[1]
    return date(an_minim, ref.month, min(ref.day, ultima_zi))


def valideaza_data_nasterii(data_str: str) -> str:
    """
    Validează data de naștere pentru un pacient:
    - format 'AAAA-LL-ZZ'
    - strict în trecut față de data curentă
    - nu mai veche de limita de vârstă maximă din config_hms.json
    """
    data_normalizata: str = valideaza_data(data_str)
    data_nasterii_dt: date = datetime.strptime(data_normalizata, "%Y-%m-%d").date()
    data_curenta: date = datetime.now().date()

    if data_nasterii_dt >= data_curenta:
        raise EroareDomeniuHMS(
            "Data nașterii trebuie să fie în trecut (înainte de data curentă)."
        )

    limita_minima: date = data_minima_nastere(data_curenta)
    if data_nasterii_dt < limita_minima:
        raise EroareDomeniuHMS(
            f"Data nașterii nu poate fi mai veche de {limita_minima.strftime('%Y-%m-%d')} "
            f"(limită maximă {VARSTA_MAXIMA_ANI} ani)."
        )

    return data_normalizata


def calculeaza_varsta(data_nasterii_str: str, data_referinta: date | None = None) -> int:
    """Calculează vârsta împlinită în ani la data de referință."""
    nastere: date = datetime.strptime(valideaza_data(data_nasterii_str), "%Y-%m-%d").date()
    ref: date = data_referinta or datetime.now().date()
    ani: int = ref.year - nastere.year
    if (ref.month, ref.day) < (nastere.month, nastere.day):
        ani -= 1
    return max(ani, 0)


def _valideaza_si_curata_date_pacient(
    nume_familie: str,
    nume_prenume: str,
    nume_mijloc: str,
    telefon: str,
    data_nasterii: str,
    gen: str,
) -> tuple[str, str, str, str, str, str, str]:
    """Curăță și validează câmpurile unui pacient înainte de creare sau actualizare."""
    nume_familie_curat: str = formateaza_nume_familie(nume_familie)
    nume_prenume_curat: str = formateaza_prenume_sau_mijloc(nume_prenume)
    nume_mijloc_curat: str = formateaza_prenume_sau_mijloc(nume_mijloc)
    telefon_curat: str = _curata_spatii(telefon)
    data_nasterii_curata: str = data_nasterii.strip()
    gen_curat: str = gen.strip()

    if len(nume_familie_curat) < LUNGIME_MINIMA_NUME:
        raise EroareDomeniuHMS(
            f"Numele de familie trebuie să aibă cel puțin {LUNGIME_MINIMA_NUME} caractere."
        )

    if len(nume_prenume_curat) < LUNGIME_MINIMA_NUME:
        raise EroareDomeniuHMS(
            f"Prenumele trebuie să aibă cel puțin {LUNGIME_MINIMA_NUME} caractere."
        )

    cifre_telefon: str = "".join(ch for ch in telefon_curat if ch.isdigit())
    if len(cifre_telefon) < CIFRE_MINIME_TELEFON:
        raise EroareDomeniuHMS(
            f"Numărul de telefon trebuie să conțină cel puțin {CIFRE_MINIME_TELEFON} cifre."
        )

    if len(data_nasterii_curata) != 10:
        raise EroareDomeniuHMS(
            "Data nașterii trebuie să fie în formatul AAAA-LL-ZZ (ex: 1990-05-15)."
        )
    data_nasterii_validata: str = valideaza_data_nasterii(data_nasterii_curata)

    if gen_curat not in ["M", "F", "Alt"]:
        raise EroareDomeniuHMS("Genul trebuie să fie 'M', 'F' sau 'Alt'.")

    nume_complet_curat: str = compune_nume_complet(
        nume_familie_curat,
        nume_prenume_curat,
        nume_mijloc_curat,
    )
    return (
        nume_familie_curat,
        nume_prenume_curat,
        nume_mijloc_curat,
        nume_complet_curat,
        telefon_curat,
        data_nasterii_validata,
        gen_curat,
    )


def inregistreaza_pacient(
    baza: BazaDateHMS,
    nume_familie: str,
    nume_prenume: str,
    nume_mijloc: str,
    telefon: str,
    data_nasterii: str,
    gen: str,
) -> Pacient:
    """Adaugă un pacient nou în baza de date HMS cu numele formatat standard."""
    fam, pren, mijl, complet, tel, dn, g = _valideaza_si_curata_date_pacient(
        nume_familie, nume_prenume, nume_mijloc, telefon, data_nasterii, gen
    )

    pacient_nou: Pacient = {
        "id": genereaza_urmatorul_id(baza["pacienti"]),
        "nume_familie": fam,
        "nume_prenume": pren,
        "nume_mijloc": mijl,
        "nume_complet": complet,
        "telefon": tel,
        "data_nasterii": dn,
        "gen": g,
        "data_inregistrare": datetime.now().strftime("%Y-%m-%d %H:%M"),
    }
    baza["pacienti"].append(pacient_nou)
    return pacient_nou


def actualizeaza_pacient(
    baza: BazaDateHMS,
    pacient_id: int,
    nume_familie: str,
    nume_prenume: str,
    nume_mijloc: str,
    telefon: str,
    data_nasterii: str,
    gen: str,
) -> Pacient:
    """Actualizează datele unui pacient existent, păstrând ID-ul și data înregistrării."""
    fam, pren, mijl, complet, tel, dn, g = _valideaza_si_curata_date_pacient(
        nume_familie, nume_prenume, nume_mijloc, telefon, data_nasterii, gen
    )

    for index, p in enumerate(baza["pacienti"]):
        if p["id"] == pacient_id:
            pacient_actualizat: Pacient = {
                "id": p["id"],
                "nume_familie": fam,
                "nume_prenume": pren,
                "nume_mijloc": mijl,
                "nume_complet": complet,
                "telefon": tel,
                "data_nasterii": dn,
                "gen": g,
                "data_inregistrare": p.get(
                    "data_inregistrare", datetime.now().strftime("%Y-%m-%d %H:%M")
                ),
            }
            baza["pacienti"][index] = pacient_actualizat
            return pacient_actualizat

    raise EroareDomeniuHMS(f"Nu există niciun pacient cu ID-ul {pacient_id}.")


def _adauga_luni(data_baza: date, numar_luni: int) -> date:
    """Adaugă un număr exact de luni calendaristice, ajustând ziua la finalul lunii dacă e cazul."""
    total_luni: int = (data_baza.year * 12 + (data_baza.month - 1)) + numar_luni
    an_nou: int = total_luni // 12
    luna_noua: int = (total_luni % 12) + 1
    ultima_zi_luna: int = calendar.monthrange(an_nou, luna_noua)[1]
    zi_noua: int = min(data_baza.day, ultima_zi_luna)
    return date(an_nou, luna_noua, zi_noua)


def este_zi_lucratoare(data_verificat: date) -> bool:
    """Returnează True dacă ziua este de luni până vineri (0..4)."""
    return data_verificat.weekday() < 5


def valideaza_data_ora(data_ora_str: str) -> str:
    """
    Validează formatul 'YYYY-MM-DD HH:MM' și regulile de programare din config_hms.json:
    - strict în viitor față de momentul curent
    - cel mult `luni_maxim_avans` luni în avans față de data curentă
    - doar în zile lucrătoare (Luni–Vineri)
    - interval orar `ora_deschidere` - `ultima_ora_programare` (inclusiv)
    """
    curat: str = data_ora_str.strip()
    try:
        dt: datetime = datetime.strptime(curat, "%Y-%m-%d %H:%M")
    except ValueError as exc:
        raise EroareDomeniuHMS(
            "Data și ora trebuie să respecte formatul AAAA-LL-ZZ OO:MM (ex: 2026-12-10 10:30)."
        ) from exc

    acum: datetime = datetime.now()
    if dt <= acum:
        raise EroareDomeniuHMS(
            "Data și ora programării trebuie să fie în viitor față de momentul curent."
        )

    data_limita: date = _adauga_luni(acum.date(), LUNI_MAXIM_AVANS)
    if dt.date() > data_limita:
        raise EroareDomeniuHMS(
            f"Programările se pot face cu cel mult {LUNI_MAXIM_AVANS} luni în avans "
            f"(până la {data_limita.strftime('%Y-%m-%d')})."
        )

    if not este_zi_lucratoare(dt.date()):
        raise EroareDomeniuHMS(
            "Programările se pot face doar în zile lucrătoare (Luni–Vineri)."
        )

    ora_aleasa: time = dt.time()
    if ora_aleasa < ORA_DESCHIDERE_CLINICA or ora_aleasa > ULTIMA_ORA_PROGRAMARE:
        raise EroareDomeniuHMS(
            f"Ora programării trebuie să fie în timpul programului clinicii: "
            f"între {ORA_DESCHIDERE_CLINICA.strftime('%H:%M')} și "
            f"{ULTIMA_ORA_PROGRAMARE.strftime('%H:%M')}."
        )

    return dt.strftime("%Y-%m-%d %H:%M")


def creeaza_programare(
    baza: BazaDateHMS,
    pacient_id: int,
    sectie: str,
    data_ora: str,
    motiv: str,
) -> Programare:
    """Creează o programare pentru un pacient existent pe o secție medicală."""
    gaseste_pacient_dupa_id(baza, pacient_id)
    sectie_oficiala: str = normalizeaza_sectie(sectie)
    data_ora_validata: str = valideaza_data_ora(data_ora)

    motiv_curat: str = _curata_spatii(motiv)
    if len(motiv_curat) < LUNGIME_MINIMA_MOTIV:
        raise EroareDomeniuHMS(
            f"Te rog introdu un motiv scurt pentru programare (min. {LUNGIME_MINIMA_MOTIV} caractere)."
        )

    programare_noua: Programare = {
        "id": genereaza_urmatorul_id(baza["programari"]),
        "pacient_id": pacient_id,
        "sectie": sectie_oficiala,
        "data_ora": data_ora_validata,
        "motiv": motiv_curat,
        "status": "Programată",
    }
    baza["programari"].append(programare_noua)
    return programare_noua


def obtine_fisa_pacient(
    baza: BazaDateHMS,
    pacient_id: int,
) -> tuple[Pacient, list[Programare]]:
    """Returnează datele pacientului și lista programărilor sale ordonate cronologic."""
    pacient: Pacient = gaseste_pacient_dupa_id(baza, pacient_id)
    programari_pacient: list[Programare] = [
        prog for prog in baza["programari"] if prog["pacient_id"] == pacient_id
    ]
    programari_pacient.sort(key=lambda item: item["data_ora"])
    return pacient, programari_pacient


def obtine_consultatie_dupa_programare(
    baza: BazaDateHMS,
    programare_id: int,
) -> Consultatie | None:
    """Returnează consultația asociată unei programări, dacă există."""
    consultatii: list[Consultatie] = baza.get("consultatii", [])
    return next((c for c in consultatii if c.get("programare_id") == programare_id), None)


def obtine_consultatii_pacient(
    baza: BazaDateHMS,
    pacient_id: int,
) -> list[Consultatie]:
    """Returnează toate consultațiile unui pacient ordonate cronologic."""
    gaseste_pacient_dupa_id(baza, pacient_id)
    consultatii: list[Consultatie] = [
        c for c in baza.get("consultatii", []) if c.get("pacient_id") == pacient_id
    ]
    consultatii.sort(key=lambda item: item.get("data_ora_consultatie", ""))
    return consultatii


def formateaza_lista_medicamente_prescrise(
    medicamente_prescrise: list[MedicamentPrescris],
) -> list[str]:
    """Formatează lista structurată de medicamente pentru afișare text/PDF."""
    linii: list[str] = []
    for med in medicamente_prescrise:
        dozaj: str = _curata_spatii(str(med.get("dozaj", "")))
        sufix: str = f" — {dozaj}" if dozaj else ""
        linii.append(f"[{med.get('cod', '')}] {med.get('denumire', '')}{sufix}")
    return linii


def salveaza_consultatie_cu_nomenclator(
    baza: BazaDateHMS,
    nomenclatoare: NomenclatoareMedicale,
    programare_id: int,
    simptome: str,
    cod_diagnostic: str,
    medicamente_selectate: list[dict[str, str]],
    recomandari: str,
    finalizeaza: bool = False,
) -> Consultatie:
    """
    Creează sau actualizează consultația folosind exclusiv diagnostice și
    medicamente valide din nomenclatorul JSON.
    """
    programare: Programare = gaseste_programare_dupa_id(baza, programare_id)
    if programare["status"] == "Anulată":
        raise EroareDomeniuHMS("Nu se poate înregistra consultație pentru o programare anulată.")

    pacient: Pacient = gaseste_pacient_dupa_id(baza, programare["pacient_id"])

    simptome_curate: str = simptome.strip()
    recomandari_curate: str = recomandari.strip()
    cod_diag_curat: str = _curata_spatii(cod_diagnostic).upper()

    diagnostic_formatat: str = ""
    if cod_diag_curat:
        diag_obj: DiagnosticNomenclator = gaseste_diagnostic_dupa_cod(
            nomenclatoare, cod_diag_curat
        )
        diagnostic_formatat = f"[{diag_obj['cod']}] {diag_obj['denumire']}"
    elif finalizeaza:
        raise EroareDomeniuHMS(
            "Selectează un diagnostic din nomenclator înainte de a finaliza consultația."
        )

    medicamente_validate: list[MedicamentPrescris] = []
    for item in medicamente_selectate:
        cod_med: str = _curata_spatii(item.get("cod", "")).upper()
        if not cod_med:
            continue
        med_obj: MedicamentNomenclator = gaseste_medicament_dupa_cod(nomenclatoare, cod_med)
        dozaj_curat: str = _curata_spatii(item.get("dozaj", ""))
        medicamente_validate.append(
            {
                "cod": med_obj["cod"],
                "denumire": med_obj["denumire"],
                "dozaj": dozaj_curat,
            }
        )

    if not any((simptome_curate, diagnostic_formatat, medicamente_validate, recomandari_curate, finalizeaza)):
        raise EroareDomeniuHMS(
            "Selectează un diagnostic/medicament din nomenclator sau completează notițele clinice."
        )

    consultatii: list[Consultatie] = baza.setdefault("consultatii", [])
    existent: Consultatie | None = obtine_consultatie_dupa_programare(baza, programare_id)
    acum_str: str = datetime.now().strftime("%Y-%m-%d %H:%M")

    if existent is None:
        consultatie_noua: Consultatie = {
            "id": genereaza_urmatorul_id(consultatii),
            "programare_id": programare_id,
            "pacient_id": pacient["id"],
            "sectie": programare["sectie"],
            "data_ora_consultatie": acum_str,
            "simptome": simptome_curate,
            "cod_diagnostic": cod_diag_curat,
            "diagnostic": diagnostic_formatat,
            "medicamente_prescrise": medicamente_validate,
            "recomandari": recomandari_curate,
            "finalizata": finalizeaza,
        }
        consultatii.append(consultatie_noua)
        consultatie_rezultat = consultatie_noua
    else:
        existent["simptome"] = simptome_curate
        existent["cod_diagnostic"] = cod_diag_curat
        existent["diagnostic"] = diagnostic_formatat
        existent["medicamente_prescrise"] = medicamente_validate
        existent["recomandari"] = recomandari_curate
        existent["data_ora_consultatie"] = acum_str
        if finalizeaza:
            existent["finalizata"] = True
        consultatie_rezultat = existent

    if finalizeaza:
        programare["status"] = "Finalizată"

    return consultatie_rezultat


def salveaza_consultatie(
    baza: BazaDateHMS,
    programare_id: int,
    simptome: str,
    diagnostic: str,
    recomandari: str,
    finalizeaza: bool = False,
    nomenclatoare: NomenclatoareMedicale | None = None,
) -> Consultatie:
    """Wrapper convenabil pentru salvarea consultației folosind un cod/text de diagnostic."""
    nom: NomenclatoareMedicale = (
        nomenclatoare if nomenclatoare is not None else incarca_nomenclatoare()
    )
    diag_curat: str = _curata_spatii(diagnostic)
    cod_diag: str = ""
    if diag_curat:
        match = re.match(r"^\[?([A-Za-z0-9.-]+)\]?", diag_curat)
        cod_diag = match.group(1).upper() if match else diag_curat.upper()

    return salveaza_consultatie_cu_nomenclator(
        baza=baza,
        nomenclatoare=nom,
        programare_id=programare_id,
        simptome=simptome,
        cod_diagnostic=cod_diag,
        medicamente_selectate=[],
        recomandari=recomandari,
        finalizeaza=finalizeaza,
    )


def filtreaza_programari_dupa_sectie(
    baza: BazaDateHMS,
    sectie: str,
) -> list[Programare]:
    """Returnează programările unei secții ordonate cronologic."""
    sectie_oficiala: str = normalizeaza_sectie(sectie)
    filtrate: list[Programare] = [
        prog for prog in baza["programari"] if prog["sectie"] == sectie_oficiala
    ]
    filtrate.sort(key=lambda item: item["data_ora"])
    return filtrate


def anuleaza_programare(
    baza: BazaDateHMS,
    programare_id: int,
) -> Programare:
    """Marchează o programare activă ca 'Anulată'."""
    programare: Programare = gaseste_programare_dupa_id(baza, programare_id)
    if programare["status"] == "Anulată":
        raise EroareDomeniuHMS(f"Programarea #{programare_id} este deja anulată.")
    if programare["status"] == "Finalizată":
        raise EroareDomeniuHMS(f"Programarea #{programare_id} este finalizată și nu poate fi anulată.")

    programare["status"] = "Anulată"
    return programare


def reprogrameaza_programare(
    baza: BazaDateHMS,
    programare_id: int,
    noua_data_ora: str,
) -> Programare:
    """Actualizează data/ora unei programări valide și îi setează statusul 'Reprogramată'."""
    programare: Programare = gaseste_programare_dupa_id(baza, programare_id)
    if programare["status"] == "Anulată":
        raise EroareDomeniuHMS(
            f"Programarea #{programare_id} este anulată și nu poate fi reprogramată direct."
        )
    if programare["status"] == "Finalizată":
        raise EroareDomeniuHMS(
            f"Programarea #{programare_id} este finalizată și nu poate fi reprogramată."
        )

    data_ora_validata: str = valideaza_data_ora(noua_data_ora)
    programare["data_ora"] = data_ora_validata
    programare["status"] = "Reprogramată"
    return programare


def listeaza_nume_pacienti_unice(baza: BazaDateHMS) -> list[str]:
    """Returnează lista alfabetică a numelor complete unice de pacienți."""
    return sorted(
        {
            normalizeaza_pacient_prezentare(p)["nume_complet"]
            for p in baza["pacienti"]
            if normalizeaza_pacient_prezentare(p)["nume_complet"]
        },
        key=str.lower,
    )


def _se_incadreaza_in_interval(
    data_ora_str: str,
    interval: str,
    data_referinta: date,
) -> bool:
    """Verifică dacă data unei programări se încadrează în intervalul selectat."""
    interval_curat: str = _curata_spatii(interval)
    if not interval_curat or interval_curat == "Toate":
        return True

    data_prog: date | None = _extrage_data_din_timestamp(data_ora_str)
    if data_prog is None:
        return False

    if interval_curat == "Ziua curentă":
        return data_prog == data_referinta

    if interval_curat == "Săpt. precedentă + viitoare":
        limita_jos: date = data_referinta - timedelta(days=7)
        limita_sus: date = data_referinta + timedelta(days=7)
        return limita_jos <= data_prog <= limita_sus

    return True


def listeaza_programari_ordonate(
    baza: BazaDateHMS,
    sectie: str = "Toate",
    interval_data: str = "Toate",
    include_anulate: bool = True,
    include_finalizate: bool = True,
    sorteaza_dupa: str = "data",
    ordine_desc: bool = False,
    data_referinta: date | None = None,
) -> list[Programare]:
    """Returnează lista filtrată și ordonată de programări."""
    if sectie == "Toate":
        lista: list[Programare] = list(baza["programari"])
    else:
        lista = filtreaza_programari_dupa_sectie(baza, sectie)

    ref_date: date = data_referinta or datetime.now().date()
    lista = [
        pr for pr in lista if _se_incadreaza_in_interval(pr["data_ora"], interval_data, ref_date)
    ]

    if not include_anulate:
        lista = [pr for pr in lista if pr["status"] != "Anulată"]

    if not include_finalizate:
        lista = [pr for pr in lista if pr["status"] != "Finalizată"]

    mapa_nume: dict[int, str] = {}
    for p_raw in baza["pacienti"]:
        p = normalizeaza_pacient_prezentare(p_raw)
        mapa_nume[p["id"]] = p["nume_complet"].lower()

    if sorteaza_dupa == "nume":
        lista.sort(
            key=lambda item: (
                mapa_nume.get(item["pacient_id"], ""),
                item["data_ora"],
                item["id"],
            ),
            reverse=ordine_desc,
        )
    elif sorteaza_dupa == "sectie":
        lista.sort(
            key=lambda item: (
                item["sectie"].lower(),
                item["data_ora"],
                item["id"],
            ),
            reverse=ordine_desc,
        )
    elif sorteaza_dupa == "status":
        lista.sort(
            key=lambda item: (
                item["status"].lower(),
                item["data_ora"],
                item["id"],
            ),
            reverse=ordine_desc,
        )
    else:
        lista.sort(
            key=lambda item: (item["data_ora"], item["id"]),
            reverse=ordine_desc,
        )

    return lista


def construieste_rezumat_consultatie(
    baza: BazaDateHMS,
    programare_id: int,
) -> str:
    """Construiește rezumatul concis al pacientului și programării pentru ecranul de consultație."""
    pr: Programare = gaseste_programare_dupa_id(baza, programare_id)
    pacient: Pacient = gaseste_pacient_dupa_id(baza, pr["pacient_id"])
    varsta: int = calculeaza_varsta(pacient["data_nasterii"])

    return (
        f"Pacient: {pacient['nume_complet']} ({varsta} ani, "
        f"Gen: {pacient['gen']}, Tel: {pacient['telefon']})  |  "
        f"Secție: {pr['sectie']}  |  Status: {pr['status']}\n"
        f"Motiv programare: {pr['motiv']}"
    )


def construieste_text_fisa_pacient(
    baza: BazaDateHMS,
    nume_complet: str = "",
    nume_familie: str = "",
    nume_prenume: str = "",
) -> str:
    """Construiește textul complet al fișei pacientului (date, programări și consultații)."""
    pacient_gasit: Pacient = rezolva_pacient_unic_dupa_nume(
        baza,
        nume_complet=nume_complet,
        nume_familie=nume_familie,
        nume_prenume=nume_prenume,
    )
    pacient, programari = obtine_fisa_pacient(baza, pacient_gasit["id"])
    consultatii: list[Consultatie] = obtine_consultatii_pacient(baza, pacient_gasit["id"])
    varsta: int = calculeaza_varsta(pacient["data_nasterii"])

    linii: list[str] = [
        f"Fișă pacient — {pacient['nume_complet']}",
        f"Nume de familie : {pacient['nume_familie']}",
        f"Prenume         : {pacient['nume_prenume']}",
        f"Nume mijloc     : {pacient['nume_mijloc'] or '-'}",
        f"Telefon         : {pacient['telefon']}",
        f"Data nașterii   : {pacient['data_nasterii']} ({varsta} ani)",
        f"Gen             : {pacient['gen']}",
        f"Înregistrat la  : {pacient['data_inregistrare']}",
        "",
        f"Programări ({len(programari)}):",
    ]

    if not programari:
        linii.append("  - Nu are programări înregistrate.")
    else:
        for pr in programari:
            linii.append(
                f"  - {pr['data_ora']} | Secția: {pr['sectie']} | "
                f"Status: {pr['status']} | Motiv: {pr['motiv']}"
            )

    linii.extend(["", f"Consultații / Notițe clinice ({len(consultatii)}):"])
    if not consultatii:
        linii.append("  - Nu există consultații înregistrate.")
    else:
        for c in consultatii:
            stare_c: str = "Finalizată" if c.get("finalizata") else "În lucru"
            linii.append(
                f"  - {c.get('data_ora_consultatie', '-')} | "
                f"{c.get('sectie', '-')} [{stare_c}]"
            )
            if c.get("simptome"):
                linii.append(f"      Simptome: {c['simptome']}")
            if c.get("diagnostic"):
                linii.append(f"      Diagnostic: {c['diagnostic']}")
            medicamente_prescrise: list[MedicamentPrescris] = c.get("medicamente_prescrise", [])
            if medicamente_prescrise:
                linii.append("      Medicamente din nomenclator:")
                for med_linie in formateaza_lista_medicamente_prescrise(medicamente_prescrise):
                    linii.append(f"        * {med_linie}")
            if c.get("recomandari"):
                linii.append(f"      Recomandări / Tratament: {c['recomandari']}")

    return "\n".join(linii)