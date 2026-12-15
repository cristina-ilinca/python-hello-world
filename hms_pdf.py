from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
import re
import textwrap
from typing import Literal

from hms_main import (
    BazaDateHMS,
    CONFIGURATIE_HMS,
    Consultatie,
    EroareDomeniuHMS,
    Pacient,
    Programare,
    calculeaza_varsta,
    formateaza_lista_medicamente_prescrise,
    gaseste_pacient_dupa_id,
    gaseste_programare_dupa_id,
    obtine_consultatie_dupa_programare,
)

_PDF_CFG = CONFIGURATIE_HMS["pdf_consultatie"]
_DIM_PAGINA = _PDF_CFG["dimensiune_pagina"]

# Dimensiuni și margini încărcate din config_hms.json
LARGIME_PAGINA_PT: float = float(_DIM_PAGINA[0])
INALTIME_PAGINA_PT: float = float(_DIM_PAGINA[1])
MARJA_STANGA_PT: float = float(_PDF_CFG["marja_stanga"])
MARJA_DREAPTA_PT: float = float(_PDF_CFG["marja_dreapta"])
MARJA_SUS_PT: float = float(_PDF_CFG["marja_sus"])
MARJA_JOS_PT: float = float(_PDF_CFG["marja_jos"])

MARIME_TITLU_PT: int = int(_PDF_CFG["marime_titlu"])
MARIME_SUBTITLU_PT: int = int(_PDF_CFG["marime_subtitlu"])
MARIME_SECTIUNE_PT: int = int(_PDF_CFG["marime_sectiune"])
MARIME_TEXT_PT: int = int(_PDF_CFG["marime_text"])
MARIME_META_PT: int = int(_PDF_CFG["marime_meta"])
NUME_CLINICA_PDF: str = str(CONFIGURATIE_HMS["clinica"]["nume"])

# Mapare diacritice române la echivalente Latin-1 pentru fonturile standard Type1 (Helvetica)
_DIACRITICE_MAP = str.maketrans(
    {
        "ă": "a",
        "â": "a",
        "î": "i",
        "ș": "s",
        "ş": "s",
        "ț": "t",
        "ţ": "t",
        "Ă": "A",
        "Â": "A",
        "Î": "I",
        "Ș": "S",
        "Ş": "S",
        "Ț": "T",
        "Ţ": "T",
    }
)

StilFontPdf = Literal["normal", "bold"]
AlinierePdf = Literal["left", "center"]


@dataclass(frozen=True)
class ElementPdf:
    """Reprezintă un rând randabil în PDF cu stil tipografic, dimensiune și aliniere."""

    text: str
    font: StilFontPdf = "normal"
    marime: int = MARIME_TEXT_PT
    aliniere: AlinierePdf = "left"
    spatiu_dupa: float = 14.0
    indent_x: float = 0.0


def _text_pdf_sigur(text: str) -> str:
    """Normalizează diacriticele pentru Latin-1 și scapă caracterele speciale din sintaxa PDF."""
    curat = text.translate(_DIACRITICE_MAP).encode("latin-1", errors="replace").decode("latin-1")
    return curat.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")


def _slug_fisier(text: str) -> str:
    """Transformă un nume într-un slug sigur pentru numele fișierului PDF."""
    fara_diacritice = text.translate(_DIACRITICE_MAP).lower()
    slug = re.sub(r"[^a-z0-9]+", "_", fara_diacritice).strip("_")
    return slug or "pacient"


def construieste_nume_fisier_pdf_consultatie(
    baza: BazaDateHMS,
    programare_id: int,
) -> str:
    """Construiește numele implicit al PDF-ului incluzând numele complet al pacientului și ID-ul programării."""
    programare: Programare = gaseste_programare_dupa_id(baza, programare_id)
    pacient: Pacient = gaseste_pacient_dupa_id(baza, programare["pacient_id"])
    slug_pacient = _slug_fisier(str(pacient.get("nume_complet", "")))
    return f"consultatie_{slug_pacient}_prog_{programare['id']}.pdf"


def _estimeaza_latime_text_pt(text: str, marime: int, font: StilFontPdf) -> float:
    """Estimează lățimea în puncte pentru fontul Type1 Helvetica (normal / bold)."""
    text_latin = text.translate(_DIACRITICE_MAP).encode("latin-1", errors="replace").decode("latin-1")
    factor_latime = 0.54 if font == "bold" else 0.50
    return len(text_latin) * marime * factor_latime


