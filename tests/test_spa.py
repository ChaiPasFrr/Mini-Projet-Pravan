"""Verifie que la page unique est servie avec ses ressources."""
import os
import pytest
from app import app as application


@pytest.fixture
def client():
    application.config["TESTING"] = True
    with application.test_client() as c:
        yield c


def test_la_page_contient_les_sept_onglets(client):
    html = client.get("/").get_data(as_text=True)
    for onglet in ("apercu", "h1", "h2", "h3", "live", "methodo", "annotations"):
        assert f'data-onglet="{onglet}"' in html


def test_les_bibliotheques_sont_servies_en_local(client):
    html = client.get("/").get_data(as_text=True)
    assert "cdn." not in html and "unpkg" not in html
    assert "vendor/chart.umd.js" in html
    assert "vendor/leaflet.js" in html


def test_les_fichiers_vendor_existent():
    for chemin in ("static/vendor/chart.umd.js", "static/vendor/leaflet.js",
                   "static/vendor/leaflet.css"):
        assert os.path.exists(chemin), f"{chemin} manquant : relancer l'etape 1"


def test_les_scripts_du_projet_sont_references(client):
    html = client.get("/").get_data(as_text=True)
    for script in ("api.js", "charts.js", "map.js", "dashboard.js"):
        assert script in html
