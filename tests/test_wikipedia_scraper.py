"""Tests du scraping Wikipedia (canal scraping)."""
from collecte import wikipedia_scraper as ws

HTML_TRAFIC = """
<table class="wikitable sortable">
  <tr><th>Rank</th><th>Airport</th><th>Code (IATA/ICAO)</th><th>Total passengers</th></tr>
  <tr><td>1</td><td>Hartsfield-Jackson</td><td>ATL/KATL</td><td>104,653,451</td></tr>
  <tr><td>2</td><td>Dubai International</td><td>DXB/OMDB</td><td>92,312,000</td></tr>
  <tr><td>3</td><td>Donnee manquante</td><td>XXX/XXXX</td><td>&#8212;</td></tr>
</table>
"""

HTML_COMPAGNIES = """
<table class="wikitable">
  <tr><th>IATA</th><th>ICAO</th><th>Airline</th><th>Country</th></tr>
  <tr><td>AH</td><td>DAH</td><td>Air Algerie</td><td>Algeria</td></tr>
  <tr><td>AF</td><td>AFR</td><td>Air France</td><td>France</td></tr>
  <tr><td></td><td></td><td>Sans code</td><td>Nulle part</td></tr>
</table>
"""


def test_trafic_extrait_le_code_icao_et_les_passagers():
    lignes = ws.parser_table_trafic(HTML_TRAFIC)
    assert len(lignes) == 2
    assert lignes[0]["ident"] == "KATL"
    assert lignes[0]["passengers"] == 104653451
    assert lignes[0]["rank_world"] == 1


def test_trafic_ignore_les_valeurs_non_numeriques():
    idents = [l["ident"] for l in ws.parser_table_trafic(HTML_TRAFIC)]
    assert "XXXX" not in idents


def test_compagnies_extrait_le_prefixe_icao():
    lignes = ws.parser_table_compagnies(HTML_COMPAGNIES)
    assert {"icao_prefix": "DAH", "iata_code": "AH",
            "name": "Air Algerie", "country": "Algeria"} in lignes


def test_compagnies_ignore_les_lignes_sans_code_icao():
    noms = [l["name"] for l in ws.parser_table_compagnies(HTML_COMPAGNIES)]
    assert "Sans code" not in noms


def test_parsing_tolere_un_html_sans_table():
    assert ws.parser_table_trafic("<p>rien ici</p>") == []
    assert ws.parser_table_compagnies("<p>rien ici</p>") == []
