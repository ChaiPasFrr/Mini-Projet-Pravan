"""Tests de la validation croisee entre donnees scrapees et donnees collectees."""
import pytest
from app import app as application


@pytest.fixture
def client():
    application.config["TESTING"] = True
    with application.test_client() as c:
        yield c


def test_validation_renvoie_une_correlation(client):
    donnees = client.get("/api/stats/validation").get_json()
    assert "correlation_rangs" in donnees
    assert -1.0 <= donnees["correlation_rangs"] <= 1.0
    assert "nb_aeroports_compares" in donnees


def test_validation_renvoie_les_paires_de_rangs(client):
    donnees = client.get("/api/stats/validation").get_json()
    if donnees["nb_aeroports_compares"] > 0:
        premier = donnees["comparaison"][0]
        assert {"ident", "rang_observe", "rang_officiel", "passagers"} <= set(premier)


def test_top_airlines_respecte_la_limite(client):
    reponse = client.get("/api/stats/top-airlines?limit=5")
    assert reponse.status_code == 200
    assert len(reponse.get_json()) <= 5


def test_top_airlines_refuse_une_limite_invalide(client):
    assert client.get("/api/stats/top-airlines?limit=zero").status_code == 400
