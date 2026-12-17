"""Tests de la logique de collecte OpenSky (decoupage, conversion, quota)."""
from collecte import opensky


def test_decoupe_en_fenetres_de_deux_heures():
    fenetres = opensky.decouper_fenetres(0, 7200 * 3)
    assert fenetres == [(0, 7200), (7200, 14400), (14400, 21600)]


def test_la_derniere_fenetre_est_tronquee():
    fenetres = opensky.decouper_fenetres(0, 10000)
    assert fenetres == [(0, 7200), (7200, 10000)]


def test_intervalle_plus_court_quune_fenetre():
    assert opensky.decouper_fenetres(0, 600) == [(0, 600)]


def test_intervalle_vide():
    assert opensky.decouper_fenetres(100, 100) == []


def test_conversion_dun_vol_en_tuple():
    vol = {
        "icao24": "00810b", "callsign": "DAH1234 ",
        "estDepartureAirport": "DAAG", "estArrivalAirport": "LFPG",
        "firstSeen": 1797299436, "lastSeen": 1797306000,
    }
    t = opensky.vol_vers_tuple(vol)
    assert t[0] == "00810b"
    assert t[1] == "DAH1234"          # callsign nettoye des espaces
    assert t[2] == "DAH"              # prefixe compagnie = 3 premieres lettres
    assert t[3] == "DAAG"
    assert t[4] == "LFPG"
    assert t[7] == 6564               # duree en secondes


def test_conversion_tolere_les_champs_manquants():
    t = opensky.vol_vers_tuple({"icao24": "abc123", "firstSeen": 1000, "lastSeen": None})
    assert t[0] == "abc123"
    assert t[1] is None               # pas de callsign
    assert t[2] is None               # donc pas de prefixe
    assert t[7] is None               # duree incalculable


def test_prefixe_ignore_les_callsigns_trop_courts():
    t = opensky.vol_vers_tuple(
        {"icao24": "abc123", "callsign": "N12 ", "firstSeen": 1, "lastSeen": 2})
    assert t[2] is None


def test_quota_insuffisant_detecte():
    assert opensky.quota_insuffisant(29) is True
    assert opensky.quota_insuffisant(30) is False
    assert opensky.quota_insuffisant(4000) is False
