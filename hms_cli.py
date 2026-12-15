from __future__ import annotations

from pathlib import Path

from hms_main import (
    BazaDateHMS,
    EroareDomeniuHMS,
    FISIER_IMPLICIT,
    Pacient,
    Programare,
    SECTII_DISPONIBILE,
    anuleaza_programare,
    creeaza_programare,
    filtreaza_programari_dupa_sectie,
    gaseste_programare_dupa_id,
    incarca_baza_date,
    inregistreaza_pacient,
    obtine_fisa_pacient,
    reprogrameaza_programare,
    salveaza_baza_date,
)


def citeste_id_intreg(mesaj: str) -> int:
    """Citește de la tastatură un ID întreg strict pozitiv, reîncercând la intrări invalide."""
    while True:
        raw: str = input(mesaj).strip()
        try:
            valoare: int = int(raw)
            if valoare <= 0:
                print("Eroare: ID-ul trebuie să fie un număr întreg pozitiv.")
                continue
            return valoare
        except ValueError:
            print("Eroare: Te rog introdu un număr întreg valid.")


def alege_sectie_din_meniu() -> str:
    """Afișează secțiile disponibile și returnează secția aleasă de utilizator."""
    print("\nSecții medicale disponibile:")
    for idx, nume_sectie in enumerate(SECTII_DISPONIBILE, start=1):
        print(f"  {idx}. {nume_sectie}")

    while True:
        alegere: str = input(f"Alege secția (1-{len(SECTII_DISPONIBILE)}): ").strip()
        if alegere.isdigit():
            index_ales: int = int(alegere)
            if 1 <= index_ales <= len(SECTII_DISPONIBILE):
                return SECTII_DISPONIBILE[index_ales - 1]
        print("Opțiune invalidă. Introdu numărul corespunzător secției.")


def listeaza_pacienti_scurt(baza: BazaDateHMS) -> None:
    """Afișează o listă sintetică a pacienților înregistrați."""
    if not baza["pacienti"]:
        print("Nu există pacienți înregistrați încă.")
        return

    print("\nPacienți înregistrați:")
    for p in baza["pacienti"]:
        print(f"  [ID {p['id']}] {p['nume_complet']} — Tel: {p['telefon']}")


def listeaza_programari_scurt(baza: BazaDateHMS) -> None:
    """Afișează o listă sintetică a programărilor ordonate cronologic."""
    if not baza["programari"]:
        print("Nu există programări înregistrate încă.")
        return

    mapa_pacienti: dict[int, str] = {p["id"]: p["nume_complet"] for p in baza["pacienti"]}
    print("\nProgramări existente:")
    for pr in sorted(baza["programari"], key=lambda item: item["data_ora"]):
        nume_pacient: str = mapa_pacienti.get(pr["pacient_id"], f"ID {pr['pacient_id']}")
        print(
            f"  [Prog #{pr['id']}] {pr['data_ora']} | Secția: {pr['sectie']} | "
            f"Pacient: {nume_pacient} | Status: {pr['status']}"
        )


def flux_inregistrare_pacient(baza: BazaDateHMS, cale_fisier: Path) -> None:
    """Execută fluxul CLI de înregistrare a unui pacient nou și persistă modificarea."""
    print("\n--- Înregistrare pacient nou ---")
    nume_familie: str = input("Nume de familie: ")
    nume_prenume: str = input("Prenume: ")
    nume_mijloc: str = input("Nume mijloc (opțional): ")
    telefon: str = input("Telefon: ")
    data_nasterii: str = input("Data nașterii (AAAA-LL-ZZ): ")
    gen: str = input("Gen (M/F/Alt): ")

    pacient: Pacient = inregistreaza_pacient(
        baza, nume_familie, nume_prenume, nume_mijloc, telefon, data_nasterii, gen
    )
    salveaza_baza_date(baza, cale_fisier)
    print(f"Succes: Pacientul '{pacient['nume_complet']}' a fost înregistrat cu ID #{pacient['id']}.")


def flux_programare(baza: BazaDateHMS, cale_fisier: Path) -> None:
    """Execută fluxul CLI de creare a unei programări pe o secție medicală."""
    print("\n--- Programare pacient pe secție ---")
    if not baza["pacienti"]:
        print("Nu există pacienți înregistrați. Înregistrează mai întâi un pacient (opțiunea 1).")
        return

    listeaza_pacienti_scurt(baza)
    pacient_id: int = citeste_id_intreg("Introdu ID-ul pacientului: ")
    sectie: str = alege_sectie_din_meniu()
    data_ora: str = input("Data și ora programării (AAAA-LL-ZZ OO:MM, ex: 2026-12-05 09:30): ")
    motiv: str = input("Motivul consultației / investigației: ")

    programare: Programare = creeaza_programare(baza, pacient_id, sectie, data_ora, motiv)
    salveaza_baza_date(baza, cale_fisier)
    print(
        f"Succes: Programarea #{programare['id']} a fost creată pe secția "
        f"'{programare['sectie']}' la data {programare['data_ora']}."
    )