def _calculeaza_x_centrat(text: str, marime: int, font: StilFontPdf) -> float:
    """Calculează coordonata X pentru centrarea textului între marginile stânga și dreapta."""
    latime_utila = LARGIME_PAGINA_PT - MARJA_STANGA_PT - MARJA_DREAPTA_PT
    latime_text = _estimeaza_latime_text_pt(text, marime, font)
    offset = max(0.0, (latime_utila - latime_text) / 2.0)
    return MARJA_STANGA_PT + offset


def construieste_linii_pdf_consultatie(
    baza: BazaDateHMS,
    programare_id: int,
) -> list[str]:
    """
    Construiește reprezentarea text a raportului de consultație:
    - fără ID-ul pacientului
    - fără data înregistrării, cu o linie goală înainte de detaliile pacientului
    """
    programare: Programare = gaseste_programare_dupa_id(baza, programare_id)
    pacient: Pacient = gaseste_pacient_dupa_id(baza, programare["pacient_id"])
    consultatie: Consultatie | None = obtine_consultatie_dupa_programare(baza, programare_id)
    if consultatie is None:
        raise EroareDomeniuHMS(
            f"Nu există date de consultație salvate pentru programarea #{programare_id}."
        )

    varsta = calculeaza_varsta(pacient["data_nasterii"])
    stare = "Finalizata" if consultatie.get("finalizata") else "In lucru"

    linii: list[str] = [
        "RAPORT CONSULTATIE MEDICALA",
        f"{NUME_CLINICA_PDF} | Data generarii PDF: {datetime.now().strftime('%Y-%m-%d %H:%M')}",
        "",
        "DETALII PACIENT:",
        f"  Pacient      : {pacient['nume_complet']}",
        f"  Varsta / Gen : {varsta} ani | Gen: {pacient['gen']} | Nascut: {pacient['data_nasterii']}",
        f"  Telefon      : {pacient['telefon']}",
        "-" * 76,
        f"Programare   : #{programare['id']} | Data/Ora: {programare['data_ora']} | Sectie: {programare['sectie']}",
        f"Consultatie  : {consultatie.get('data_ora_consultatie', '-')} | Status: {stare}",
        f"Motiv vizita : {programare['motiv']}",
        "-" * 76,
    ]

    def adauga_sectiune(titlu: str, continut: str) -> None:
        linii.append(titlu)
        if continut.strip():
            for paragraf in continut.strip().splitlines():
                for sublinie in textwrap.wrap(paragraf, width=82) or [""]:
                    linii.append(f"  {sublinie}")
        else:
            linii.append("  -")
        linii.append("")

    adauga_sectiune("SIMPTOME / ANAMNEZA:", str(consultatie.get("simptome", "")))
    adauga_sectiune("DIAGNOSTIC:", str(consultatie.get("diagnostic", "")))

    medicamente = consultatie.get("medicamente_prescrise", [])
    linii.append("MEDICAMENTE PRESCRISE (NOMENCLATOR):")
    if isinstance(medicamente, list) and medicamente:
        for idx, item in enumerate(formateaza_lista_medicamente_prescrise(medicamente), start=1):
            for sublinie in textwrap.wrap(f"{idx}. {item}", width=80):
                linii.append(f"  {sublinie}")
    else:
        linii.append("  -")
    linii.append("")

    adauga_sectiune("RECOMANDARI / INDICATII:", str(consultatie.get("recomandari", "")))
    return linii


