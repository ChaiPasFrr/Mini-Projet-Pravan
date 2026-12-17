"""Tests du parsing de l'API World Bank (canal API)."""
from collecte import worldbank


def test_parser_extrait_la_valeur_la_plus_recente():
    # L'API renvoie [metadonnees, lignes]. Plusieurs annees par pays :
    # on veut la plus recente qui ne soit pas nulle.
    payload = [
        {"page": 1},
        [
            {"countryiso3code": "DZA", "country": {"id": "DZ"}, "date": "2023", "value": None},
            {"countryiso3code": "DZA", "country": {"id": "DZ"}, "date": "2022", "value": 225.0},
            {"countryiso3code": "DZA", "country": {"id": "DZ"}, "date": "2021", "value": 186.0},
        ],
    ]
    assert worldbank.parser_reponse(payload) == {"DZ": 225.0}


def test_parser_gere_plusieurs_pays():
    payload = [
        {"page": 1},
        [
            {"country": {"id": "DZ"}, "date": "2022", "value": 225.0},
            {"country": {"id": "FR"}, "date": "2022", "value": 2780.0},
        ],
    ]
    assert worldbank.parser_reponse(payload) == {"DZ": 225.0, "FR": 2780.0}


def test_parser_ignore_les_valeurs_entierement_nulles():
    payload = [{"page": 1}, [{"country": {"id": "XX"}, "date": "2022", "value": None}]]
    assert worldbank.parser_reponse(payload) == {}


def test_parser_tolere_une_reponse_vide():
    assert worldbank.parser_reponse([{"page": 1}, None]) == {}
    assert worldbank.parser_reponse([{"page": 1}]) == {}
