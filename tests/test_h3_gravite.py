"""Tests de la regression gravitaire (H3)."""
import math
import pytest
from traitement import h3_gravite as h3


def test_retrouve_les_coefficients_dun_jeu_synthetique():
    # On fabrique des donnees qui suivent EXACTEMENT le modele :
    # log(F) = 1 + 0.5*log(PIB_i) + 0.5*log(PIB_j) - 1.0*log(d)
    # La regression doit retrouver ces coefficients.
    observations = []
    for pib_i in (100.0, 500.0, 2000.0):
        for pib_j in (150.0, 800.0, 3000.0):
            for distance in (500.0, 2000.0, 8000.0):
                log_f = (1 + 0.5 * math.log(pib_i) + 0.5 * math.log(pib_j)
                         - 1.0 * math.log(distance))
                observations.append({
                    "nb_flights": math.exp(log_f), "gdp_i": pib_i,
                    "gdp_j": pib_j, "distance_km": distance,
                })

    r = h3.regression_gravitaire(observations)
    assert r["a"] == pytest.approx(0.5, abs=0.01)
    assert r["b"] == pytest.approx(0.5, abs=0.01)
    assert r["c"] == pytest.approx(1.0, abs=0.01)
    assert r["r2"] > 0.999


def test_ignore_les_observations_inexploitables():
    observations = [
        {"nb_flights": 100, "gdp_i": 10, "gdp_j": 10, "distance_km": 100},
        {"nb_flights": 0, "gdp_i": 10, "gdp_j": 10, "distance_km": 100},     # 0 vol
        {"nb_flights": 50, "gdp_i": None, "gdp_j": 10, "distance_km": 100},  # PIB absent
        {"nb_flights": 50, "gdp_i": 10, "gdp_j": 10, "distance_km": 0},      # distance nulle
    ]
    assert h3.regression_gravitaire(observations)["nb_observations"] == 1


def test_renvoie_un_resultat_neutre_si_trop_peu_dobservations():
    r = h3.regression_gravitaire([
        {"nb_flights": 10, "gdp_i": 1, "gdp_j": 1, "distance_km": 1}
    ])
    assert r["r2"] == 0.0
    assert r["nb_observations"] == 1


def test_les_points_observe_predit_sont_renvoyes():
    observations = [
        {"nb_flights": 10.0 * i, "gdp_i": 100.0 * i, "gdp_j": 200.0,
         "distance_km": 1000.0}
        for i in range(1, 30)
    ]
    r = h3.regression_gravitaire(observations)
    assert len(r["points"]) > 0
    assert {"observe", "predit"} <= set(r["points"][0])
