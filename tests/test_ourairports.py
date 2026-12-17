"""Tests du parsing du CSV OurAirports (canal open data)."""
import csv
from collecte import ourairports

ENTETE = ("id,ident,type,name,latitude_deg,longitude_deg,elevation_ft,continent,"
          "iso_country,iso_region,municipality,scheduled_service,icao_code,iata_code,"
          "gps_code,local_code,home_link,wikipedia_link,keywords")


def ecrire_csv(tmp_path, lignes):
    chemin = tmp_path / "airports.csv"
    chemin.write_text(ENTETE + "\n" + "\n".join(lignes) + "\n", encoding="utf-8")
    return str(chemin)


def test_garde_un_grand_aeroport(tmp_path):
    ligne = ("1,DAAG,large_airport,Houari Boumediene,36.691,3.2154,82,AF,DZ,DZ-16,"
             "Algiers,yes,DAAG,ALG,DAAG,,,,")
    lignes = ourairports.parser_aeroports(ecrire_csv(tmp_path, [ligne]))
    assert len(lignes) == 1
    assert lignes[0][0] == "DAAG"       # ident
    assert lignes[0][1] == "ALG"        # iata_code
    assert lignes[0][8] == "DZ"         # iso_country


def test_ecarte_les_heliports_sans_service_regulier(tmp_path):
    ligne = ("2,XX01,heliport,Petit heliport,10.0,10.0,,AF,DZ,DZ-16,Ailleurs,no,,,,,,,")
    assert ourairports.parser_aeroports(ecrire_csv(tmp_path, [ligne])) == []


def test_garde_un_petit_aeroport_a_service_regulier(tmp_path):
    ligne = ("3,YY02,small_airport,Petit mais desservi,10.0,10.0,,AF,DZ,DZ-16,"
             "Ailleurs,yes,,,,,,,")
    assert len(ourairports.parser_aeroports(ecrire_csv(tmp_path, [ligne]))) == 1


def test_garde_un_petit_aeroport_sans_service_regulier(tmp_path):
    ligne = ("5,WW04,small_airport,Petit sans service regulier,10.0,10.0,,AF,DZ,DZ-16,"
             "Ailleurs,no,,,,,,,")
    assert len(ourairports.parser_aeroports(ecrire_csv(tmp_path, [ligne]))) == 1


def test_ecarte_les_lignes_sans_coordonnees(tmp_path):
    ligne = ("4,ZZ03,large_airport,Sans position,,,,AF,DZ,DZ-16,Ailleurs,yes,,,,,,,")
    assert ourairports.parser_aeroports(ecrire_csv(tmp_path, [ligne])) == []
