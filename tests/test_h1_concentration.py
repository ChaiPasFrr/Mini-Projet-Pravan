"""Tests des mesures de concentration (H1)."""
import pytest
from traitement import h1_concentration as h1


def test_gini_nul_si_parfaitement_egalitaire():
    assert h1.indice_gini([10, 10, 10, 10]) == pytest.approx(0.0, abs=0.01)


def test_gini_proche_de_un_si_tout_concentre_sur_un_seul():
    # Un acteur prend tout : inegalite maximale
    assert h1.indice_gini([0, 0, 0, 0, 0, 0, 0, 0, 0, 100]) > 0.85


def test_gini_intermediaire():
    g = h1.indice_gini([1, 2, 3, 4, 5, 10, 20, 50])
    assert 0.3 < g < 0.7


def test_gini_insensible_a_lordre():
    assert h1.indice_gini([1, 50, 3]) == pytest.approx(h1.indice_gini([50, 3, 1]))


def test_gini_sur_liste_vide():
    assert h1.indice_gini([]) == 0.0


def test_lorenz_commence_a_zero_et_finit_a_un():
    points = h1.courbe_lorenz([1, 2, 3, 4, 5])
    assert points[0] == {"x": 0.0, "y": 0.0}
    assert points[-1]["x"] == pytest.approx(1.0)
    assert points[-1]["y"] == pytest.approx(1.0)


def test_lorenz_est_croissante():
    points = h1.courbe_lorenz([1, 5, 2, 9, 3])
    ys = [p["y"] for p in points]
    assert ys == sorted(ys)


def test_zipf_detecte_une_loi_de_puissance():
    # Serie construite exactement selon 1/rang : la pente doit valoir -1
    valeurs = [1000.0 / rang for rang in range(1, 51)]
    resultat = h1.pente_zipf(valeurs)
    assert resultat["pente"] == pytest.approx(-1.0, abs=0.05)
    assert resultat["r2"] > 0.99


def test_zipf_sur_serie_uniforme_donne_une_pente_nulle():
    resultat = h1.pente_zipf([100.0] * 30)
    assert abs(resultat["pente"]) < 0.05
