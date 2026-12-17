"""Canal OPEN DATA : referentiel mondial des aeroports (OurAirports).

Source : https://davidmegginson.github.io/ourairports-data/airports.csv
86 551 aeroports, domaine public, sans cle d'API.
"""
import csv
import os
import requests

from noyau import db

URL_CSV = "https://davidmegginson.github.io/ourairports-data/airports.csv"
DOSSIER_BRUT = "donnees_brutes"
CHEMIN_CSV = os.path.join(DOSSIER_BRUT, "airports.csv")

# On garde tous les aeroports a voilure fixe (large/medium/small), quel que soit
# leur statut de service regulier. OpenSky trace toute l'aviation avec transpondeur
# ADS-B (aviation generale incluse : vols prives, ecoles de pilotage, taxis aeriens),
# pas seulement les vols commerciaux programmes : se limiter aux aeroports a service
# regulier ("scheduled_service == yes") exclurait une majorite des codes reellement
# rencontres dans les vols collectes. Les heliports, hydrobases, ballons captifs et
# aeroports fermes restent hors perimetre de l'etude du trafic a voilure fixe.
TYPES_RETENUS = {"large_airport", "medium_airport", "small_airport"}


def telecharger_csv():
    """Telecharge le CSV (12,8 Mo). Non commite : regenerable et trop lourd."""
    os.makedirs(DOSSIER_BRUT, exist_ok=True)
    reponse = requests.get(URL_CSV, timeout=120)
    reponse.raise_for_status()
    with open(CHEMIN_CSV, "wb") as fichier:
        fichier.write(reponse.content)
    return CHEMIN_CSV


def parser_aeroports(chemin_csv):
    """Lit le CSV et renvoie les tuples prets pour l'insertion."""
    retenus = []
    with open(chemin_csv, encoding="utf-8") as fichier:
        for ligne in csv.DictReader(fichier):
            if ligne["type"] not in TYPES_RETENUS:
                continue
            if not ligne["latitude_deg"] or not ligne["longitude_deg"]:
                continue
            retenus.append((
                ligne["ident"],
                ligne["iata_code"] or None,
                ligne["name"][:255],
                ligne["type"],
                float(ligne["latitude_deg"]),
                float(ligne["longitude_deg"]),
                int(ligne["elevation_ft"]) if ligne["elevation_ft"] else None,
                ligne["continent"] or None,
                ligne["iso_country"] or None,
                ligne["municipality"][:128] or None,
                ligne["scheduled_service"],
            ))
    return retenus


def charger_aeroports():
    """Telecharge, parse et remplit la table airport. Renvoie le nombre de lignes."""
    chemin = telecharger_csv()
    lignes = parser_aeroports(chemin)
    db.executemany(
        "INSERT INTO airport (ident, iata_code, name, type, latitude, longitude, "
        "elevation_ft, continent, iso_country, municipality, scheduled_service) "
        "VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s) "
        "ON DUPLICATE KEY UPDATE name = VALUES(name), iata_code = VALUES(iata_code)",
        lignes,
    )
    db.log_collecte("ourairports", None, None, len(lignes), "ok", URL_CSV)
    return len(lignes)


if __name__ == "__main__":
    print(f"{charger_aeroports()} aeroports charges")
