from hms_main import construieste_text_fisa_pacient, incarca_baza_date

baza = incarca_baza_date()
print(construieste_text_fisa_pacient(baza, nume_complet="Nume Prenume"))