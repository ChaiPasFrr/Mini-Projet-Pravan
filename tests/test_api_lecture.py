"""Tests des endpoints REST de lecture."""
import pytest
from app import app as application


@pytest.fixture
def client():
    application.config["TESTING"] = True
    with application.test_client() as c:
        yield c


def test_la_page_daccueil_sert_la_spa(client):
    reponse = client.get("/")
    assert reponse.status_code == 200
    assert b"<html" in reponse.data.lower()


def test_overview_renvoie_les_compteurs(client):
    reponse = client.get("/api/stats/overview")
    assert reponse.status_code == 200
    donnees = reponse.get_json()
    assert {"nb_vols", "nb_aeroports", "nb_pays", "taux_rejet",
            "periode_debut", "periode_fin"} <= set(donnees)


def test_top_airports_respecte_la_limite(client):
    reponse = client.get("/api/stats/top-airports?limit=5")
    assert reponse.status_code == 200
    assert len(reponse.get_json()) <= 5


def test_top_airports_refuse_une_limite_invalide(client):
    assert client.get("/api/stats/top-airports?limit=abc").status_code == 400
    assert client.get("/api/stats/top-airports?limit=-3").status_code == 400


def test_hourly_accepte_les_deux_modes(client):
    for mode in ("utc", "local"):
        reponse = client.get(f"/api/stats/hourly?mode={mode}")
        assert reponse.status_code == 200
        assert len(reponse.get_json()["effectifs"]) == 24


def test_hourly_refuse_un_mode_inconnu(client):
    assert client.get("/api/stats/hourly?mode=martien").status_code == 400


def test_concentration_renvoie_gini_et_lorenz(client):
    donnees = client.get("/api/stats/concentration").get_json()
    assert "gini" in donnees and "lorenz" in donnees


def test_gravity_renvoie_les_coefficients(client):
    donnees = client.get("/api/stats/gravity").get_json()
    assert {"a", "b", "c", "r2"} <= set(donnees)


def test_airports_filtre_par_pays(client):
    donnees = client.get("/api/airports?country=DZ&limit=10").get_json()
    assert all(a["iso_country"] == "DZ" for a in donnees)


def test_collect_log_est_servi(client):
    assert client.get("/api/collect-log?limit=5").status_code == 200


def test_endpoint_inexistant_renvoie_404(client):
    assert client.get("/api/nexiste-pas").status_code == 404


def test_overview_contient_la_ventilation_des_motifs_de_rejet(client):
    donnees = client.get("/api/stats/overview").get_json()
    assert "motifs_rejet" in donnees
    assert isinstance(donnees["motifs_rejet"], list)
