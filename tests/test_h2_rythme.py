"""Tests des mesures de rythme journalier (H2)."""
import pytest
from traitement import h2_rythme as h2


def test_cv_nul_si_distribution_parfaitement_plate():
    assert h2.coefficient_variation([100] * 24) == pytest.approx(0.0)


def test_cv_eleve_si_tout_se_concentre_sur_une_heure():
    effectifs = [0] * 23 + [2400]
    assert h2.coefficient_variation(effectifs) > 4


def test_cv_sur_distribution_vide():
    assert h2.coefficient_variation([0] * 24) == 0.0


def test_cv_croit_avec_le_contraste():
    plat = h2.coefficient_variation([100, 100, 100, 100])
    contraste = h2.coefficient_variation([10, 190, 10, 190])
    assert contraste > plat


def test_khi2_nul_sur_distribution_uniforme():
    resultat = h2.khi2_uniforme([100] * 24)
    assert resultat["khi2"] == pytest.approx(0.0)
    assert resultat["ddl"] == 23


def test_khi2_eleve_sur_distribution_concentree():
    resultat = h2.khi2_uniforme([0] * 23 + [2400])
    assert resultat["khi2"] > 1000


def test_khi2_sur_effectifs_nuls():
    assert h2.khi2_uniforme([0] * 24)["khi2"] == 0.0
