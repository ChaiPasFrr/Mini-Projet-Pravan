"""Tests du CRUD REST sur les annotations."""
import pytest
from app import app as application


@pytest.fixture
def client():
    application.config["TESTING"] = True
    with application.test_client() as c:
        yield c


@pytest.fixture
def annotation(client):
    """Cree une annotation et la supprime a la fin du test."""
    reponse = client.post("/api/annotations", data={
        "scope": "airport", "target": "DAAG",
        "date_debut": "2026-12-01", "date_fin": "2026-12-15",
        "auteur": "test", "texte": "Annotation de test",
    })
    identifiant = reponse.get_json()["id"]
    yield identifiant
    client.delete(f"/api/annotations/{identifiant}")


def test_creation_renvoie_201_et_un_identifiant(client):
    reponse = client.post("/api/annotations", data={
        "scope": "airport", "target": "LFPG", "auteur": "test", "texte": "Essai",
    })
    assert reponse.status_code == 201
    identifiant = reponse.get_json()["id"]
    assert isinstance(identifiant, int)
    client.delete(f"/api/annotations/{identifiant}")


def test_creation_sans_texte_renvoie_400(client):
    assert client.post("/api/annotations", data={"scope": "airport"}).status_code == 400


def test_creation_avec_scope_invalide_renvoie_400(client):
    reponse = client.post("/api/annotations",
                          data={"scope": "galaxie", "texte": "Essai"})
    assert reponse.status_code == 400


def test_lecture_contient_lannotation_creee(client, annotation):
    textes = [a["texte"] for a in client.get("/api/annotations").get_json()]
    assert "Annotation de test" in textes


def test_modification_renvoie_200_et_persiste(client, annotation):
    reponse = client.put(f"/api/annotations/{annotation}", data={
        "scope": "airport", "target": "DAAG", "auteur": "test", "texte": "Texte modifie",
    })
    assert reponse.status_code == 200
    textes = [a["texte"] for a in client.get("/api/annotations").get_json()]
    assert "Texte modifie" in textes


def test_modification_dun_identifiant_absent_renvoie_404(client):
    reponse = client.put("/api/annotations/999999",
                         data={"scope": "airport", "texte": "Fantome"})
    assert reponse.status_code == 404


def test_suppression_renvoie_204(client):
    reponse = client.post("/api/annotations",
                          data={"scope": "period", "texte": "A supprimer"})
    identifiant = reponse.get_json()["id"]
    assert client.delete(f"/api/annotations/{identifiant}").status_code == 204
    textes = [a["texte"] for a in client.get("/api/annotations").get_json()]
    assert "A supprimer" not in textes


def test_suppression_dun_identifiant_absent_renvoie_404(client):
    assert client.delete("/api/annotations/999999").status_code == 404


def test_le_texte_dune_annotation_peut_contenir_des_caracteres_html(client):
    reponse = client.post("/api/annotations", data={
        "scope": "period", "texte": "<script>alert(1)</script>",
    })
    identifiant = reponse.get_json()["id"]
    annotations = client.get("/api/annotations").get_json()
    trouvee = next(a for a in annotations if a["id"] == identifiant)
    assert trouvee["texte"] == "<script>alert(1)</script>"
    client.delete(f"/api/annotations/{identifiant}")