def flux_vizualizare_pacient(baza: BazaDateHMS) -> None:
    """Afișează în consolă datele de identificare și istoricul programărilor unui pacient."""
    print("\n--- Vizualizare date pacient ---")
    if not baza["pacienti"]:
        print("Nu există pacienți înregistrați în baza de date.")
        return

    listeaza_pacienti_scurt(baza)
    pacient_id: int = citeste_id_intreg("Introdu ID-ul pacientului pentru vizualizare: ")

    pacient, programari = obtine_fisa_pacient(baza, pacient_id)
    print("\n" + "-" * 52)
    print(f"Fișă pacient #{pacient['id']}")
    print(f"  Nume complet      : {pacient['nume_complet']}")
    print(f"  Telefon           : {pacient['telefon']}")
    print(f"  Data nașterii     : {pacient['data_nasterii']}")
    print(f"  Gen               : {pacient['gen']}")
    print(f"  Data înregistrării: {pacient['data_inregistrare']}")
    print("-" * 52)

    if not programari:
        print("  Programări        : Nu are programări înregistrate.")
    else:
        print(f"  Programări ({len(programari)}):")
        for prog in programari:
            print(
                f"    • [Prog #{prog['id']}] Secția: {prog['sectie']} | "
                f"Data/Ora: {prog['data_ora']} | Status: {prog['status']} | "
                f"Motiv: {prog['motiv']}"
            )
    print("-" * 52)


def flux_filtrare_programari_sectie(baza: BazaDateHMS) -> None:
    """Filtrează și afișează programările existente pentru o secție aleasă."""
    print("\n--- Filtrare programări pe secție ---")
    sectie: str = alege_sectie_din_meniu()
    programari: list[Programare] = filtreaza_programari_dupa_sectie(baza, sectie)

    if not programari:
        print(f"Nu există programări înregistrate pe secția '{sectie}'.")
        return

    mapa_pacienti: dict[int, str] = {p["id"]: p["nume_complet"] for p in baza["pacienti"]}
    print(f"\nProgramări pe secția '{sectie}' ({len(programari)}):")
    for prog in programari:
        nume_pacient: str = mapa_pacienti.get(prog["pacient_id"], f"ID {prog['pacient_id']}")
        print(
            f"  • [Prog #{prog['id']}] {prog['data_ora']} | Pacient: {nume_pacient} "
            f"(ID {prog['pacient_id']}) | Status: {prog['status']} | Motiv: {prog['motiv']}"
        )


def flux_gestionare_programare(baza: BazaDateHMS, cale_fisier: Path) -> None:
    """Permite reprogramarea sau anularea unei programări existente."""
    print("\n--- Reprogramare / Anulare programare ---")
    if not baza["programari"]:
        print("Nu există programări înregistrate în baza de date.")
        return

    listeaza_programari_scurt(baza)
    programare_id: int = citeste_id_intreg("Introdu ID-ul programării: ")
    programare_curenta: Programare = gaseste_programare_dupa_id(baza, programare_id)
    print(
        f"Selectată: [Prog #{programare_curenta['id']}] Secția {programare_curenta['sectie']} "
        f"| Actual: {programare_curenta['data_ora']} | Status: {programare_curenta['status']}"
    )

    while True:
        actiune: str = (
            input("Alege acțiunea [r = reprogramare / a = anulare / x = renunță]: ").strip().lower()
        )
        if actiune == "x":
            print("Operațiune anulată de utilizator.")
            return
        if actiune == "a":
            programare_actualizata: Programare = anuleaza_programare(baza, programare_id)
            salveaza_baza_date(baza, cale_fisier)
            print(f"Succes: Programarea #{programare_actualizata['id']} a fost marcată ca 'Anulată'.")
            return
        if actiune == "r":
            noua_data: str = input("Introdu noua dată și oră (AAAA-LL-ZZ OO:MM): ")
            programare_actualizata = reprogrameaza_programare(baza, programare_id, noua_data)
            salveaza_baza_date(baza, cale_fisier)
            print(
                f"Succes: Programarea #{programare_actualizata['id']} a fost reprogramată "
                f"pentru {programare_actualizata['data_ora']}."
            )
            return
        print("Opțiune invalidă. Alege 'r', 'a' sau 'x'.")


def afiseaza_meniu_principal(cale_fisier: Path) -> None:
    """Afișează meniul principal al aplicației CLI."""
    print("\n" + "=" * 56)
    print("     CLINICA HMS — SISTEM MANAGEMENT CLINICI (JSON)")
    print(f"     Fișier date: {cale_fisier}")
    print("=" * 56)
    print("1. Înregistrare pacient")
    print("2. Programare pacient (pe secție)")
    print("3. Vizualizare date pacient")
    print("4. Filtrare programări pe secție")
    print("5. Reprogramare / Anulare programare")
    print("0. Ieșire")
    print("=" * 56)


def ruleaza_hms(cale_fisier: Path = FISIER_IMPLICIT) -> None:
    """Bucla principală a interfeței linie de comandă (CLI)."""
    baza: BazaDateHMS = incarca_baza_date(cale_fisier)

    while True:
        afiseaza_meniu_principal(cale_fisier)
        optiune: str = input("Alege o opțiune (0-5): ").strip()

        try:
            if optiune == "0":
                salveaza_baza_date(baza, cale_fisier)
                print("Datele au fost salvate. La revedere!")
                break
            elif optiune == "1":
                flux_inregistrare_pacient(baza, cale_fisier)
            elif optiune == "2":
                flux_programare(baza, cale_fisier)
            elif optiune == "3":
                flux_vizualizare_pacient(baza)
            elif optiune == "4":
                flux_filtrare_programari_sectie(baza)
            elif optiune == "5":
                flux_gestionare_programare(baza, cale_fisier)
            else:
                print("Opțiune invalidă. Te rog alege o valoare între 0 și 5.")
        except EroareDomeniuHMS as err:
            print(f"Eroare de validare: {err}")
        except OSError as err:
            print(f"Eroare la accesarea discului: {err}")


if __name__ == "__main__":
    try:
        ruleaza_hms()
    except (KeyboardInterrupt, EOFError):
        print("\nAplicația a fost oprită de utilizator. La revedere!")