"""Tests des calculs geographiques et temporels (supports de H2 et H3)."""
from datetime import datetime
from noyau import utils_geo


def test_distance_nulle_entre_un_point_et_lui_meme():
    assert utils_geo.haversine_km(36.7, 3.2, 36.7, 3.2) == 0


def test_distance_alger_paris():
    # Alger (36.75 N, 3.06 E) -> Paris (48.85 N, 2.35 E) : environ 1345 km
    d = utils_geo.haversine_km(36.75, 3.06, 48.85, 2.35)
    assert 1300 < d < 1400


def test_distance_symetrique():
    aller = utils_geo.haversine_km(36.75, 3.06, 48.85, 2.35)
    retour = utils_geo.haversine_km(48.85, 2.35, 36.75, 3.06)
    assert abs(aller - retour) < 0.001


def test_distance_antipodale_proche_de_la_demi_circonference():
    # Deux points opposes sur l'equateur : environ 20 015 km
    d = utils_geo.haversine_km(0, 0, 0, 180)
    assert 19900 < d < 20100


def test_heure_locale_sur_le_meridien_de_greenwich():
    # Longitude 0 : heure locale = heure UTC
    assert utils_geo.heure_locale(datetime(2026, 12, 16, 14, 0), 0.0) == 14


def test_heure_locale_a_lest():
    # Longitude 45 E = +3 h
    assert utils_geo.heure_locale(datetime(2026, 12, 16, 14, 0), 45.0) == 17


def test_heure_locale_a_louest():
    # Longitude 75 O = -5 h
    assert utils_geo.heure_locale(datetime(2026, 12, 16, 14, 0), -75.0) == 9


def test_heure_locale_repasse_par_zero():
    # 23 h UTC + 3 h = 2 h le lendemain
    assert utils_geo.heure_locale(datetime(2026, 12, 16, 23, 0), 45.0) == 2


def test_heure_locale_negative_repasse_par_vingt_trois():
    # 1 h UTC - 5 h = 20 h la veille
    assert utils_geo.heure_locale(datetime(2026, 12, 16, 1, 0), -75.0) == 20
