"""Verifie que la chaine complete tient debout, de la collecte a la restitution."""
import json
import os
import pytest
from noyau import db
from app import app as application


@pytest.fixture
def client():
    application.config["TESTING"] = True
    with application.test_client() as c:
        yield c


def test_les_trois_canaux_ont_collecte():
    """L'enonce impose scraping + API + open data : les trois doivent avoir servi."""
    sources = {l["source"] for l in db.query(
        "SELECT DISTINCT source FROM collect_log WHERE status = 'ok'")}
    assert "ourairports" in sources, "canal open data absent"
    assert "worldbank" in sources, "canal API (indicateurs) absent"
    assert "opensky" in sources, "canal API (vols) absent"
    assert any(s.startswith("wikipedia") for s in sources), "canal scraping absent"


def test_le_volume_de_donnees_est_suffisant():
    nb = db.query("SELECT COUNT(*) AS n FROM flight WHERE is_valid = 1")[0]["n"]
    assert nb > 100000, f"seulement {nb} vols valides : relancer la collecte"


def test_les_trois_analyses_ont_produit_un_resultat():
    for nom in ("h1", "h2", "h3"):
        chemin = os.path.join("traitement", "resultats", f"{nom}.json")
        assert os.path.exists(chemin), f"{nom} non calculee"
        with open(chemin, encoding="utf-8") as fichier:
            assert "validee" in json.load(fichier)


def test_aucun_doublon_de_vol():
    ligne = db.query(
        "SELECT COUNT(*) AS total, COUNT(DISTINCT icao24, first_seen) AS uniques "
        "FROM flight")[0]
    assert ligne["total"] == ligne["uniques"]


def test_tous_les_endpoints_de_lecture_repondent(client):
    chemins = [
        "/api/stats/overview", "/api/stats/top-airports?limit=5",
        "/api/stats/concentration", "/api/stats/hourly?mode=local",
        "/api/stats/gravity", "/api/stats/monthly", "/api/routes?limit=10",
        "/api/airports?limit=10", "/api/collect-log?limit=5", "/api/annotations",
    ]
    for chemin in chemins:
        assert client.get(chemin).status_code == 200, f"{chemin} ne repond pas 200"


def test_les_agregats_sont_a_jour():
    """Un agregat perime donnerait un tableau de bord qui ment."""
    vols = db.query("SELECT COUNT(*) AS n FROM flight WHERE is_valid = 1")[0]["n"]
    agrege = db.query("SELECT SUM(nb_departures) AS n FROM agg_airport_traffic")[0]["n"]
    assert agrege == vols, "relancer traitement.agregats"
