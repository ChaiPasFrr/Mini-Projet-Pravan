"""Tests de la strategie d'echantillonnage saisonnier."""
from collecte import run_all

MAINTENANT = 1797428978   # 16/12/2026


def test_un_echantillon_par_mois():
    fenetres = run_all.fenetres_saisonnieres(MAINTENANT, nb_mois=12)
    assert len(fenetres) == 12


def test_les_echantillons_sont_espaces_dun_mois():
    fenetres = run_all.fenetres_saisonnieres(MAINTENANT, nb_mois=3)
    ecart = fenetres[0][0] - fenetres[1][0]
    assert 29 * 86400 <= ecart <= 31 * 86400


def test_chaque_echantillon_couvre_une_journee():
    for debut, fin in run_all.fenetres_saisonnieres(MAINTENANT, nb_mois=4):
        assert fin - debut == 86400


def test_aucun_echantillon_ne_depasse_un_an():
    # Au-dela d'un an, l'API renvoie 403 meme authentifie
    for debut, _ in run_all.fenetres_saisonnieres(MAINTENANT, nb_mois=12):
        assert MAINTENANT - debut < 366 * 86400
