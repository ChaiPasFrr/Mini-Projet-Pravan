"""Canal API : indicateurs economiques par pays (World Bank).

L'API s'est revelee lente par intermittence lors des tests du 16/12/2026 :
les reponses sont mises en cache sur disque pour qu'un rejeu ne depende pas
de sa disponibilite.
"""
import json
import os
import requests

from noyau import db

BASE_URL = "https://api.worldbank.org/v2/country/all/indicator"
DOSSIER_CACHE = "cache"

INDICATEURS = {
    "gdp_usd": "NY.GDP.MKTP.CD",        # PIB courant en dollars
    "population": "SP.POP.TOTL",
    "gdp_per_capita": "NY.GDP.PCAP.CD",
    "area_km2": "AG.SRF.TOTL.K2",
}


def parser_reponse(payload):
    """Extrait {code_pays_iso2: valeur la plus recente non nulle}.

    L'API renvoie une liste [metadonnees, lignes], chaque pays apparaissant
    une fois par annee, de la plus recente a la plus ancienne.
    """
    resultats = {}
    lignes = payload[1] if len(payload) > 1 else None
    for ligne in lignes or []:
        code = (ligne.get("country") or {}).get("id")
        valeur = ligne.get("value")
        if code and valeur is not None and code not in resultats:
            resultats[code] = float(valeur)
    return resultats


def recuperer_indicateur(code_indicateur):
    """Appelle l'API (ou relit le cache) pour un indicateur donne.

    Un essai supplementaire est tente en cas de timeout, l'API s'etant
    montree intermittente lors des tests precedents.
    """
    os.makedirs(DOSSIER_CACHE, exist_ok=True)
    chemin = os.path.join(DOSSIER_CACHE, f"wb_{code_indicateur}.json")
    if os.path.exists(chemin):
        with open(chemin, encoding="utf-8") as fichier:
            return parser_reponse(json.load(fichier))

    url = f"{BASE_URL}/{code_indicateur}"
    try:
        reponse = requests.get(
            url,
            params={"format": "json", "per_page": 20000, "date": "2018:2024"},
            timeout=120,
        )
    except requests.exceptions.Timeout:
        reponse = requests.get(
            url,
            params={"format": "json", "per_page": 20000, "date": "2018:2024"},
            timeout=120,
        )
    reponse.raise_for_status()
    payload = reponse.json()
    with open(chemin, "w", encoding="utf-8") as fichier:
        json.dump(payload, fichier)
    return parser_reponse(payload)


def charger_pays():
    """Remplit la table country avec les quatre indicateurs."""
    donnees = {nom: recuperer_indicateur(code) for nom, code in INDICATEURS.items()}
    codes = set()
    for valeurs in donnees.values():
        codes.update(valeurs)

    lignes = [
        (
            code,
            donnees["population"].get(code),
            donnees["gdp_usd"].get(code),
            donnees["gdp_per_capita"].get(code),
            donnees["area_km2"].get(code),
        )
        for code in sorted(codes)
        if len(code) == 2
    ]
    db.executemany(
        "INSERT INTO country (iso2, population, gdp_usd, gdp_per_capita, area_km2) "
        "VALUES (%s, %s, %s, %s, %s) "
        "ON DUPLICATE KEY UPDATE population = VALUES(population), "
        "gdp_usd = VALUES(gdp_usd), gdp_per_capita = VALUES(gdp_per_capita), "
        "area_km2 = VALUES(area_km2)",
        lignes,
    )
    db.log_collecte("worldbank", None, None, len(lignes), "ok", "4 indicateurs")
    return len(lignes)


def calculer_centroides():
    """Barycentre des aeroports de chaque pays.

    Sert de point de reference pour la distance inter-pays du modele gravitaire :
    plus representatif du trafic reel que le centre geometrique du territoire,
    puisqu'il est pondere par la ou se trouvent effectivement les aeroports.
    """
    return db.execute(
        "UPDATE country c "
        "JOIN (SELECT iso_country, AVG(latitude) AS lat, AVG(longitude) AS lon "
        "      FROM airport GROUP BY iso_country) a ON a.iso_country = c.iso2 "
        "SET c.centroid_lat = a.lat, c.centroid_lon = a.lon"
    )


if __name__ == "__main__":
    print(f"{charger_pays()} pays charges")
    print(f"{calculer_centroides()} centroides calcules")