def _construieste_elemente_pdf_consultatie(
    baza: BazaDateHMS,
    programare_id: int,
) -> list[ElementPdf]:
    """
    Construiește lista de elemente tipografice pentru PDF:
    - titlu principal centrat, mai mare și Bold
    - linie goală după antet înainte de detaliile pacientului (fără data înregistrării)
    - fără ID-ul pacientului
    - elemente importante scoase în relief prin font Bold (/F2)
    """
    programare: Programare = gaseste_programare_dupa_id(baza, programare_id)
    pacient: Pacient = gaseste_pacient_dupa_id(baza, programare["pacient_id"])
    consultatie: Consultatie | None = obtine_consultatie_dupa_programare(baza, programare_id)
    if consultatie is None:
        raise EroareDomeniuHMS(
            f"Nu există date de consultație salvate pentru programarea #{programare_id}."
        )

    varsta = calculeaza_varsta(pacient["data_nasterii"])
    stare = "Finalizata" if consultatie.get("finalizata") else "In lucru"
    data_generare = datetime.now().strftime("%Y-%m-%d %H:%M")

    elemente: list[ElementPdf] = [
        ElementPdf(
            NUME_CLINICA_PDF.upper(),
            font="bold",
            marime=MARIME_SUBTITLU_PT,
            aliniere="center",
            spatiu_dupa=15.0,
        ),
        ElementPdf(
            "RAPORT CONSULTATIE MEDICALA",
            font="bold",
            marime=MARIME_TITLU_PT,
            aliniere="center",
            spatiu_dupa=16.0,
        ),
        ElementPdf(
            f"Data generarii PDF: {data_generare}",
            font="normal",
            marime=MARIME_META_PT,
            aliniere="center",
            spatiu_dupa=14.0,
        ),
        # Linie goală înainte de secțiunea cu detaliile pacientului
        ElementPdf(
            "",
            font="normal",
            marime=MARIME_TEXT_PT,
            aliniere="left",
            spatiu_dupa=14.0,
        ),
    ]

    # Secțiunea cu detaliile pacientului (fără ID-ul pacientului și fără data înregistrării)
    elemente.append(
        ElementPdf(
            "DETALII PACIENT",
            font="bold",
            marime=MARIME_SECTIUNE_PT,
            spatiu_dupa=15.0,
        )
    )
    elemente.append(
        ElementPdf(
            f"Pacient: {pacient['nume_complet']}",
            font="bold",
            marime=MARIME_TEXT_PT,
            spatiu_dupa=14.0,
            indent_x=8.0,
        )
    )
    elemente.append(
        ElementPdf(
            f"Varsta: {varsta} ani | Gen: {pacient['gen']} | Data nasterii: {pacient['data_nasterii']}",
            font="normal",
            marime=MARIME_TEXT_PT,
            spatiu_dupa=14.0,
            indent_x=8.0,
        )
    )
    elemente.append(
        ElementPdf(
            f"Telefon: {pacient['telefon']}",
            font="normal",
            marime=MARIME_TEXT_PT,
            spatiu_dupa=16.0,
            indent_x=8.0,
        )
    )

    elemente.append(
        ElementPdf("-" * 86, font="normal", marime=MARIME_META_PT, aliniere="left", spatiu_dupa=16.0)
    )

    # Detalii programare și consultație
    elemente.append(
        ElementPdf(
            f"Programare #{programare['id']} | Data/Ora: {programare['data_ora']} | Sectie: {programare['sectie']}",
            font="bold",
            marime=MARIME_TEXT_PT,
            spatiu_dupa=14.0,
        )
    )
    elemente.append(
        ElementPdf(
            f"Consultatie: {consultatie.get('data_ora_consultatie', '-')} | Status: {stare}",
            font="normal",
            marime=MARIME_TEXT_PT,
            spatiu_dupa=14.0,
        )
    )

    for linie_motiv in textwrap.wrap(f"Motiv vizita: {programare['motiv']}", width=84) or [
        "Motiv vizita: -"
    ]:
        elemente.append(
            ElementPdf(linie_motiv, font="normal", marime=MARIME_TEXT_PT, spatiu_dupa=14.0)
        )

    elemente.append(
        ElementPdf("-" * 86, font="normal", marime=MARIME_META_PT, aliniere="left", spatiu_dupa=18.0)
    )

    # Secțiunea Simptome / Anamneză
    elemente.append(
        ElementPdf(
            "SIMPTOME / ANAMNEZA",
            font="bold",
            marime=MARIME_SECTIUNE_PT,
            spatiu_dupa=15.0,
        )
    )
    simptome_text = str(consultatie.get("simptome", "")).strip()
    if simptome_text:
        for paragraf in simptome_text.splitlines():
            for sublinie in textwrap.wrap(paragraf, width=82) or [""]:
                elemente.append(
                    ElementPdf(
                        sublinie,
                        font="normal",
                        marime=MARIME_TEXT_PT,
                        spatiu_dupa=14.0,
                        indent_x=8.0,
                    )
                )
    else:
        elemente.append(
            ElementPdf("-", font="normal", marime=MARIME_TEXT_PT, spatiu_dupa=14.0, indent_x=8.0)
        )
    elemente.append(ElementPdf("", font="normal", marime=MARIME_TEXT_PT, spatiu_dupa=10.0))

    # Secțiunea Diagnostic (evidențiată prin font Bold)
    elemente.append(
        ElementPdf("DIAGNOSTIC", font="bold", marime=MARIME_SECTIUNE_PT, spatiu_dupa=15.0)
    )
    diagnostic_text = str(consultatie.get("diagnostic", "")).strip()
    if diagnostic_text:
        for paragraf in diagnostic_text.splitlines():
            for sublinie in textwrap.wrap(paragraf, width=80) or [""]:
                elemente.append(
                    ElementPdf(
                        sublinie,
                        font="bold",
                        marime=MARIME_TEXT_PT,
                        spatiu_dupa=14.0,
                        indent_x=8.0,
                    )
                )
    else:
        elemente.append(
            ElementPdf("-", font="normal", marime=MARIME_TEXT_PT, spatiu_dupa=14.0, indent_x=8.0)
        )
    elemente.append(ElementPdf("", font="normal", marime=MARIME_TEXT_PT, spatiu_dupa=10.0))

    # Secțiunea Medicamente prescrise (evidențiată prin font Bold)
    elemente.append(
        ElementPdf(
            "MEDICAMENTE PRESCRISE (NOMENCLATOR)",
            font="bold",
            marime=MARIME_SECTIUNE_PT,
            spatiu_dupa=15.0,
        )
    )
    medicamente = consultatie.get("medicamente_prescrise", [])
    if isinstance(medicamente, list) and medicamente:
        for idx, item in enumerate(formateaza_lista_medicamente_prescrise(medicamente), start=1):
            linii_med = textwrap.wrap(f"{idx}. {item}", width=80)
            for sub_idx, sublinie in enumerate(linii_med):
                elemente.append(
                    ElementPdf(
                        sublinie,
                        font="bold" if sub_idx == 0 else "normal",
                        marime=MARIME_TEXT_PT,
                        spatiu_dupa=14.0,
                        indent_x=8.0,
                    )
                )
    else:
        elemente.append(
            ElementPdf("-", font="normal", marime=MARIME_TEXT_PT, spatiu_dupa=14.0, indent_x=8.0)
        )
    elemente.append(ElementPdf("", font="normal", marime=MARIME_TEXT_PT, spatiu_dupa=10.0))

    # Secțiunea Recomandări / Indicații
    elemente.append(
        ElementPdf(
            "RECOMANDARI / INDICATII",
            font="bold",
            marime=MARIME_SECTIUNE_PT,
            spatiu_dupa=15.0,
        )
    )
    recomandari_text = str(consultatie.get("recomandari", "")).strip()
    if recomandari_text:
        for paragraf in recomandari_text.splitlines():
            for sublinie in textwrap.wrap(paragraf, width=82) or [""]:
                elemente.append(
                    ElementPdf(
                        sublinie,
                        font="normal",
                        marime=MARIME_TEXT_PT,
                        spatiu_dupa=14.0,
                        indent_x=8.0,
                    )
                )
    else:
        elemente.append(
            ElementPdf("-", font="normal", marime=MARIME_TEXT_PT, spatiu_dupa=14.0, indent_x=8.0)
        )

    return elemente


