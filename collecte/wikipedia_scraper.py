"""Canal SCRAPING : Wikipedia.

Deux pages : le trafic passagers des plus grands aeroports, et les codes des
compagnies aeriennes. Scraping courtois : User-Agent explicite, temporisation
entre les requetes, et mise en cache des que la collecte a reussi une fois.
"""
import json
import os
import re
import time

import requests
from bs4 import BeautifulSoup

from noyau import db

URL_TRAFIC = "https://en.wikipedia.org/wiki/List_of_busiest_airports_by_passenger_traffic"
URL_COMPAGNIES = "https://en.wikipedia.org/wiki/List_of_airline_codes"
ENTETE = {"User-Agent": "USTHB-PRAVAN-MiniProjet/1.0 (projet academique)"}
DOSSIER_CACHE = "cache"


def recuperer_html(url, nom_cache):
    """Telecharge une page, ou relit le cache si elle a deja ete recuperee."""
    os.makedirs(DOSSIER_CACHE, exist_ok=True)
    chemin = os.path.join(DOSSIER_CACHE, nom_cache)
    if os.path.exists(chemin):
        with open(chemin, encoding="utf-8") as fichier:
            return fichier.read()

    reponse = requests.get(url, headers=ENTETE, timeout=60)
    reponse.raise_for_status()
    time.sleep(1)  # temporisation : on ne martele pas Wikipedia
    with open(chemin, "w", encoding="utf-8") as fichier:
        fichier.write(reponse.text)
    return reponse.text


def _index_colonne(entetes, *mots_cles):
    """Retrouve une colonne par mot-cle plutot que par position.

    Wikipedia reordonne et renomme ses colonnes d'une annee sur l'autre :
    se fier a un index fixe casserait le scraper sans prevenir.
    """
    for i, entete in enumerate(entetes):
        for mot in mots_cles:
            if mot in entete:
                return i
    return None


def _entier(texte):
    """Convertit '104,653,451' en 104653451. Renvoie None si ce n'est pas un nombre."""
    chiffres = re.sub(r"[^\d]", "", texte or "")
    return int(chiffres) if chiffres else None


def parser_table_trafic(html):
    """Extrait le classement des aeroports par trafic passagers."""
    soupe = BeautifulSoup(html, "html.parser")
    resultats = []
    for table in soupe.find_all("table", class_="wikitable"):
        lignes = table.find_all("tr")
        if not lignes:
            continue
        entetes = [c.get_text(" ", strip=True).lower() for c in lignes[0].find_all(["th", "td"])]
        i_code = _index_colonne(entetes, "code", "iata", "icao")
        i_pax = _index_colonne(entetes, "passenger")
        if i_code is None or i_pax is None:
            continue

        for ligne in lignes[1:]:
            cellules = [c.get_text(" ", strip=True) for c in ligne.find_all(["th", "td"])]
            if len(cellules) <= max(i_code, i_pax):
                continue
            # Le code se presente sous la forme "ATL/KATL" : l'ICAO est a droite
            morceaux = cellules[i_code].replace(" ", "").split("/")
            ident = morceaux[-1].upper()
            passagers = _entier(cellules[i_pax])
            rang = _entier(cellules[0])
            if len(ident) == 4 and passagers:
                resultats.append({"ident": ident, "passengers": passagers,
                                  "rank_world": rang})
        if resultats:
            break
    return resultats


def _code_iata(texte):
    """Nettoie le code IATA : certaines lignes portent une note de bas de page
    du type 'OE [ 32 ]' ou un code colle a un autre ('X9 KO'). On retire les
    notes entre crochets puis on ne garde que le premier jeton (le vrai code
    IATA fait 2 ou 3 caracteres)."""
    sans_notes = re.sub(r"\[.*?\]", "", texte or "").strip()
    jeton = sans_notes.split()[0] if sans_notes.split() else ""
    return jeton[:3] or None


def parser_table_compagnies(html):
    """Extrait les codes et noms des compagnies aeriennes."""
    soupe = BeautifulSoup(html, "html.parser")
    resultats, deja_vus = [], set()
    for table in soupe.find_all("table", class_="wikitable"):
        lignes = table.find_all("tr")
        if not lignes:
            continue
        entetes = [c.get_text(" ", strip=True).lower() for c in lignes[0].find_all(["th", "td"])]
        i_icao = _index_colonne(entetes, "icao")
        i_iata = _index_colonne(entetes, "iata")
        i_nom = _index_colonne(entetes, "airline", "name")
        i_pays = _index_colonne(entetes, "country", "region")
        if i_icao is None or i_nom is None:
            continue

        for ligne in lignes[1:]:
            cellules = [c.get_text(" ", strip=True) for c in ligne.find_all(["th", "td"])]
            if len(cellules) <= max(i for i in (i_icao, i_nom, i_iata, i_pays) if i is not None):
                continue
            prefixe = cellules[i_icao].strip().upper()
            if len(prefixe) != 3 or not prefixe.isalpha() or prefixe in deja_vus:
                continue
            deja_vus.add(prefixe)
            resultats.append({
                "icao_prefix": prefixe,
                "iata_code": _code_iata(cellules[i_iata]) if i_iata is not None else None,
                "name": cellules[i_nom][:128],
                "country": (cellules[i_pays][:128] or None) if i_pays is not None else None,
            })
    return resultats


def charger_trafic():
    lignes = parser_table_trafic(recuperer_html(URL_TRAFIC, "wiki_trafic.html"))
    db.executemany(
        "INSERT INTO airport_traffic (airport_ident, year, passengers, rank_world) "
        "VALUES (%s, %s, %s, %s) "
        "ON DUPLICATE KEY UPDATE passengers = VALUES(passengers), "
        "rank_world = VALUES(rank_world)",
        [(l["ident"], 2024, l["passengers"], l["rank_world"]) for l in lignes],
    )
    db.log_collecte("wikipedia_trafic", None, None, len(lignes), "ok", URL_TRAFIC)
    return len(lignes)


def charger_compagnies():
    lignes = parser_table_compagnies(recuperer_html(URL_COMPAGNIES, "wiki_compagnies.html"))
    db.executemany(
        "INSERT INTO airline (icao_prefix, iata_code, name, country) "
        "VALUES (%s, %s, %s, %s) "
        "ON DUPLICATE KEY UPDATE name = VALUES(name)",
        [(l["icao_prefix"], l["iata_code"], l["name"], l["country"]) for l in lignes],
    )
    db.log_collecte("wikipedia_compagnies", None, None, len(lignes), "ok", URL_COMPAGNIES)
    return len(lignes)


if __name__ == "__main__":
    print(f"{charger_trafic()} aeroports avec trafic passagers")
    print(f"{charger_compagnies()} compagnies aeriennes")