def _imparte_elemente_pe_pagini(
    elemente: list[ElementPdf],
) -> list[list[tuple[ElementPdf, float, float]]]:
    """Împarte elementele în pagini, calculând coordonatele (x, y) și aplicând newline-urile."""
    pagini: list[list[tuple[ElementPdf, float, float]]] = []
    pagina_curenta: list[tuple[ElementPdf, float, float]] = []
    y_curent = INALTIME_PAGINA_PT - MARJA_SUS_PT

    for elem in elemente:
        segmente = elem.text.split("\n")
        for seg_idx, segment in enumerate(segmente):
            este_ultimul_seg = seg_idx == len(segmente) - 1
            spatiu_seg = (
                elem.spatiu_dupa if este_ultimul_seg else max(14.0, float(elem.marime) * 1.4)
            )

            if pagina_curenta and (y_curent - elem.marime) < MARJA_JOS_PT:
                pagini.append(pagina_curenta)
                pagina_curenta = []
                y_curent = INALTIME_PAGINA_PT - MARJA_SUS_PT

            if segment.strip():
                if elem.aliniere == "center":
                    x_coord = _calculeaza_x_centrat(segment, elem.marime, elem.font)
                else:
                    x_coord = MARJA_STANGA_PT + elem.indent_x

                element_randat = ElementPdf(
                    text=segment,
                    font=elem.font,
                    marime=elem.marime,
                    aliniere=elem.aliniere,
                    spatiu_dupa=spatiu_seg,
                    indent_x=elem.indent_x,
                )
                pagina_curenta.append((element_randat, x_coord, y_curent))

            y_curent -= spatiu_seg

    if pagina_curenta or not pagini:
        pagini.append(pagina_curenta)

    return pagini


def genereaza_pdf_consultatie(
    baza: BazaDateHMS,
    programare_id: int,
    cale_iesire: Path,
) -> Path:
    """Generează un fișier PDF valid (PDF 1.4) cu titlu centrat Bold și elemente cheie evidențiate."""
    elemente = _construieste_elemente_pdf_consultatie(baza, programare_id)
    pagini_pozitionate = _imparte_elemente_pe_pagini(elemente)

    obiecte: list[bytes] = []

    def adauga_obiect(data: bytes) -> int:
        obiecte.append(data)
        return len(obiecte)

    catalog_id = adauga_obiect(b"")
    pages_id = adauga_obiect(b"")
    font_normal_id = adauga_obiect(b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>")
    font_bold_id = adauga_obiect(b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold >>")

    page_ids: list[int] = []
    for pagina_iteme in pagini_pozitionate:
        stream_linii: list[str] = ["BT"]
        for elem, x_coord, y_coord in pagina_iteme:
            if not elem.text:
                continue
            cod_font = "/F2" if elem.font == "bold" else "/F1"
            escapat = _text_pdf_sigur(elem.text)
            stream_linii.append(f"{cod_font} {elem.marime} Tf")
            stream_linii.append(f"1 0 0 1 {x_coord:.2f} {y_coord:.2f} Tm")
            stream_linii.append(f"({escapat}) Tj")
        stream_linii.append("ET")

        stream_bytes = "\n".join(stream_linii).encode("latin-1", errors="replace")
        content_id = adauga_obiect(
            f"<< /Length {len(stream_bytes)} >>\nstream\n".encode("latin-1")
            + stream_bytes
            + b"\nendstream"
        )
        page_id = adauga_obiect(
            f"<< /Type /Page /Parent {pages_id} 0 R "
            f"/MediaBox [0 0 {int(LARGIME_PAGINA_PT)} {int(INALTIME_PAGINA_PT)}] "
            f"/Resources << /Font << /F1 {font_normal_id} 0 R /F2 {font_bold_id} 0 R >> >> "
            f"/Contents {content_id} 0 R >>".encode("latin-1")
        )
        page_ids.append(page_id)

    kids_str = " ".join(f"{pid} 0 R" for pid in page_ids)
    obiecte[pages_id - 1] = (
        f"<< /Type /Pages /Kids [{kids_str}] /Count {len(page_ids)} >>".encode("latin-1")
    )
    obiecte[catalog_id - 1] = (
        f"<< /Type /Catalog /Pages {pages_id} 0 R >>".encode("latin-1")
    )

    buffer = bytearray(b"%PDF-1.4\n")
    offseturi: list[int] = [0]
    for idx, obj_bytes in enumerate(obiecte, start=1):
        offseturi.append(len(buffer))
        buffer.extend(f"{idx} 0 obj\n".encode("latin-1"))
        buffer.extend(obj_bytes)
        buffer.extend(b"\nendobj\n")

    xref_offset = len(buffer)
    buffer.extend(f"xref\n0 {len(obiecte) + 1}\n".encode("latin-1"))
    buffer.extend(b"0000000000 65535 f \n")
    for off in offseturi[1:]:
        buffer.extend(f"{off:010d} 00000 n \n".encode("latin-1"))

    buffer.extend(
        f"trailer\n<< /Size {len(obiecte) + 1} /Root {catalog_id} 0 R >>\n"
        f"startxref\n{xref_offset}\n%%EOF\n".encode("latin-1")
    )

    destinatie = (
        cale_iesire
        if cale_iesire.suffix.lower() == ".pdf"
        else cale_iesire.with_suffix(".pdf")
    )
    try:
        destinatie.parent.mkdir(parents=True, exist_ok=True)
        destinatie.write_bytes(bytes(buffer))
    except OSError as exc:
        raise EroareDomeniuHMS(f"Nu s-a putut genera fișierul PDF '{destinatie}': {exc}") from exc

    return destinatie