# Observatoire du trafic aérien — Plan d'implémentation

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Construire un observatoire web du trafic aérien mondial qui collecte des vols réels, les croise avec des référentiels aéroportuaires et économiques, teste trois hypothèses statistiques et restitue le tout dans une application monopage.

**Architecture:** Quatre couches aux responsabilités disjointes — `collecte/` (API OpenSky, open data OurAirports, scraping Wikipedia, API World Bank) écrit dans MySQL ; `traitement/` nettoie, agrège et exécute les trois analyses ; `app.py` expose des services web REST ; `static/` + `templates/` composent la SPA en AJAX. Les agrégats sont pré-calculés en base pour que le tableau de bord réponde instantanément malgré ~1,6 M de vols.

**Tech Stack:** Python 3, Flask, MySQL 8, pymysql, requests, BeautifulSoup4, numpy, pytest (dev), Chart.js + Leaflet (servis en local).

**Spec:** `docs/superpowers/specs/2026-12-16-observatoire-trafic-aerien-design.md`

## Global Constraints

- **Langue du code** : commentaires, noms de variables et de fonctions en **français**, conformément au style des TP du module.
- **Base MySQL** : `db_observatoire`, encodage `utf8mb4`. Connexion `localhost:3306`, utilisateur `root`, mot de passe `pass_root` (identique aux TP7/TP8).
- **Toutes les requêtes SQL sont paramétrées** avec `%s`. Aucune concaténation de chaînes dans une requête — jamais, y compris dans les scripts de collecte.
- **Secrets** : les identifiants OpenSky vivent dans `config.py`, listé dans `.gitignore` dès le premier commit. `config.example.py` documente les clés sans les divulguer.
- **Dépôt < 20 Mo** : aucun CSV brut, cache, dump SQL ou vidéo n'est commité.
- **OpenSky** : un appel `/api/flights/all` coûte **30 crédits**, quota **4 000/jour**, fenêtre de **2 h maximum**, historique sur **1 an**. Le quota se lit dans l'en-tête `X-Rate-Limit-Remaining`.
- **Biais de couverture** : les comparaisons entre périodes se font **en parts**, jamais en volumes absolus.
- **Dépendances** : `flask`, `pymysql`, `requests`, `beautifulsoup4`, `numpy`, `pytest`. N'en ajouter aucune autre sans justification.
- **Tests** : `pytest` depuis la racine du projet. Les tests portent sur la logique pure (calculs, parsing, règles de rejet) ; les fonctions de chargement en base sont vérifiées manuellement par des comptages SQL documentés dans chaque tâche.

---

## Structure des fichiers

| Fichier | Responsabilité |
|---|---|
| `config.example.py` / `config.py` | Identifiants OpenSky et MySQL |
| `schema.sql` | DDL complet des 11 tables |
| `db.py` | Connexion MySQL partagée + helpers `query` / `execute` / `executemany` / `log_collecte` |
| `utils_geo.py` | Distance haversine, heure locale depuis la longitude |
| `collecte/ourairports.py` | Open data — référentiel des aéroports |
| `collecte/worldbank.py` | API — PIB, population, centroïdes pays |
| `collecte/wikipedia_scraper.py` | Scraping — trafic passagers, compagnies |
| `collecte/opensky.py` | API — vols (OAuth2, fenêtres, quota, reprise) |
| `collecte/run_all.py` | Orchestrateur de la collecte |
| `traitement/nettoyage.py` | Règles de rejet, distance des vols |
| `traitement/agregats.py` | Remplissage des 5 tables `agg_*` |
| `traitement/h1_concentration.py` | Lorenz, Gini, Zipf |
| `traitement/h2_rythme.py` | Heure locale vs UTC, coefficient de variation, χ² |
| `traitement/h3_gravite.py` | Régression gravitaire log-log |
| `app.py` | Services web REST uniquement |
| `templates/index.html` | Page unique de la SPA |
| `static/js/api.js` | Appels REST (`fetch`) |
| `static/js/charts.js` | Graphiques Chart.js |
| `static/js/map.js` | Cartes Leaflet |
| `static/js/dashboard.js` | Navigation par onglets et orchestration |
| `static/css/style.css` | Styles |
| `tests/` | Tests pytest de la logique pure |

---

## Task 1 : Socle du projet — configuration, schéma, accès base

**Files:**
- Create: `requirements.txt`, `.gitignore`, `config.example.py`, `config.py`, `schema.sql`, `db.py`
- Test: `tests/test_db.py`

**Interfaces:**
- Consumes: rien (première tâche)
- Produits pour la suite :
  - `db.get_connection() -> pymysql.Connection`
  - `db.query(sql: str, params: tuple = None) -> list[dict]`
  - `db.execute(sql: str, params: tuple = None) -> int`
  - `db.executemany(sql: str, seq: list[tuple]) -> int`
  - `db.log_collecte(source: str, debut, fin, nb_rows: int, status: str, message: str = "") -> None`

- [ ] **Step 1 : Créer les fichiers de configuration et de dépendances**

`requirements.txt` :
```
flask==3.0.3
pymysql==1.1.1
requests==2.32.3
beautifulsoup4==4.12.3
numpy==2.1.1
pytest==8.3.3
```

`.gitignore` :
```
config.py
__pycache__/
*.pyc
.venv/
venv/
cache/
donnees_brutes/
traitement/resultats/
*.csv
*.sql.gz
*.mp4
.DS_Store
```

`config.example.py` :
```python
"""Modele de configuration. Copier en config.py et renseigner les valeurs.
config.py n'est JAMAIS commite (voir .gitignore)."""

# Identifiants OpenSky (compte gratuit, onglet Account > API Client)
OPENSKY_CLIENT_ID = "votre-client-id"
OPENSKY_CLIENT_SECRET = "votre-client-secret"

# Connexion MySQL, identique aux TP7 et TP8
MYSQL_HOST = "localhost"
MYSQL_PORT = 3306
MYSQL_USER = "root"
MYSQL_PASSWORD = "pass_root"
MYSQL_DB = "db_observatoire"
```

`config.py` : copie du modèle avec les vraies valeurs OpenSky, lues depuis le fichier `credentials.json` fourni par l'équipe (`clientId` et `clientSecret`).

- [ ] **Step 2 : Vérifier que config.py est bien ignoré par Git**

Run : `git check-ignore -v config.py`
Expected : la ligne du `.gitignore` qui l'exclut s'affiche. Si la commande ne renvoie rien, **arrêter** et corriger avant tout commit.

- [ ] **Step 3 : Écrire `schema.sql`**

Reprendre intégralement le DDL de la section 4 de la spec (11 tables : `airport`, `country`, `airline`, `airport_traffic`, `flight`, `collect_log`, `annotation`, `agg_airport_traffic`, `agg_hourly`, `agg_country_pair`, `agg_route`, `agg_monthly`), précédé de :

```sql
CREATE DATABASE IF NOT EXISTS db_observatoire
    CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
USE db_observatoire;
```

- [ ] **Step 4 : Créer la base**

Run : `mysql -u root -ppass_root < schema.sql`
Puis : `mysql -u root -ppass_root -e "USE db_observatoire; SHOW TABLES;"`
Expected : **12 tables** listées (les 11 ci-dessus + `agg_monthly`).

- [ ] **Step 5 : Écrire le test d'accès base**

`tests/test_db.py` :
```python
"""Verifie que la couche d'acces a la base fonctionne et que le schema est en place."""
import db


def test_connexion_fonctionne():
    conn = db.get_connection()
    assert conn.open
    conn.close()


def test_les_tables_du_schema_existent():
    noms = {ligne["nom"] for ligne in db.query(
        "SELECT table_name AS nom FROM information_schema.tables "
        "WHERE table_schema = %s", ("db_observatoire",)
    )}
    attendues = {
        "airport", "country", "airline", "airport_traffic", "flight",
        "collect_log", "annotation", "agg_airport_traffic", "agg_hourly",
        "agg_country_pair", "agg_route", "agg_monthly",
    }
    assert attendues.issubset(noms)


def test_query_renvoie_des_dictionnaires():
    lignes = db.query("SELECT 42 AS reponse")
    assert lignes == [{"reponse": 42}]


def test_log_collecte_insere_une_ligne():
    avant = db.query("SELECT COUNT(*) AS n FROM collect_log")[0]["n"]
    db.log_collecte("test", None, None, 7, "ok", "essai")
    apres = db.query("SELECT COUNT(*) AS n FROM collect_log")[0]["n"]
    assert apres == avant + 1
    db.execute("DELETE FROM collect_log WHERE source = %s", ("test",))
```

- [ ] **Step 6 : Lancer le test pour le voir échouer**

Run : `python -m pytest tests/test_db.py -v`
Expected : FAIL avec `ModuleNotFoundError: No module named 'db'`

- [ ] **Step 7 : Écrire `db.py`**

```python
"""Acces MySQL partage par la collecte, le traitement et l'API.

On utilise pymysql directement plutot que flask-mysql : les scripts de collecte
s'executent hors contexte Flask, alors que flask-mysql exige une application
Flask initialisee.
"""
import pymysql
import config


def get_connection():
    """Ouvre une connexion MySQL. Les resultats sortent sous forme de dictionnaires."""
    return pymysql.connect(
        host=config.MYSQL_HOST,
        port=config.MYSQL_PORT,
        user=config.MYSQL_USER,
        password=config.MYSQL_PASSWORD,
        database=config.MYSQL_DB,
        charset="utf8mb4",
        cursorclass=pymysql.cursors.DictCursor,
        autocommit=False,
    )


def query(sql, params=None):
    """Execute un SELECT et renvoie la liste des lignes."""
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute(sql, params or ())
            return cur.fetchall()
    finally:
        conn.close()


def execute(sql, params=None):
    """Execute un INSERT / UPDATE / DELETE et renvoie le nombre de lignes touchees."""
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            nb = cur.execute(sql, params or ())
        conn.commit()
        return nb
    finally:
        conn.close()


def executemany(sql, seq):
    """Insertion par lots : indispensable pour les ~1,6 M de vols.
    Inserer ligne par ligne prendrait des heures la ou un lot prend des minutes."""
    if not seq:
        return 0
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            nb = cur.executemany(sql, seq)
        conn.commit()
        return nb
    finally:
        conn.close()


def log_collecte(source, debut, fin, nb_rows, status, message=""):
    """Trace un appel de collecte. Cette table documente la chaine de collecte
    exigee par le README du mini-projet."""
    execute(
        "INSERT INTO collect_log (source, window_begin, window_end, nb_rows, status, message) "
        "VALUES (%s, %s, %s, %s, %s, %s)",
        (source, debut, fin, nb_rows, status, message[:255]),
    )
```

- [ ] **Step 8 : Lancer les tests**

Run : `python -m pytest tests/test_db.py -v`
Expected : 4 tests PASS

- [ ] **Step 9 : Commit**

```bash
git add requirements.txt .gitignore config.example.py schema.sql db.py tests/test_db.py
git commit -m "feat: socle du projet (schema MySQL, acces base, configuration)"
git status --short
```
Expected : `config.py` **n'apparaît pas** dans le commit ni dans les fichiers non suivis à committer.

---

## Task 2 : Utilitaires géographiques et temporels

**Files:**
- Create: `utils_geo.py`
- Test: `tests/test_utils_geo.py`

**Interfaces:**
- Consumes: rien
- Produits : `utils_geo.haversine_km(lat1, lon1, lat2, lon2) -> float`, `utils_geo.heure_locale(dt_utc: datetime, longitude: float) -> int`

Ces deux fonctions sont le cœur de H2 et H3. Elles sont testées en premier parce qu'une erreur de signe ou d'unité ici fausserait silencieusement les deux analyses.

- [ ] **Step 1 : Écrire les tests**

`tests/test_utils_geo.py` :
```python
"""Tests des calculs geographiques et temporels (supports de H2 et H3)."""
from datetime import datetime
import utils_geo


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
```

- [ ] **Step 2 : Lancer les tests pour les voir échouer**

Run : `python -m pytest tests/test_utils_geo.py -v`
Expected : FAIL avec `ModuleNotFoundError: No module named 'utils_geo'`

- [ ] **Step 3 : Écrire `utils_geo.py`**

```python
"""Calculs geographiques et temporels partages par le traitement."""
import math

RAYON_TERRE_KM = 6371.0


def haversine_km(lat1, lon1, lat2, lon2):
    """Distance orthodromique entre deux points, en kilometres.

    La formule de haversine suit la courbure de la Terre : une difference
    de longitude ne vaut pas la meme distance a l'equateur et pres des poles.
    """
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    d_phi = math.radians(lat2 - lat1)
    d_lambda = math.radians(lon2 - lon1)

    a = (math.sin(d_phi / 2) ** 2
         + math.cos(phi1) * math.cos(phi2) * math.sin(d_lambda / 2) ** 2)
    return 2 * RAYON_TERRE_KM * math.asin(math.sqrt(a))


def heure_locale(dt_utc, longitude):
    """Heure solaire locale (0 a 23) deduite de la longitude.

    La Terre tourne de 15 degres par heure : la longitude donne donc un
    decalage horaire approche, sans dependre d'une base de fuseaux horaires.
    C'est le support de l'hypothese H2.
    """
    decalage = longitude / 15.0
    return int(round(dt_utc.hour + dt_utc.minute / 60.0 + decalage)) % 24
```

- [ ] **Step 4 : Lancer les tests**

Run : `python -m pytest tests/test_utils_geo.py -v`
Expected : 9 tests PASS

- [ ] **Step 5 : Commit**

```bash
git add utils_geo.py tests/test_utils_geo.py
git commit -m "feat: distance haversine et heure locale depuis la longitude"
```

---

## Task 3 : Collecte open data — référentiel des aéroports

**Files:**
- Create: `collecte/__init__.py`, `collecte/ourairports.py`
- Test: `tests/test_ourairports.py`

**Interfaces:**
- Consumes: `db.executemany`, `db.query`, `db.log_collecte`
- Produits : `collecte.ourairports.parser_aeroports(chemin_csv) -> list[tuple]`, `collecte.ourairports.charger_aeroports() -> int`

Cette tâche vient avant la collecte des vols : les vols référencent des aéroports, le
référentiel doit donc exister d'abord.

- [ ] **Step 1 : Écrire le test de parsing**

`tests/test_ourairports.py` :
```python
"""Tests du parsing du CSV OurAirports (canal open data)."""
import csv
from collecte import ourairports

ENTETE = ("id,ident,type,name,latitude_deg,longitude_deg,elevation_ft,continent,"
          "iso_country,iso_region,municipality,scheduled_service,icao_code,iata_code,"
          "gps_code,local_code,home_link,wikipedia_link,keywords")


def ecrire_csv(tmp_path, lignes):
    chemin = tmp_path / "airports.csv"
    chemin.write_text(ENTETE + "\n" + "\n".join(lignes) + "\n", encoding="utf-8")
    return str(chemin)


def test_garde_un_grand_aeroport(tmp_path):
    ligne = ("1,DAAG,large_airport,Houari Boumediene,36.691,3.2154,82,AF,DZ,DZ-16,"
             "Algiers,yes,DAAG,ALG,DAAG,,,,")
    lignes = ourairports.parser_aeroports(ecrire_csv(tmp_path, [ligne]))
    assert len(lignes) == 1
    assert lignes[0][0] == "DAAG"       # ident
    assert lignes[0][1] == "ALG"        # iata_code
    assert lignes[0][8] == "DZ"         # iso_country


def test_ecarte_les_heliports_sans_service_regulier(tmp_path):
    ligne = ("2,XX01,heliport,Petit heliport,10.0,10.0,,AF,DZ,DZ-16,Ailleurs,no,,,,,,,")
    assert ourairports.parser_aeroports(ecrire_csv(tmp_path, [ligne])) == []


def test_garde_un_petit_aeroport_a_service_regulier(tmp_path):
    ligne = ("3,YY02,small_airport,Petit mais desservi,10.0,10.0,,AF,DZ,DZ-16,"
             "Ailleurs,yes,,,,,,,")
    assert len(ourairports.parser_aeroports(ecrire_csv(tmp_path, [ligne]))) == 1


def test_ecarte_les_lignes_sans_coordonnees(tmp_path):
    ligne = ("4,ZZ03,large_airport,Sans position,,,,AF,DZ,DZ-16,Ailleurs,yes,,,,,,,")
    assert ourairports.parser_aeroports(ecrire_csv(tmp_path, [ligne])) == []
```

- [ ] **Step 2 : Lancer le test pour le voir échouer**

Run : `python -m pytest tests/test_ourairports.py -v`
Expected : FAIL avec `ModuleNotFoundError: No module named 'collecte'`

- [ ] **Step 3 : Écrire le module**

Créer `collecte/__init__.py` vide, puis `collecte/ourairports.py` :
```python
"""Canal OPEN DATA : referentiel mondial des aeroports (OurAirports).

Source : https://davidmegginson.github.io/ourairports-data/airports.csv
86 551 aeroports, domaine public, sans cle d'API.
"""
import csv
import os
import requests

import db

URL_CSV = "https://davidmegginson.github.io/ourairports-data/airports.csv"
DOSSIER_BRUT = "donnees_brutes"
CHEMIN_CSV = os.path.join(DOSSIER_BRUT, "airports.csv")

# On ne garde que les aeroports susceptibles d'accueillir des vols commerciaux :
# les 80 000 pistes privees et heliports n'apparaitront jamais dans nos donnees
# de vols et alourdiraient inutilement les jointures.
TYPES_RETENUS = {"large_airport", "medium_airport", "small_airport"}


def telecharger_csv():
    """Telecharge le CSV (12,8 Mo). Non commite : regenerable et trop lourd."""
    os.makedirs(DOSSIER_BRUT, exist_ok=True)
    reponse = requests.get(URL_CSV, timeout=120)
    reponse.raise_for_status()
    with open(CHEMIN_CSV, "wb") as fichier:
        fichier.write(reponse.content)
    return CHEMIN_CSV


def parser_aeroports(chemin_csv):
    """Lit le CSV et renvoie les tuples prets pour l'insertion."""
    retenus = []
    with open(chemin_csv, encoding="utf-8") as fichier:
        for ligne in csv.DictReader(fichier):
            if ligne["type"] not in TYPES_RETENUS:
                continue
            # Un aeroport sans service regulier n'est garde que s'il est "large"
            if ligne["scheduled_service"] != "yes" and ligne["type"] != "large_airport":
                continue
            if not ligne["latitude_deg"] or not ligne["longitude_deg"]:
                continue
            retenus.append((
                ligne["ident"],
                ligne["iata_code"] or None,
                ligne["name"][:255],
                ligne["type"],
                float(ligne["latitude_deg"]),
                float(ligne["longitude_deg"]),
                int(ligne["elevation_ft"]) if ligne["elevation_ft"] else None,
                ligne["continent"] or None,
                ligne["iso_country"] or None,
                ligne["municipality"][:128] or None,
                ligne["scheduled_service"],
            ))
    return retenus


def charger_aeroports():
    """Telecharge, parse et remplit la table airport. Renvoie le nombre de lignes."""
    chemin = telecharger_csv()
    lignes = parser_aeroports(chemin)
    db.executemany(
        "INSERT INTO airport (ident, iata_code, name, type, latitude, longitude, "
        "elevation_ft, continent, iso_country, municipality, scheduled_service) "
        "VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s) "
        "ON DUPLICATE KEY UPDATE name = VALUES(name), iata_code = VALUES(iata_code)",
        lignes,
    )
    db.log_collecte("ourairports", None, None, len(lignes), "ok", URL_CSV)
    return len(lignes)


if __name__ == "__main__":
    print(f"{charger_aeroports()} aeroports charges")
```

- [ ] **Step 4 : Lancer les tests**

Run : `python -m pytest tests/test_ourairports.py -v`
Expected : 4 tests PASS

- [ ] **Step 5 : Charger réellement le référentiel**

Run : `python -m collecte.ourairports`
Expected : un nombre **entre 8 000 et 15 000** aéroports chargés.

Vérification SQL :
```bash
mysql -u root -ppass_root -e "USE db_observatoire; \
  SELECT COUNT(*) AS total FROM airport; \
  SELECT type, COUNT(*) FROM airport GROUP BY type; \
  SELECT ident, name FROM airport WHERE iso_country='DZ' LIMIT 5;"
```
Expected : `DAAG` (Alger) figure parmi les aéroports algériens.

- [ ] **Step 6 : Commit**

```bash
git add collecte/__init__.py collecte/ourairports.py tests/test_ourairports.py
git commit -m "feat: collecte open data du referentiel aeroports (OurAirports)"
```

---

## Task 4 : Collecte API — indicateurs économiques et centroïdes pays

**Files:**
- Create: `collecte/worldbank.py`
- Test: `tests/test_worldbank.py`

**Interfaces:**
- Consumes: `db.executemany`, `db.execute`, `db.log_collecte`, table `airport` remplie (Task 3)
- Produits : `collecte.worldbank.parser_reponse(payload) -> dict[str, float]`, `collecte.worldbank.charger_pays() -> int`, `collecte.worldbank.calculer_centroides() -> int`

Les PIB alimentent H3. Les centroïdes servent à mesurer la distance entre pays dans le
modèle gravitaire.

- [ ] **Step 1 : Écrire les tests**

`tests/test_worldbank.py` :
```python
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
```

- [ ] **Step 2 : Lancer le test pour le voir échouer**

Run : `python -m pytest tests/test_worldbank.py -v`
Expected : FAIL avec `ImportError` / `AttributeError: module has no attribute 'parser_reponse'`

- [ ] **Step 3 : Écrire le module**

```python
"""Canal API : indicateurs economiques par pays (World Bank).

L'API s'est revelee lente par intermittence lors des tests du 16/12/2026 :
les reponses sont mises en cache sur disque pour qu'un rejeu ne depende pas
de sa disponibilite.
"""
import json
import os
import requests

import db

BASE_URL = "https://api.worldbank.org/v2/country/all/indicator"
DOSSIER_CACHE = "cache"

INDICATEURS = {
    "gdp_usd": "NY.GDP.MKTP.CD",        # PIB courant en dollars
    "population": "SP.POP.TOTL",
    "gdp_per_capita": "NY.GDP.PCAP.CD",
    "area_km2": "AG.SRF.TOTL.K2",
}


def parser_reponse(payload):
    """Extrait {code_pays_iso2: valeur la plus recente non nulle}.

    L'API renvoie une liste [metadonnees, lignes], chaque pays apparaissant
    une fois par annee, de la plus recente a la plus ancienne.
    """
    resultats = {}
    lignes = payload[1] if len(payload) > 1 else None
    for ligne in lignes or []:
        code = (ligne.get("country") or {}).get("id")
        valeur = ligne.get("value")
        if code and valeur is not None and code not in resultats:
            resultats[code] = float(valeur)
    return resultats


def recuperer_indicateur(code_indicateur):
    """Appelle l'API (ou relit le cache) pour un indicateur donne."""
    os.makedirs(DOSSIER_CACHE, exist_ok=True)
    chemin = os.path.join(DOSSIER_CACHE, f"wb_{code_indicateur}.json")
    if os.path.exists(chemin):
        with open(chemin, encoding="utf-8") as fichier:
            return parser_reponse(json.load(fichier))

    url = f"{BASE_URL}/{code_indicateur}"
    reponse = requests.get(
        url,
        params={"format": "json", "per_page": 20000, "date": "2018:2024"},
        timeout=120,
    )
    reponse.raise_for_status()
    payload = reponse.json()
    with open(chemin, "w", encoding="utf-8") as fichier:
        json.dump(payload, fichier)
    return parser_reponse(payload)


def charger_pays():
    """Remplit la table country avec les quatre indicateurs."""
    donnees = {nom: recuperer_indicateur(code) for nom, code in INDICATEURS.items()}
    codes = set()
    for valeurs in donnees.values():
        codes.update(valeurs)

    lignes = [
        (
            code,
            donnees["population"].get(code),
            donnees["gdp_usd"].get(code),
            donnees["gdp_per_capita"].get(code),
            donnees["area_km2"].get(code),
        )
        for code in sorted(codes)
        if len(code) == 2
    ]
    db.executemany(
        "INSERT INTO country (iso2, population, gdp_usd, gdp_per_capita, area_km2) "
        "VALUES (%s, %s, %s, %s, %s) "
        "ON DUPLICATE KEY UPDATE population = VALUES(population), "
        "gdp_usd = VALUES(gdp_usd), gdp_per_capita = VALUES(gdp_per_capita), "
        "area_km2 = VALUES(area_km2)",
        lignes,
    )
    db.log_collecte("worldbank", None, None, len(lignes), "ok", "4 indicateurs")
    return len(lignes)


def calculer_centroides():
    """Barycentre des aeroports de chaque pays.

    Sert de point de reference pour la distance inter-pays du modele gravitaire :
    plus representatif du trafic reel que le centre geometrique du territoire,
    puisqu'il est pondere par la ou se trouvent effectivement les aeroports.
    """
    return db.execute(
        "UPDATE country c "
        "JOIN (SELECT iso_country, AVG(latitude) AS lat, AVG(longitude) AS lon "
        "      FROM airport GROUP BY iso_country) a ON a.iso_country = c.iso2 "
        "SET c.centroid_lat = a.lat, c.centroid_lon = a.lon"
    )


if __name__ == "__main__":
    print(f"{charger_pays()} pays charges")
    print(f"{calculer_centroides()} centroides calcules")
```

- [ ] **Step 4 : Lancer les tests**

Run : `python -m pytest tests/test_worldbank.py -v`
Expected : 4 tests PASS

- [ ] **Step 5 : Charger réellement les pays**

Run : `python -m collecte.worldbank`
Expected : ~200 pays chargés, puis ~190 centroïdes calculés.

Vérification SQL :
```bash
mysql -u root -ppass_root -e "USE db_observatoire; \
  SELECT iso2, population, ROUND(gdp_usd/1e9) AS pib_mds, \
         ROUND(centroid_lat,2) AS lat, ROUND(centroid_lon,2) AS lon \
  FROM country WHERE iso2 IN ('DZ','FR','US','AE');"
```
Expected : les quatre pays ont un PIB et un centroïde non nuls ; le centroïde de `DZ`
tombe en Algérie (latitude entre 20 et 38, longitude entre -9 et 12).

- [ ] **Step 6 : Commit**

```bash
git add collecte/worldbank.py tests/test_worldbank.py
git commit -m "feat: collecte API World Bank (PIB, population) et centroides pays"
```

---

## Task 5 : Collecte par scraping — Wikipedia

**Files:**
- Create: `collecte/wikipedia_scraper.py`
- Test: `tests/test_wikipedia_scraper.py`

**Interfaces:**
- Consumes: `db.executemany`, `db.log_collecte`, table `airport` (Task 3)
- Produits : `collecte.wikipedia_scraper.parser_table_trafic(html) -> list[dict]`,
  `collecte.wikipedia_scraper.parser_table_compagnies(html) -> list[dict]`,
  `collecte.wikipedia_scraper.charger_trafic() -> int`, `charger_compagnies() -> int`

C'est le **canal scraping** exigé par l'énoncé. Le parsing est volontairement tolérant :
Wikipedia change ses colonnes sans prévenir, et un scraper rigide casserait en pleine
semaine de rendu.

- [ ] **Step 1 : Écrire les tests**

`tests/test_wikipedia_scraper.py` :
```python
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
```

- [ ] **Step 2 : Lancer le test pour le voir échouer**

Run : `python -m pytest tests/test_wikipedia_scraper.py -v`
Expected : FAIL avec `ModuleNotFoundError` / `AttributeError`

- [ ] **Step 3 : Écrire le module**

```python
"""Canal SCRAPING : Wikipedia.

Deux pages : le trafic passagers des plus grands aeroports, et les codes des
compagnies aeriennes. Scraping courtois : User-Agent explicite, temporisation
entre les requetes, et mise en cache des que la collecte a reussi une fois.
"""
import json
import os
import re
import time

import requests
from bs4 import BeautifulSoup

import db

URL_TRAFIC = "https://en.wikipedia.org/wiki/List_of_busiest_airports_by_passenger_traffic"
URL_COMPAGNIES = "https://en.wikipedia.org/wiki/List_of_airline_codes"
ENTETE = {"User-Agent": "USTHB-PRAVAN-MiniProjet/1.0 (projet academique)"}
DOSSIER_CACHE = "cache"


def recuperer_html(url, nom_cache):
    """Telecharge une page, ou relit le cache si elle a deja ete recuperee."""
    os.makedirs(DOSSIER_CACHE, exist_ok=True)
    chemin = os.path.join(DOSSIER_CACHE, nom_cache)
    if os.path.exists(chemin):
        with open(chemin, encoding="utf-8") as fichier:
            return fichier.read()

    reponse = requests.get(url, headers=ENTETE, timeout=60)
    reponse.raise_for_status()
    time.sleep(1)  # temporisation : on ne martele pas Wikipedia
    with open(chemin, "w", encoding="utf-8") as fichier:
        fichier.write(reponse.text)
    return reponse.text


def _index_colonne(entetes, *mots_cles):
    """Retrouve une colonne par mot-cle plutot que par position.

    Wikipedia reordonne et renomme ses colonnes d'une annee sur l'autre :
    se fier a un index fixe casserait le scraper sans prevenir.
    """
    for i, entete in enumerate(entetes):
        for mot in mots_cles:
            if mot in entete:
                return i
    return None


def _entier(texte):
    """Convertit '104,653,451' en 104653451. Renvoie None si ce n'est pas un nombre."""
    chiffres = re.sub(r"[^\d]", "", texte or "")
    return int(chiffres) if chiffres else None


def parser_table_trafic(html):
    """Extrait le classement des aeroports par trafic passagers."""
    soupe = BeautifulSoup(html, "html.parser")
    resultats = []
    for table in soupe.find_all("table", class_="wikitable"):
        lignes = table.find_all("tr")
        if not lignes:
            continue
        entetes = [c.get_text(" ", strip=True).lower() for c in lignes[0].find_all(["th", "td"])]
        i_code = _index_colonne(entetes, "code", "iata")
        i_pax = _index_colonne(entetes, "passenger")
        if i_code is None or i_pax is None:
            continue

        for ligne in lignes[1:]:
            cellules = [c.get_text(" ", strip=True) for c in ligne.find_all(["th", "td"])]
            if len(cellules) <= max(i_code, i_pax):
                continue
            # Le code se presente sous la forme "ATL/KATL" : l'ICAO est a droite
            morceaux = cellules[i_code].replace(" ", "").split("/")
            ident = morceaux[-1].upper()
            passagers = _entier(cellules[i_pax])
            rang = _entier(cellules[0])
            if len(ident) == 4 and passagers:
                resultats.append({"ident": ident, "passengers": passagers,
                                  "rank_world": rang})
        if resultats:
            break
    return resultats


def parser_table_compagnies(html):
    """Extrait les codes et noms des compagnies aeriennes."""
    soupe = BeautifulSoup(html, "html.parser")
    resultats, deja_vus = [], set()
    for table in soupe.find_all("table", class_="wikitable"):
        lignes = table.find_all("tr")
        if not lignes:
            continue
        entetes = [c.get_text(" ", strip=True).lower() for c in lignes[0].find_all(["th", "td"])]
        i_icao = _index_colonne(entetes, "icao")
        i_iata = _index_colonne(entetes, "iata")
        i_nom = _index_colonne(entetes, "airline", "name")
        i_pays = _index_colonne(entetes, "country", "region")
        if i_icao is None or i_nom is None:
            continue

        for ligne in lignes[1:]:
            cellules = [c.get_text(" ", strip=True) for c in ligne.find_all(["th", "td"])]
            if len(cellules) <= max(i for i in (i_icao, i_nom, i_iata, i_pays) if i is not None):
                continue
            prefixe = cellules[i_icao].strip().upper()
            if len(prefixe) != 3 or not prefixe.isalpha() or prefixe in deja_vus:
                continue
            deja_vus.add(prefixe)
            resultats.append({
                "icao_prefix": prefixe,
                "iata_code": (cellules[i_iata].strip() or None) if i_iata is not None else None,
                "name": cellules[i_nom][:128],
                "country": (cellules[i_pays][:128] or None) if i_pays is not None else None,
            })
    return resultats


def charger_trafic():
    lignes = parser_table_trafic(recuperer_html(URL_TRAFIC, "wiki_trafic.html"))
    db.executemany(
        "INSERT INTO airport_traffic (airport_ident, year, passengers, rank_world) "
        "VALUES (%s, %s, %s, %s) "
        "ON DUPLICATE KEY UPDATE passengers = VALUES(passengers), "
        "rank_world = VALUES(rank_world)",
        [(l["ident"], 2024, l["passengers"], l["rank_world"]) for l in lignes],
    )
    db.log_collecte("wikipedia_trafic", None, None, len(lignes), "ok", URL_TRAFIC)
    return len(lignes)


def charger_compagnies():
    lignes = parser_table_compagnies(recuperer_html(URL_COMPAGNIES, "wiki_compagnies.html"))
    db.executemany(
        "INSERT INTO airline (icao_prefix, iata_code, name, country) "
        "VALUES (%s, %s, %s, %s) "
        "ON DUPLICATE KEY UPDATE name = VALUES(name)",
        [(l["icao_prefix"], l["iata_code"], l["name"], l["country"]) for l in lignes],
    )
    db.log_collecte("wikipedia_compagnies", None, None, len(lignes), "ok", URL_COMPAGNIES)
    return len(lignes)


if __name__ == "__main__":
    print(f"{charger_trafic()} aeroports avec trafic passagers")
    print(f"{charger_compagnies()} compagnies aeriennes")
```

- [ ] **Step 4 : Lancer les tests**

Run : `python -m pytest tests/test_wikipedia_scraper.py -v`
Expected : 5 tests PASS

- [ ] **Step 5 : Scraper réellement**

Run : `python -m collecte.wikipedia_scraper`
Expected : au moins **20 aéroports** avec trafic et **500 compagnies**.

Si le parsing renvoie 0 ligne, la structure de la page a changé : inspecter
`cache/wiki_trafic.html`, ajuster les mots-clés de `_index_colonne`, **supprimer le
cache** et relancer.

Vérification SQL :
```bash
mysql -u root -ppass_root -e "USE db_observatoire; \
  SELECT COUNT(*) FROM airport_traffic; SELECT COUNT(*) FROM airline; \
  SELECT * FROM airline WHERE icao_prefix='DAH';"
```
Expected : `DAH` correspond à Air Algérie.

- [ ] **Step 6 : Commit**

```bash
git add collecte/wikipedia_scraper.py tests/test_wikipedia_scraper.py
git commit -m "feat: scraping Wikipedia (trafic passagers et compagnies aeriennes)"
```

---

## Task 6 : Collecte API OpenSky — les vols

**Files:**
- Create: `collecte/opensky.py`
- Test: `tests/test_opensky.py`

**Interfaces:**
- Consumes: `db.executemany`, `db.query`, `db.log_collecte`, `config.OPENSKY_CLIENT_ID/SECRET`
- Produits :
  - `collecte.opensky.obtenir_token() -> str`
  - `collecte.opensky.decouper_fenetres(debut: int, fin: int, taille: int = 7200) -> list[tuple[int,int]]`
  - `collecte.opensky.vol_vers_tuple(vol: dict) -> tuple`
  - `collecte.opensky.collecter(debut: int, fin: int) -> dict`

C'est le module central et le plus exposé aux pannes. Trois comportements sont
non négociables : reprise après échec, arrêt propre à l'épuisement du quota, et
idempotence.

- [ ] **Step 1 : Écrire les tests**

`tests/test_opensky.py` :
```python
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
```

- [ ] **Step 2 : Lancer le test pour le voir échouer**

Run : `python -m pytest tests/test_opensky.py -v`
Expected : FAIL avec `ModuleNotFoundError` / `AttributeError`

- [ ] **Step 3 : Écrire le module**

```python
"""Canal API : vols reels (OpenSky Network).

Mesures du 16/12/2026 :
  - /api/flights/all accepte des fenetres de 2 h maximum
  - un appel coute 30 credits, le quota est de 4 000/jour (soit ~133 appels)
  - l'historique authentifie remonte a 1 an
  - le quota restant se lit dans l'en-tete X-Rate-Limit-Remaining
"""
import time
from datetime import datetime, timezone

import requests

import config
import db

URL_TOKEN = ("https://auth.opensky-network.org/auth/realms/opensky-network"
             "/protocol/openid-connect/token")
URL_VOLS = "https://opensky-network.org/api/flights/all"
URL_ETATS = "https://opensky-network.org/api/states/all"

TAILLE_FENETRE = 7200       # 2 h, maximum accepte par l'API
COUT_APPEL = 30             # credits par appel, mesure
NB_TENTATIVES = 3

_token = {"valeur": None, "expire_a": 0}


def obtenir_token():
    """Jeton OAuth2 (client credentials), valable 1800 s. Renouvele avant expiration."""
    if _token["valeur"] and time.time() < _token["expire_a"] - 60:
        return _token["valeur"]

    reponse = requests.post(
        URL_TOKEN,
        data={
            "grant_type": "client_credentials",
            "client_id": config.OPENSKY_CLIENT_ID,
            "client_secret": config.OPENSKY_CLIENT_SECRET,
        },
        timeout=60,
    )
    reponse.raise_for_status()
    donnees = reponse.json()
    _token["valeur"] = donnees["access_token"]
    _token["expire_a"] = time.time() + donnees.get("expires_in", 1800)
    return _token["valeur"]


def decouper_fenetres(debut, fin, taille=TAILLE_FENETRE):
    """Decoupe un intervalle en fenetres de 2 h au plus."""
    fenetres = []
    courant = debut
    while courant < fin:
        fenetres.append((courant, min(courant + taille, fin)))
        courant += taille
    return fenetres


def quota_insuffisant(credits_restants):
    """Vrai s'il ne reste pas de quoi payer un appel de plus."""
    return credits_restants is not None and credits_restants < COUT_APPEL


def vol_vers_tuple(vol):
    """Convertit un vol de l'API en tuple pret pour l'insertion."""
    callsign = (vol.get("callsign") or "").strip() or None
    # Les 3 premieres lettres d'un callsign commercial identifient la compagnie
    # (DAH1234 -> DAH -> Air Algerie). Les immatriculations privees (N12AB)
    # ne suivent pas cette convention : on ne leur attribue pas de prefixe.
    prefixe = None
    if callsign and len(callsign) > 3 and callsign[:3].isalpha():
        prefixe = callsign[:3].upper()

    premier = vol.get("firstSeen")
    dernier = vol.get("lastSeen")
    duree = (dernier - premier) if (premier and dernier) else None

    return (
        vol.get("icao24"),
        callsign,
        prefixe,
        vol.get("estDepartureAirport"),
        vol.get("estArrivalAirport"),
        datetime.fromtimestamp(premier, tz=timezone.utc).replace(tzinfo=None) if premier else None,
        datetime.fromtimestamp(dernier, tz=timezone.utc).replace(tzinfo=None) if dernier else None,
        duree,
    )


def recuperer_vols(debut, fin):
    """Appelle l'API pour une fenetre. Renvoie (liste de vols, credits restants)."""
    entetes = {"Authorization": f"Bearer {obtenir_token()}"}
    reponse = requests.get(
        URL_VOLS, headers=entetes,
        params={"begin": debut, "end": fin}, timeout=180,
    )
    restants = reponse.headers.get("X-Rate-Limit-Remaining")
    restants = int(restants) if restants is not None else None
    if reponse.status_code == 404:
        return [], restants          # aucune donnee sur cette fenetre
    reponse.raise_for_status()
    return reponse.json() or [], restants


def inserer_vols(vols):
    """Insere par lots. INSERT IGNORE + UNIQUE(icao24, first_seen) rendent
    la collecte idempotente : relancer une fenetre ne cree pas de doublon."""
    lignes = [vol_vers_tuple(v) for v in vols if v.get("icao24") and v.get("firstSeen")]
    return db.executemany(
        "INSERT IGNORE INTO flight (icao24, callsign, airline_prefix, dep_airport, "
        "arr_airport, first_seen, last_seen, duration_s) "
        "VALUES (%s, %s, %s, %s, %s, %s, %s, %s)",
        lignes,
    )


def fenetres_deja_collectees():
    """Fenetres deja traitees avec succes, lues depuis collect_log.
    Permet de relancer la collecte sans repayer les appels deja effectues."""
    lignes = db.query(
        "SELECT UNIX_TIMESTAMP(window_begin) AS debut FROM collect_log "
        "WHERE source = %s AND status = %s", ("opensky", "ok")
    )
    return {int(l["debut"]) for l in lignes if l["debut"]}


def collecter(debut, fin):
    """Collecte tous les vols entre deux timestamps UNIX.

    S'arrete proprement a l'epuisement du quota plutot que d'enchainer des 429 :
    la reprise du lendemain repartira exactement d'ou on s'est arrete.
    """
    deja = fenetres_deja_collectees()
    stats = {"fenetres": 0, "ignorees": 0, "vols": 0, "erreurs": 0, "quota_epuise": False}

    for f_debut, f_fin in decouper_fenetres(debut, fin):
        if f_debut in deja:
            stats["ignorees"] += 1
            continue

        d_dt = datetime.utcfromtimestamp(f_debut)
        f_dt = datetime.utcfromtimestamp(f_fin)

        for tentative in range(1, NB_TENTATIVES + 1):
            try:
                vols, restants = recuperer_vols(f_debut, f_fin)
                nb = inserer_vols(vols)
                db.log_collecte("opensky", d_dt, f_dt, nb, "ok",
                                f"{len(vols)} recus, credits restants {restants}")
                stats["fenetres"] += 1
                stats["vols"] += nb
                print(f"  {d_dt} -> {f_dt} : {nb} vols (credits {restants})")

                if quota_insuffisant(restants):
                    print("Quota epuise, arret propre. Relancer demain.")
                    stats["quota_epuise"] = True
                    return stats
                break
            except Exception as erreur:
                if tentative == NB_TENTATIVES:
                    db.log_collecte("opensky", d_dt, f_dt, 0, "erreur", str(erreur))
                    stats["erreurs"] += 1
                    print(f"  {d_dt} : echec definitif ({erreur})")
                else:
                    time.sleep(5 * tentative)   # temporisation croissante
    return stats


def etats_temps_reel():
    """Positions instantanees des avions en vol, pour la carte live de la SPA."""
    entetes = {"Authorization": f"Bearer {obtenir_token()}"}
    reponse = requests.get(URL_ETATS, headers=entetes, timeout=60)
    reponse.raise_for_status()
    return reponse.json()


if __name__ == "__main__":
    import sys
    maintenant = int(time.time())
    jours = int(sys.argv[1]) if len(sys.argv) > 1 else 7
    # On s'arrete 2 h avant maintenant : les vols en cours ne sont pas encore consolides
    print(collecter(maintenant - jours * 86400, maintenant - 7200))
```

- [ ] **Step 4 : Lancer les tests**

Run : `python -m pytest tests/test_opensky.py -v`
Expected : 8 tests PASS

- [ ] **Step 5 : Collecter une seule fenêtre pour valider la chaîne**

```bash
python -c "
import time
from collecte import opensky
maintenant = int(time.time())
print(opensky.collecter(maintenant - 7200 * 2, maintenant - 7200))
"
```
Expected : `{'fenetres': 1, 'ignorees': 0, 'vols': <entre 2000 et 15000>, 'erreurs': 0, ...}`
et une ligne affichant les crédits restants.

- [ ] **Step 6 : Vérifier l'idempotence**

Relancer **la même commande**.
Expected : `{'fenetres': 0, 'ignorees': 1, 'vols': 0, ...}` — aucun appel réseau, aucun
crédit consommé, aucun doublon.

Puis vérifier qu'il n'y a effectivement pas de doublon :
```bash
mysql -u root -ppass_root -e "USE db_observatoire; \
  SELECT COUNT(*) AS total, COUNT(DISTINCT icao24, first_seen) AS uniques FROM flight;"
```
Expected : `total` = `uniques`.

- [ ] **Step 7 : Lancer la collecte dense de 7 jours**

Run : `python -m collecte.opensky 7`
Expected : ~84 fenêtres, **de l'ordre de 1 million de vols**, durée d'environ 20 à
40 minutes. Si le quota s'épuise (`quota_epuise: True`), relancer **le lendemain** : la
reprise reprendra exactement là où elle s'est arrêtée.

- [ ] **Step 8 : Commit**

```bash
git add collecte/opensky.py tests/test_opensky.py
git commit -m "feat: collecte des vols OpenSky (OAuth2, fenetres, quota, reprise)"
```

---

## Task 7 : Orchestrateur de collecte et échantillon saisonnier

**Files:**
- Create: `collecte/run_all.py`
- Test: `tests/test_run_all.py`

**Interfaces:**
- Consumes: tous les modules de `collecte/`
- Produits : `collecte.run_all.fenetres_saisonnieres(maintenant: int, nb_mois: int = 12) -> list[tuple[int,int]]`, `collecte.run_all.tout_collecter(jours_denses: int = 7) -> dict`

- [ ] **Step 1 : Écrire le test**

`tests/test_run_all.py` :
```python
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
```

- [ ] **Step 2 : Lancer le test pour le voir échouer**

Run : `python -m pytest tests/test_run_all.py -v`
Expected : FAIL avec `ModuleNotFoundError`

- [ ] **Step 3 : Écrire l'orchestrateur**

```python
"""Orchestrateur de la collecte.

Ordre impose : les referentiels d'abord (les vols y font reference), les vols ensuite.
"""
import time

from collecte import opensky, ourairports, wikipedia_scraper, worldbank

JOUR = 86400


def fenetres_saisonnieres(maintenant, nb_mois=12):
    """Une journee complete par mois sur les 12 derniers mois.

    Sert a observer la variation annuelle. Attention : a cause du biais de
    couverture d'OpenSky (reseau de recepteurs en croissance), ces journees ne
    se comparent qu'en PARTS, jamais en volumes absolus.
    """
    fenetres = []
    for mois in range(1, nb_mois + 1):
        debut = maintenant - mois * 30 * JOUR
        debut = debut - (debut % JOUR)      # cale sur minuit UTC
        fenetres.append((debut, debut + JOUR))
    return fenetres


def collecter_referentiels():
    print("== Referentiels ==")
    print(f"  aeroports (open data)    : {ourairports.charger_aeroports()}")
    print(f"  pays (API World Bank)    : {worldbank.charger_pays()}")
    print(f"  centroides               : {worldbank.calculer_centroides()}")
    print(f"  trafic pax (scraping)    : {wikipedia_scraper.charger_trafic()}")
    print(f"  compagnies (scraping)    : {wikipedia_scraper.charger_compagnies()}")


def tout_collecter(jours_denses=7):
    """Referentiels, puis fenetre dense, puis echantillon saisonnier."""
    maintenant = int(time.time())
    collecter_referentiels()

    print(f"\n== Fenetre dense ({jours_denses} jours) ==")
    stats_dense = opensky.collecter(maintenant - jours_denses * JOUR, maintenant - 7200)

    stats_saison = {"fenetres": 0, "vols": 0, "erreurs": 0, "ignorees": 0,
                    "quota_epuise": False}
    if not stats_dense["quota_epuise"]:
        print("\n== Echantillon saisonnier (12 mois) ==")
        for debut, fin in fenetres_saisonnieres(maintenant):
            partiel = opensky.collecter(debut, fin)
            for cle in ("fenetres", "vols", "erreurs", "ignorees"):
                stats_saison[cle] += partiel[cle]
            if partiel["quota_epuise"]:
                stats_saison["quota_epuise"] = True
                break
    else:
        print("\nQuota epuise sur la fenetre dense : relancer demain pour le saisonnier.")

    return {"dense": stats_dense, "saisonnier": stats_saison}


if __name__ == "__main__":
    resultat = tout_collecter()
    print(f"\nTotal : {resultat['dense']['vols'] + resultat['saisonnier']['vols']} vols")
```

- [ ] **Step 4 : Lancer les tests**

Run : `python -m pytest tests/test_run_all.py -v`
Expected : 4 tests PASS

- [ ] **Step 5 : Lancer la collecte complète**

Run : `python -m collecte.run_all`

Expected : référentiels chargés, puis les vols. Sur deux journées civiles au total
(~228 appels × 30 crédits = 6 840 crédits, pour 4 000/jour). Relancer le lendemain si
`quota_epuise`.

Vérification SQL :
```bash
mysql -u root -ppass_root -e "USE db_observatoire; \
  SELECT COUNT(*) AS vols, MIN(first_seen) AS du, MAX(first_seen) AS au FROM flight; \
  SELECT status, COUNT(*) FROM collect_log GROUP BY status;"
```
Expected : plus d'un million de vols, et très peu de lignes en `status = erreur`.

- [ ] **Step 6 : Commit**

```bash
git add collecte/run_all.py tests/test_run_all.py
git commit -m "feat: orchestrateur de collecte et echantillonnage saisonnier"
```

---

## Task 8 : Nettoyage et qualité des données

**Files:**
- Create: `traitement/__init__.py`, `traitement/nettoyage.py`
- Test: `tests/test_nettoyage.py`

**Interfaces:**
- Consumes: `db`, `utils_geo.haversine_km`, tables `flight` et `airport`
- Produits : `traitement.nettoyage.motif_rejet(vol: dict, aeroports: set) -> str | None`,
  `traitement.nettoyage.nettoyer() -> dict`

Les vols rejetés sont **marqués, pas supprimés** (`is_valid = 0` + `reject_reason`). Le
taux de rejet devient ainsi une statistique affichable, preuve d'une démarche de qualité
plutôt qu'un filtrage silencieux.

Mesuré sur un échantillon réel de 5 605 vols : 13,6 % sans départ, 8,4 % sans arrivée,
12,5 % de boucles. Les boucles restent **valides pour H1 et H2** (l'aéroport de départ et
l'heure sont connus) et ne sont écartées que de H3, qui exige une paire origine≠destination.

- [ ] **Step 1 : Écrire les tests**

`tests/test_nettoyage.py` :
```python
"""Tests des regles de qualite des donnees."""
from datetime import datetime
from traitement import nettoyage

AEROPORTS = {"DAAG", "LFPG", "OMDB"}


def vol(**surcharges):
    base = {
        "dep_airport": "DAAG", "arr_airport": "LFPG",
        "first_seen": datetime(2026, 12, 16, 8, 0),
        "last_seen": datetime(2026, 12, 16, 10, 0),
        "duration_s": 7200,
    }
    base.update(surcharges)
    return base


def test_un_vol_normal_nest_pas_rejete():
    assert nettoyage.motif_rejet(vol(), AEROPORTS) is None


def test_rejet_sans_aeroport_de_depart():
    assert nettoyage.motif_rejet(vol(dep_airport=None), AEROPORTS) == "sans_depart"


def test_rejet_sans_aeroport_darrivee():
    assert nettoyage.motif_rejet(vol(arr_airport=None), AEROPORTS) == "sans_arrivee"


def test_rejet_des_boucles():
    assert nettoyage.motif_rejet(vol(arr_airport="DAAG"), AEROPORTS) == "boucle"


def test_rejet_duree_trop_courte():
    # Moins de 5 minutes : ce n'est pas un vol, c'est un artefact de detection
    assert nettoyage.motif_rejet(vol(duration_s=120), AEROPORTS) == "duree_courte"


def test_rejet_duree_trop_longue():
    # Plus de 20 h : aucun vol commercial, c'est un suivi errone
    assert nettoyage.motif_rejet(vol(duration_s=80000), AEROPORTS) == "duree_longue"


def test_rejet_aeroport_hors_referentiel():
    assert nettoyage.motif_rejet(vol(arr_airport="ZZZZ"), AEROPORTS) == "aeroport_inconnu"


def test_une_duree_limite_acceptable_passe():
    assert nettoyage.motif_rejet(vol(duration_s=300), AEROPORTS) is None
    assert nettoyage.motif_rejet(vol(duration_s=72000), AEROPORTS) is None
```

- [ ] **Step 2 : Lancer le test pour le voir échouer**

Run : `python -m pytest tests/test_nettoyage.py -v`
Expected : FAIL avec `ModuleNotFoundError: No module named 'traitement'`

- [ ] **Step 3 : Écrire le module**

Créer `traitement/__init__.py` vide, puis `traitement/nettoyage.py` :
```python
"""Qualite des donnees : marquage des vols inexploitables et calcul des distances.

Les vols rejetes sont conserves avec leur motif plutot que supprimes : le taux
de rejet devient une statistique publiable, et le jeu brut reste auditable.
"""
import db

DUREE_MIN_S = 300        # 5 min
DUREE_MAX_S = 72000      # 20 h


def motif_rejet(vol, aeroports):
    """Renvoie le motif de rejet, ou None si le vol est exploitable."""
    if not vol.get("dep_airport"):
        return "sans_depart"
    if not vol.get("arr_airport"):
        return "sans_arrivee"
    if vol["dep_airport"] == vol["arr_airport"]:
        return "boucle"
    if vol["dep_airport"] not in aeroports or vol["arr_airport"] not in aeroports:
        return "aeroport_inconnu"

    duree = vol.get("duration_s")
    if duree is None:
        return "duree_inconnue"
    if duree < DUREE_MIN_S:
        return "duree_courte"
    if duree > DUREE_MAX_S:
        return "duree_longue"
    return None


def nettoyer():
    """Marque les vols invalides et calcule distance_km pour les valides.

    Tout se fait en SQL : parcourir 1,6 M de lignes en Python prendrait des
    dizaines de minutes la ou MySQL le fait en quelques secondes.
    """
    db.execute("UPDATE flight SET is_valid = 1, reject_reason = NULL")

    regles = [
        ("sans_depart", "dep_airport IS NULL"),
        ("sans_arrivee", "arr_airport IS NULL"),
        ("boucle", "dep_airport = arr_airport"),
        ("duree_inconnue", "duration_s IS NULL"),
        ("duree_courte", "duration_s < %s" % DUREE_MIN_S),
        ("duree_longue", "duration_s > %s" % DUREE_MAX_S),
    ]
    compteurs = {}
    for motif, condition in regles:
        # reject_reason IS NULL : on garde le PREMIER motif rencontre,
        # pour que la somme des motifs egale le nombre de vols rejetes.
        compteurs[motif] = db.execute(
            f"UPDATE flight SET is_valid = 0, reject_reason = %s "
            f"WHERE reject_reason IS NULL AND ({condition})",
            (motif,),
        )

    compteurs["aeroport_inconnu"] = db.execute(
        "UPDATE flight f LEFT JOIN airport d ON d.ident = f.dep_airport "
        "LEFT JOIN airport a ON a.ident = f.arr_airport "
        "SET f.is_valid = 0, f.reject_reason = %s "
        "WHERE f.reject_reason IS NULL AND (d.ident IS NULL OR a.ident IS NULL)",
        ("aeroport_inconnu",),
    )

    # Distance orthodromique, calculee directement en SQL par la formule de haversine
    db.execute(
        "UPDATE flight f "
        "JOIN airport d ON d.ident = f.dep_airport "
        "JOIN airport a ON a.ident = f.arr_airport "
        "SET f.distance_km = 6371 * 2 * ASIN(SQRT("
        "  POWER(SIN(RADIANS(a.latitude - d.latitude) / 2), 2) "
        "  + COS(RADIANS(d.latitude)) * COS(RADIANS(a.latitude)) "
        "  * POWER(SIN(RADIANS(a.longitude - d.longitude) / 2), 2))) "
        "WHERE f.is_valid = 1"
    )

    total = db.query("SELECT COUNT(*) AS n FROM flight")[0]["n"]
    valides = db.query("SELECT COUNT(*) AS n FROM flight WHERE is_valid = 1")[0]["n"]
    rapport = {
        "total": total,
        "valides": valides,
        "rejetes": total - valides,
        "taux_rejet": round(100 * (total - valides) / total, 2) if total else 0,
        "motifs": compteurs,
    }
    db.log_collecte("nettoyage", None, None, valides, "ok",
                    f"{rapport['taux_rejet']}% rejetes")
    return rapport


if __name__ == "__main__":
    import json
    print(json.dumps(nettoyer(), indent=2))
```

- [ ] **Step 4 : Lancer les tests**

Run : `python -m pytest tests/test_nettoyage.py -v`
Expected : 8 tests PASS

- [ ] **Step 5 : Nettoyer réellement**

Run : `python -m traitement.nettoyage`
Expected : un taux de rejet **entre 20 % et 40 %** (mesuré à ~32 % sur échantillon :
13,6 % sans départ + 8,4 % sans arrivée + 12,5 % de boucles, moins les recouvrements).
Un taux au-delà de 60 % signale un problème : vérifier que la table `airport` est bien
remplie avant d'accuser les données.

- [ ] **Step 6 : Commit**

```bash
git add traitement/__init__.py traitement/nettoyage.py tests/test_nettoyage.py
git commit -m "feat: nettoyage des vols avec motifs de rejet et distances"
```

---

## Task 9 : Agrégats pré-calculés

**Files:**
- Create: `traitement/agregats.py`
- Test: `tests/test_agregats.py`

**Interfaces:**
- Consumes: `db`, table `flight` nettoyée (Task 8), tables `airport` et `country`
- Produits : `traitement.agregats.calculer_tous() -> dict`

Sans ces tables, un `GROUP BY` sur 1,6 M de lignes à chaque clic ferait attendre le
tableau de bord plusieurs secondes en démonstration.

- [ ] **Step 1 : Écrire le test**

`tests/test_agregats.py` :
```python
"""Verifie que les agregats sont coherents avec les donnees sources."""
import db
from traitement import agregats


def test_calcul_renvoie_les_cinq_compteurs():
    resultat = agregats.calculer_tous()
    assert set(resultat) == {"airport_traffic", "hourly", "country_pair",
                             "route", "monthly"}
    assert all(isinstance(v, int) for v in resultat.values())


def test_le_total_des_departs_agreges_egale_le_nombre_de_vols_valides():
    agregats.calculer_tous()
    agrege = db.query("SELECT SUM(nb_departures) AS n FROM agg_airport_traffic")[0]["n"]
    reel = db.query("SELECT COUNT(*) AS n FROM flight WHERE is_valid = 1")[0]["n"]
    assert agrege == reel


def test_les_parts_horaires_couvrent_les_vingt_quatre_heures():
    agregats.calculer_tous()
    for mode in ("utc", "local"):
        heures = db.query("SELECT hour FROM agg_hourly WHERE mode = %s", (mode,))
        assert len(heures) == 24
        assert {h["hour"] for h in heures} == set(range(24))


def test_les_parts_mensuelles_somment_a_un_par_mois():
    agregats.calculer_tous()
    for ligne in db.query("SELECT ym, SUM(share) AS total FROM agg_monthly GROUP BY ym"):
        assert abs(float(ligne["total"]) - 1.0) < 0.01
```

- [ ] **Step 2 : Lancer le test pour le voir échouer**

Run : `python -m pytest tests/test_agregats.py -v`
Expected : FAIL avec `ImportError` / `AttributeError`

- [ ] **Step 3 : Écrire le module**

```python
"""Pre-calcul des agregats servis au tableau de bord.

Idempotent : chaque table est videe puis reconstruite. Relancer apres chaque
nouvelle collecte.
"""
import db


def _recalculer(table, sql_insertion):
    db.execute(f"TRUNCATE TABLE {table}")
    return db.execute(sql_insertion)


def agreger_aeroports():
    """Departs, arrivees et part de chaque aeroport dans le trafic total."""
    nb = _recalculer(
        "agg_airport_traffic",
        "INSERT INTO agg_airport_traffic (airport_ident, nb_departures, nb_arrivals, nb_total) "
        "SELECT ident, "
        "  COALESCE(d.nb, 0), COALESCE(a.nb, 0), COALESCE(d.nb, 0) + COALESCE(a.nb, 0) "
        "FROM airport ap "
        "LEFT JOIN (SELECT dep_airport AS i, COUNT(*) AS nb FROM flight "
        "           WHERE is_valid = 1 GROUP BY dep_airport) d ON d.i = ap.ident "
        "LEFT JOIN (SELECT arr_airport AS i, COUNT(*) AS nb FROM flight "
        "           WHERE is_valid = 1 GROUP BY arr_airport) a ON a.i = ap.ident "
        "WHERE COALESCE(d.nb, 0) + COALESCE(a.nb, 0) > 0"
    )
    total = db.query("SELECT SUM(nb_total) AS n FROM agg_airport_traffic")[0]["n"] or 1
    db.execute("UPDATE agg_airport_traffic SET share = nb_total / %s", (total,))
    # Classement par trafic decroissant, necessaire a la loi de Zipf (H1)
    db.execute("SET @r := 0")
    db.execute("UPDATE agg_airport_traffic SET rank_traffic = (@r := @r + 1) "
               "ORDER BY nb_total DESC")
    return nb


def agreger_horaires():
    """Distribution horaire des departs, en UTC et en heure locale (H2).

    L'heure locale est deduite de la longitude de l'aeroport de depart :
    la Terre tourne de 15 degres par heure.
    """
    db.execute("TRUNCATE TABLE agg_hourly")
    nb = db.execute(
        "INSERT INTO agg_hourly (mode, hour, nb_flights) "
        "SELECT 'utc', HOUR(first_seen), COUNT(*) FROM flight "
        "WHERE is_valid = 1 GROUP BY HOUR(first_seen)"
    )
    nb += db.execute(
        "INSERT INTO agg_hourly (mode, hour, nb_flights) "
        "SELECT 'local', MOD(ROUND(HOUR(f.first_seen) + MINUTE(f.first_seen)/60 "
        "                          + d.longitude/15) + 24, 24), COUNT(*) "
        "FROM flight f JOIN airport d ON d.ident = f.dep_airport "
        "WHERE f.is_valid = 1 "
        "GROUP BY MOD(ROUND(HOUR(f.first_seen) + MINUTE(f.first_seen)/60 "
        "                   + d.longitude/15) + 24, 24)"
    )
    # Les heures sans aucun vol doivent exister pour que les courbes soient continues
    for mode in ("utc", "local"):
        for heure in range(24):
            db.execute(
                "INSERT IGNORE INTO agg_hourly (mode, hour, nb_flights) VALUES (%s, %s, 0)",
                (mode, heure),
            )
    return nb


def agreger_paires_pays():
    """Flux entre pays, avec la distance entre centroides (support de H3)."""
    return _recalculer(
        "agg_country_pair",
        "INSERT INTO agg_country_pair (origin_country, dest_country, nb_flights, distance_km) "
        "SELECT d.iso_country, a.iso_country, COUNT(*), AVG(f.distance_km) "
        "FROM flight f "
        "JOIN airport d ON d.ident = f.dep_airport "
        "JOIN airport a ON a.ident = f.arr_airport "
        "WHERE f.is_valid = 1 AND d.iso_country IS NOT NULL AND a.iso_country IS NOT NULL "
        "GROUP BY d.iso_country, a.iso_country"
    )


def agreger_routes():
    """Les liaisons aeroport a aeroport, pour les arcs de la carte."""
    return _recalculer(
        "agg_route",
        "INSERT INTO agg_route (dep_airport, arr_airport, nb_flights, distance_km) "
        "SELECT dep_airport, arr_airport, COUNT(*), AVG(distance_km) FROM flight "
        "WHERE is_valid = 1 GROUP BY dep_airport, arr_airport"
    )


def agreger_mensuel():
    """Part de chaque aeroport dans le total de son mois.

    On stocke une PART et non un volume : la couverture du reseau OpenSky
    s'est densifiee au fil des mois, donc les volumes bruts ne sont pas
    comparables d'un mois a l'autre.
    """
    nb = _recalculer(
        "agg_monthly",
        "INSERT INTO agg_monthly (ym, airport_ident, nb_flights) "
        "SELECT DATE_FORMAT(first_seen, '%Y-%m'), dep_airport, COUNT(*) FROM flight "
        "WHERE is_valid = 1 GROUP BY DATE_FORMAT(first_seen, '%Y-%m'), dep_airport"
    )
    db.execute(
        "UPDATE agg_monthly m "
        "JOIN (SELECT ym, SUM(nb_flights) AS total FROM agg_monthly GROUP BY ym) t "
        "  ON t.ym = m.ym "
        "SET m.share = m.nb_flights / t.total"
    )
    return nb


def calculer_tous():
    resultat = {
        "airport_traffic": agreger_aeroports(),
        "hourly": agreger_horaires(),
        "country_pair": agreger_paires_pays(),
        "route": agreger_routes(),
        "monthly": agreger_mensuel(),
    }
    db.log_collecte("agregats", None, None, sum(resultat.values()), "ok", str(resultat))
    return resultat


if __name__ == "__main__":
    import json
    print(json.dumps(calculer_tous(), indent=2))
```

- [ ] **Step 4 : Calculer les agrégats puis lancer les tests**

Run : `python -m traitement.agregats`
Puis : `python -m pytest tests/test_agregats.py -v`
Expected : 4 tests PASS

- [ ] **Step 5 : Vérifier la cohérence**

```bash
mysql -u root -ppass_root -e "USE db_observatoire; \
  SELECT a.ident, ap.name, a.nb_total, ROUND(a.share*100,2) AS part_pct \
  FROM agg_airport_traffic a JOIN airport ap ON ap.ident = a.airport_ident \
  ORDER BY a.nb_total DESC LIMIT 10;"
```
Expected : des hubs connus en tête (Atlanta, Dubaï, Londres, Francfort, Istanbul…).
Si le classement est dominé par des aérodromes obscurs, le nettoyage a laissé passer
des vols d'aviation légère : revoir la Task 8.

- [ ] **Step 6 : Commit**

```bash
git add traitement/agregats.py tests/test_agregats.py
git commit -m "feat: agregats pre-calcules (aeroports, horaires, paires pays, routes, mensuel)"
```

---

## Task 10 : H1 — Concentration du trafic (Lorenz, Gini, Zipf)

**Files:**
- Create: `traitement/h1_concentration.py`
- Test: `tests/test_h1_concentration.py`

**Interfaces:**
- Consumes: `db`, table `agg_airport_traffic` (Task 9)
- Produits : `traitement.h1_concentration.indice_gini(valeurs) -> float`,
  `courbe_lorenz(valeurs, nb_points=100) -> list[dict]`,
  `pente_zipf(valeurs) -> dict`, `analyser() -> dict`

**Hypothèse validée si** Gini > 0,7 **et** pente de Zipf proche de −1.

- [ ] **Step 1 : Écrire les tests**

`tests/test_h1_concentration.py` :
```python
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
```

- [ ] **Step 2 : Lancer le test pour le voir échouer**

Run : `python -m pytest tests/test_h1_concentration.py -v`
Expected : FAIL avec `ModuleNotFoundError`

- [ ] **Step 3 : Écrire le module**

```python
"""H1 - Le trafic aerien est tres inegalement reparti entre les aeroports.

Trois mesures complementaires :
  - l'indice de Gini resume l'inegalite en un nombre
  - la courbe de Lorenz la donne a voir
  - la loi de Zipf teste si cette inegalite suit une loi de puissance
"""
import json
import os

import numpy as np

import db

DOSSIER_RESULTATS = os.path.join("traitement", "resultats")
SEUIL_GINI = 0.7


def indice_gini(valeurs):
    """Indice de Gini : 0 = parfaite egalite, 1 = concentration totale.

    Calcule par la formule de la moyenne des differences absolues, exprimee
    sous sa forme triee qui evite la double boucle.
    """
    v = np.sort(np.array([x for x in valeurs if x is not None], dtype=float))
    n = v.size
    if n == 0 or v.sum() == 0:
        return 0.0
    rangs = np.arange(1, n + 1)
    return float((2 * np.sum(rangs * v)) / (n * np.sum(v)) - (n + 1) / n)


def courbe_lorenz(valeurs, nb_points=100):
    """Points (part cumulee des aeroports, part cumulee des vols).

    La diagonale y = x representerait une repartition parfaitement egalitaire ;
    plus la courbe s'en ecarte, plus le trafic est concentre.
    """
    v = np.sort(np.array([x for x in valeurs if x is not None], dtype=float))
    if v.size == 0 or v.sum() == 0:
        return [{"x": 0.0, "y": 0.0}, {"x": 1.0, "y": 1.0}]

    cumul = np.concatenate([[0.0], np.cumsum(v) / v.sum()])
    abscisses = np.linspace(0.0, 1.0, cumul.size)

    # On echantillonne pour ne pas envoyer 10 000 points au navigateur
    pas = max(1, cumul.size // nb_points)
    indices = list(range(0, cumul.size, pas))
    if indices[-1] != cumul.size - 1:
        indices.append(cumul.size - 1)
    return [{"x": round(float(abscisses[i]), 4), "y": round(float(cumul[i]), 4)}
            for i in indices]


def pente_zipf(valeurs):
    """Regression log(frequence) ~ log(rang).

    Une loi de Zipf pure donne une pente de -1 : le deuxieme aeroport recoit
    la moitie du trafic du premier, le troisieme un tiers, et ainsi de suite.
    """
    v = np.sort(np.array([x for x in valeurs if x and x > 0], dtype=float))[::-1]
    if v.size < 3:
        return {"pente": 0.0, "ordonnee": 0.0, "r2": 0.0, "points": []}

    log_rang = np.log(np.arange(1, v.size + 1))
    log_freq = np.log(v)
    pente, ordonnee = np.polyfit(log_rang, log_freq, 1)

    predits = pente * log_rang + ordonnee
    residus = np.sum((log_freq - predits) ** 2)
    total = np.sum((log_freq - log_freq.mean()) ** 2)
    r2 = float(1 - residus / total) if total > 0 else 0.0

    pas = max(1, v.size // 200)
    points = [{"rang": int(i + 1), "nb": float(v[i])} for i in range(0, v.size, pas)]
    return {"pente": float(pente), "ordonnee": float(ordonnee), "r2": r2,
            "points": points}


def analyser():
    """Execute H1 sur les donnees reelles et serialise le resultat."""
    lignes = db.query(
        "SELECT a.airport_ident, ap.name, ap.iso_country, a.nb_total "
        "FROM agg_airport_traffic a JOIN airport ap ON ap.ident = a.airport_ident "
        "ORDER BY a.nb_total DESC"
    )
    valeurs = [l["nb_total"] for l in lignes]
    gini = indice_gini(valeurs)
    zipf = pente_zipf(valeurs)

    # Part du trafic captee par les 1 % et les 10 % d'aeroports les plus actifs
    total = sum(valeurs) or 1
    n = len(valeurs)
    part_1pct = sum(valeurs[:max(1, n // 100)]) / total
    part_10pct = sum(valeurs[:max(1, n // 10)]) / total

    resultat = {
        "nb_aeroports": n,
        "nb_vols": total,
        "gini": round(gini, 4),
        "part_top_1pct": round(part_1pct, 4),
        "part_top_10pct": round(part_10pct, 4),
        "lorenz": courbe_lorenz(valeurs),
        "zipf": zipf,
        "top20": [
            {"ident": l["airport_ident"], "nom": l["name"],
             "pays": l["iso_country"], "nb": l["nb_total"]}
            for l in lignes[:20]
        ],
        "validee": bool(gini > SEUIL_GINI and abs(zipf["pente"] + 1) < 0.5),
        "seuils": {"gini_min": SEUIL_GINI, "pente_zipf_attendue": -1.0},
    }

    os.makedirs(DOSSIER_RESULTATS, exist_ok=True)
    with open(os.path.join(DOSSIER_RESULTATS, "h1.json"), "w", encoding="utf-8") as f:
        json.dump(resultat, f)
    return resultat


if __name__ == "__main__":
    r = analyser()
    print(f"Gini             : {r['gini']}")
    print(f"Top 1%  du trafic: {r['part_top_1pct']:.1%}")
    print(f"Top 10% du trafic: {r['part_top_10pct']:.1%}")
    print(f"Pente de Zipf    : {r['zipf']['pente']:.3f} (R2 = {r['zipf']['r2']:.3f})")
    print(f"H1 validee       : {r['validee']}")
```

- [ ] **Step 4 : Lancer les tests**

Run : `python -m pytest tests/test_h1_concentration.py -v`
Expected : 9 tests PASS

- [ ] **Step 5 : Exécuter l'analyse sur les données réelles**

Run : `python -m traitement.h1_concentration`
Expected : un Gini **supérieur à 0,8** et les 10 % d'aéroports les plus actifs captant
**plus de 70 %** du trafic.

Si H1 n'est pas validée, **ne pas forcer le résultat** : une hypothèse réfutée se
rapporte telle quelle, avec son interprétation. C'est un résultat scientifique, pas un
échec de projet.

- [ ] **Step 6 : Commit**

```bash
git add traitement/h1_concentration.py tests/test_h1_concentration.py
git commit -m "feat: H1 concentration du trafic (Lorenz, Gini, Zipf)"
```

---

## Task 11 : H2 — Rythme circadien en heure locale

**Files:**
- Create: `traitement/h2_rythme.py`
- Test: `tests/test_h2_rythme.py`

**Interfaces:**
- Consumes: `db`, table `agg_hourly` (Task 9)
- Produits : `traitement.h2_rythme.coefficient_variation(effectifs) -> float`,
  `khi2_uniforme(effectifs) -> dict`, `analyser() -> dict`

**Hypothèse validée si** le coefficient de variation en heure locale dépasse nettement
celui en UTC — autrement dit si le rythme journalier n'apparaît qu'une fois les fuseaux
alignés.

- [ ] **Step 1 : Écrire les tests**

`tests/test_h2_rythme.py` :
```python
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
```

- [ ] **Step 2 : Lancer le test pour le voir échouer**

Run : `python -m pytest tests/test_h2_rythme.py -v`
Expected : FAIL avec `ModuleNotFoundError`

- [ ] **Step 3 : Écrire le module**

```python
"""H2 - Le rythme journalier du trafic obeit a l'heure LOCALE, pas a l'heure UTC.

Intuition : a l'echelle du globe, le pic du matin de Tokyo tombe en pleine nuit
UTC tandis que celui de New York tombe l'apres-midi. Agregees en UTC, ces pointes
se compensent et la courbe s'aplatit. Realignees sur l'heure locale de chaque
aeroport de depart, elles se superposent et le double pic journalier apparait.
"""
import json
import os

import numpy as np

import db

DOSSIER_RESULTATS = os.path.join("traitement", "resultats")


def coefficient_variation(effectifs):
    """Ecart-type rapporte a la moyenne : mesure le contraste d'une distribution,
    independamment du volume total (donc comparable entre UTC et heure locale)."""
    v = np.array(effectifs, dtype=float)
    moyenne = v.mean()
    if moyenne == 0:
        return 0.0
    return float(v.std() / moyenne)


def khi2_uniforme(effectifs):
    """Khi-deux d'ecart a une repartition uniforme sur 24 h.

    Plus il est eleve, plus la distribution s'ecarte du hasard.
    Valeur critique a 5 % pour 23 degres de liberte : 35,17.
    """
    v = np.array(effectifs, dtype=float)
    total = v.sum()
    if total == 0:
        return {"khi2": 0.0, "ddl": len(v) - 1, "critique_5pct": 35.17,
                "significatif": False}
    attendu = total / v.size
    khi2 = float(np.sum((v - attendu) ** 2 / attendu))
    return {"khi2": khi2, "ddl": int(v.size - 1), "critique_5pct": 35.17,
            "significatif": khi2 > 35.17}


def _effectifs(mode):
    lignes = db.query(
        "SELECT hour, nb_flights FROM agg_hourly WHERE mode = %s ORDER BY hour", (mode,)
    )
    par_heure = {l["hour"]: l["nb_flights"] for l in lignes}
    return [par_heure.get(h, 0) for h in range(24)]


def analyser():
    """Compare les deux referentiels horaires et tranche l'hypothese."""
    utc = _effectifs("utc")
    local = _effectifs("local")

    cv_utc = coefficient_variation(utc)
    cv_local = coefficient_variation(local)

    resultat = {
        "utc": {"effectifs": utc, "cv": round(cv_utc, 4), "khi2": khi2_uniforme(utc)},
        "local": {"effectifs": local, "cv": round(cv_local, 4),
                  "khi2": khi2_uniforme(local)},
        "gain_contraste": round(cv_local / cv_utc, 3) if cv_utc > 0 else None,
        "heure_pic_utc": int(np.argmax(utc)),
        "heure_pic_local": int(np.argmax(local)),
        "heure_creux_local": int(np.argmin(local)),
        "validee": bool(cv_local > cv_utc * 1.2),
    }

    os.makedirs(DOSSIER_RESULTATS, exist_ok=True)
    with open(os.path.join(DOSSIER_RESULTATS, "h2.json"), "w", encoding="utf-8") as f:
        json.dump(resultat, f)
    return resultat


if __name__ == "__main__":
    r = analyser()
    print(f"CV en UTC          : {r['utc']['cv']}")
    print(f"CV en heure locale : {r['local']['cv']}")
    print(f"Gain de contraste  : x{r['gain_contraste']}")
    print(f"Pic local a {r['heure_pic_local']} h, creux a {r['heure_creux_local']} h")
    print(f"H2 validee         : {r['validee']}")
```

- [ ] **Step 4 : Lancer les tests**

Run : `python -m pytest tests/test_h2_rythme.py -v`
Expected : 7 tests PASS

- [ ] **Step 5 : Exécuter l'analyse sur les données réelles**

Run : `python -m traitement.h2_rythme`
Expected : un creux en heure locale situé **entre 1 h et 5 h du matin** — le signe que
le réalignement par longitude fonctionne. Si le creux local tombe en pleine après-midi,
le signe du décalage est inversé : vérifier la formule dans `agreger_horaires`.

- [ ] **Step 6 : Commit**

```bash
git add traitement/h2_rythme.py tests/test_h2_rythme.py
git commit -m "feat: H2 rythme circadien en heure locale (CV et khi-deux)"
```

---

## Task 12 : H3 — Modèle gravitaire

**Files:**
- Create: `traitement/h3_gravite.py`
- Test: `tests/test_h3_gravite.py`

**Interfaces:**
- Consumes: `db`, tables `agg_country_pair` et `country` (Tasks 4 et 9)
- Produits : `traitement.h3_gravite.regression_gravitaire(observations) -> dict`,
  `analyser() -> dict`

C'est le modèle mathématique que l'énoncé encourage. **Hypothèse validée si** R² > 0,5,
avec `c` (effet de la distance) positif et `a`, `b` (effets du PIB) positifs.

- [ ] **Step 1 : Écrire les tests**

`tests/test_h3_gravite.py` :
```python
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
```

- [ ] **Step 2 : Lancer le test pour le voir échouer**

Run : `python -m pytest tests/test_h3_gravite.py -v`
Expected : FAIL avec `ModuleNotFoundError`

- [ ] **Step 3 : Écrire le module**

```python
"""H3 - Modele gravitaire du trafic aerien.

Par analogie avec la gravitation : le flux entre deux pays croit avec leur
"masse" economique et decroit avec la distance qui les separe.

    log(F_ij) = k + a*log(PIB_i) + b*log(PIB_j) - c*log(d_ij)

Le passage au logarithme transforme un modele multiplicatif en modele lineaire,
resoluble par moindres carres ordinaires.
"""
import json
import os

import numpy as np

import db

DOSSIER_RESULTATS = os.path.join("traitement", "resultats")
MIN_VOLS = 10            # en deca, le bruit domine
MIN_OBSERVATIONS = 10


def regression_gravitaire(observations):
    """Resout la regression log-log par moindres carres."""
    retenues = [
        o for o in observations
        if o.get("nb_flights") and o["nb_flights"] > 0
        and o.get("gdp_i") and o["gdp_i"] > 0
        and o.get("gdp_j") and o["gdp_j"] > 0
        and o.get("distance_km") and o["distance_km"] > 0
    ]

    if len(retenues) < MIN_OBSERVATIONS:
        return {"k": 0.0, "a": 0.0, "b": 0.0, "c": 0.0, "r2": 0.0,
                "nb_observations": len(retenues), "points": [],
                "message": "trop peu d'observations exploitables"}

    y = np.log(np.array([float(o["nb_flights"]) for o in retenues]))
    # Matrice de conception : [constante, log(PIB_i), log(PIB_j), -log(distance)]
    # Le signe negatif sur la distance fait que c > 0 signifie "la distance freine".
    X = np.column_stack([
        np.ones(len(retenues)),
        np.log([float(o["gdp_i"]) for o in retenues]),
        np.log([float(o["gdp_j"]) for o in retenues]),
        -np.log([float(o["distance_km"]) for o in retenues]),
    ])

    coefficients, *_ = np.linalg.lstsq(X, y, rcond=None)
    k, a, b, c = (float(v) for v in coefficients)

    predits = X @ coefficients
    residus = float(np.sum((y - predits) ** 2))
    total = float(np.sum((y - y.mean()) ** 2))
    r2 = 1 - residus / total if total > 0 else 0.0

    # Nuage observe/predit, echantillonne pour le navigateur
    pas = max(1, len(retenues) // 500)
    points = [
        {"observe": round(float(y[i]), 3), "predit": round(float(predits[i]), 3),
         "origine": retenues[i].get("origin_country"),
         "destination": retenues[i].get("dest_country")}
        for i in range(0, len(retenues), pas)
    ]

    return {"k": k, "a": a, "b": b, "c": c, "r2": float(r2),
            "nb_observations": len(retenues), "points": points}


def analyser():
    """Execute H3 sur les paires de pays reelles."""
    observations = db.query(
        "SELECT p.origin_country, p.dest_country, p.nb_flights, p.distance_km, "
        "       ci.gdp_usd AS gdp_i, cj.gdp_usd AS gdp_j "
        "FROM agg_country_pair p "
        "JOIN country ci ON ci.iso2 = p.origin_country "
        "JOIN country cj ON cj.iso2 = p.dest_country "
        "WHERE p.nb_flights >= %s AND p.origin_country <> p.dest_country",
        (MIN_VOLS,),
    )
    resultat = regression_gravitaire(observations)
    resultat["validee"] = bool(
        resultat["r2"] > 0.5 and resultat["c"] > 0
        and resultat["a"] > 0 and resultat["b"] > 0
    )
    resultat["seuils"] = {"r2_min": 0.5, "min_vols_par_paire": MIN_VOLS}
    resultat["formule"] = "log(F) = k + a*log(PIB_i) + b*log(PIB_j) - c*log(d)"

    os.makedirs(DOSSIER_RESULTATS, exist_ok=True)
    with open(os.path.join(DOSSIER_RESULTATS, "h3.json"), "w", encoding="utf-8") as f:
        json.dump(resultat, f)
    return resultat


if __name__ == "__main__":
    r = analyser()
    print(f"Observations      : {r['nb_observations']} paires de pays")
    print(f"k = {r['k']:.3f}")
    print(f"a (PIB origine)   = {r['a']:.3f}")
    print(f"b (PIB destination) = {r['b']:.3f}")
    print(f"c (frein distance)  = {r['c']:.3f}")
    print(f"R2                = {r['r2']:.3f}")
    print(f"H3 validee        : {r['validee']}")
```

- [ ] **Step 4 : Lancer les tests**

Run : `python -m pytest tests/test_h3_gravite.py -v`
Expected : 4 tests PASS. Le premier test est le plus important : il vérifie que la
régression **retrouve des coefficients connus** sur un jeu construit exprès. Si celui-là
passe, la mécanique est juste et seules les données peuvent encore surprendre.

- [ ] **Step 5 : Exécuter l'analyse sur les données réelles**

Run : `python -m traitement.h3_gravite`
Expected : plusieurs centaines de paires de pays, un `c` **positif** (la distance freine)
et un R² typiquement entre 0,4 et 0,7.

Un `c` négatif signalerait une erreur de signe dans la matrice de conception.
Un R² faible est un **résultat**, pas un bug : il se rapporte et s'interprète.

- [ ] **Step 6 : Commit**

```bash
git add traitement/h3_gravite.py tests/test_h3_gravite.py
git commit -m "feat: H3 modele gravitaire (regression log-log par moindres carres)"
```

---

## Task 13 : Services web REST — endpoints de lecture

**Files:**
- Create: `app.py`
- Test: `tests/test_api_lecture.py`

**Interfaces:**
- Consumes: `db`, `collecte.opensky.etats_temps_reel`, tables `agg_*`, fichiers
  `traitement/resultats/h{1,2,3}.json`
- Produits : une application Flask `app`, et les 10 endpoints de lecture de la spec

- [ ] **Step 1 : Écrire les tests**

`tests/test_api_lecture.py` :
```python
"""Tests des endpoints REST de lecture."""
import pytest
from app import app as application


@pytest.fixture
def client():
    application.config["TESTING"] = True
    with application.test_client() as c:
        yield c


def test_la_page_daccueil_sert_la_spa(client):
    reponse = client.get("/")
    assert reponse.status_code == 200
    assert b"<html" in reponse.data.lower()


def test_overview_renvoie_les_compteurs(client):
    reponse = client.get("/api/stats/overview")
    assert reponse.status_code == 200
    donnees = reponse.get_json()
    assert {"nb_vols", "nb_aeroports", "nb_pays", "taux_rejet",
            "periode_debut", "periode_fin"} <= set(donnees)


def test_top_airports_respecte_la_limite(client):
    reponse = client.get("/api/stats/top-airports?limit=5")
    assert reponse.status_code == 200
    assert len(reponse.get_json()) <= 5


def test_top_airports_refuse_une_limite_invalide(client):
    assert client.get("/api/stats/top-airports?limit=abc").status_code == 400
    assert client.get("/api/stats/top-airports?limit=-3").status_code == 400


def test_hourly_accepte_les_deux_modes(client):
    for mode in ("utc", "local"):
        reponse = client.get(f"/api/stats/hourly?mode={mode}")
        assert reponse.status_code == 200
        assert len(reponse.get_json()["effectifs"]) == 24


def test_hourly_refuse_un_mode_inconnu(client):
    assert client.get("/api/stats/hourly?mode=martien").status_code == 400


def test_concentration_renvoie_gini_et_lorenz(client):
    donnees = client.get("/api/stats/concentration").get_json()
    assert "gini" in donnees and "lorenz" in donnees


def test_gravity_renvoie_les_coefficients(client):
    donnees = client.get("/api/stats/gravity").get_json()
    assert {"a", "b", "c", "r2"} <= set(donnees)


def test_airports_filtre_par_pays(client):
    donnees = client.get("/api/airports?country=DZ&limit=10").get_json()
    assert all(a["iso_country"] == "DZ" for a in donnees)


def test_collect_log_est_servi(client):
    assert client.get("/api/collect-log?limit=5").status_code == 200


def test_endpoint_inexistant_renvoie_404(client):
    assert client.get("/api/nexiste-pas").status_code == 404
```

- [ ] **Step 2 : Lancer le test pour le voir échouer**

Run : `python -m pytest tests/test_api_lecture.py -v`
Expected : FAIL avec `ModuleNotFoundError: No module named 'app'`

- [ ] **Step 3 : Écrire `app.py`**

```python
"""Services web REST de l'observatoire du trafic aerien.

Ce fichier ne contient QUE des routes : la collecte vit dans collecte/,
les analyses dans traitement/. Les resultats des trois hypotheses sont lus
depuis des fichiers JSON pre-calcules, jamais recalcules a la volee.
"""
import json
import os

from flask import Flask, jsonify, make_response, render_template, request

import db

app = Flask(__name__)

DOSSIER_RESULTATS = os.path.join("traitement", "resultats")


def _entier_positif(nom, defaut, maximum):
    """Lit un parametre entier de la requete, ou leve ValueError."""
    brut = request.args.get(nom)
    if brut is None:
        return defaut
    valeur = int(brut)          # leve ValueError si ce n'est pas un entier
    if valeur <= 0 or valeur > maximum:
        raise ValueError(f"{nom} doit etre compris entre 1 et {maximum}")
    return valeur


def _lire_resultat(nom):
    """Relit un resultat d'analyse pre-calcule."""
    chemin = os.path.join(DOSSIER_RESULTATS, f"{nom}.json")
    if not os.path.exists(chemin):
        return None
    with open(chemin, encoding="utf-8") as fichier:
        return json.load(fichier)


@app.errorhandler(ValueError)
def parametre_invalide(erreur):
    return make_response(jsonify({"erreur": str(erreur)}), 400)


@app.route("/")
def index():
    """Unique page HTML : c'est une Single Page Application."""
    return render_template("index.html")


@app.route("/api/stats/overview", methods=["GET"])
def overview():
    vols = db.query(
        "SELECT COUNT(*) AS total, "
        "       SUM(is_valid) AS valides, "
        "       MIN(first_seen) AS debut, MAX(first_seen) AS fin FROM flight"
    )[0]
    total = vols["total"] or 0
    valides = int(vols["valides"] or 0)
    return make_response(jsonify({
        "nb_vols": total,
        "nb_vols_valides": valides,
        "taux_rejet": round(100 * (total - valides) / total, 2) if total else 0,
        "nb_aeroports": db.query(
            "SELECT COUNT(*) AS n FROM agg_airport_traffic")[0]["n"],
        "nb_pays": db.query(
            "SELECT COUNT(DISTINCT origin_country) AS n FROM agg_country_pair")[0]["n"],
        "nb_routes": db.query("SELECT COUNT(*) AS n FROM agg_route")[0]["n"],
        "periode_debut": str(vols["debut"]) if vols["debut"] else None,
        "periode_fin": str(vols["fin"]) if vols["fin"] else None,
    }), 200)


@app.route("/api/stats/top-airports", methods=["GET"])
def top_airports():
    limite = _entier_positif("limit", 20, 200)
    lignes = db.query(
        "SELECT a.airport_ident, ap.name, ap.iso_country, ap.latitude, ap.longitude, "
        "       a.nb_departures, a.nb_arrivals, a.nb_total, a.share, a.rank_traffic "
        "FROM agg_airport_traffic a JOIN airport ap ON ap.ident = a.airport_ident "
        "ORDER BY a.nb_total DESC LIMIT %s",
        (limite,),
    )
    return make_response(jsonify(lignes), 200)


@app.route("/api/stats/concentration", methods=["GET"])
def concentration():
    resultat = _lire_resultat("h1")
    if resultat is None:
        return make_response(
            jsonify({"erreur": "analyse H1 non calculee, lancer traitement.h1_concentration"}),
            404)
    return make_response(jsonify(resultat), 200)


@app.route("/api/stats/hourly", methods=["GET"])
def hourly():
    mode = request.args.get("mode", "local")
    if mode not in ("utc", "local"):
        raise ValueError("mode doit valoir 'utc' ou 'local'")

    resultat = _lire_resultat("h2")
    if resultat is None:
        return make_response(
            jsonify({"erreur": "analyse H2 non calculee, lancer traitement.h2_rythme"}),
            404)
    reponse = dict(resultat[mode])
    reponse["mode"] = mode
    reponse["comparaison"] = {
        "cv_utc": resultat["utc"]["cv"],
        "cv_local": resultat["local"]["cv"],
        "gain_contraste": resultat["gain_contraste"],
        "validee": resultat["validee"],
    }
    return make_response(jsonify(reponse), 200)


@app.route("/api/stats/gravity", methods=["GET"])
def gravity():
    resultat = _lire_resultat("h3")
    if resultat is None:
        return make_response(
            jsonify({"erreur": "analyse H3 non calculee, lancer traitement.h3_gravite"}),
            404)
    return make_response(jsonify(resultat), 200)


@app.route("/api/stats/monthly", methods=["GET"])
def monthly():
    """Parts mensuelles. On expose des PARTS et non des volumes : la couverture
    du reseau OpenSky a evolue, les volumes bruts ne sont pas comparables."""
    aeroport = request.args.get("airport")
    if aeroport:
        lignes = db.query(
            "SELECT ym, airport_ident, nb_flights, share FROM agg_monthly "
            "WHERE airport_ident = %s ORDER BY ym", (aeroport,)
        )
    else:
        lignes = db.query(
            "SELECT ym, SUM(nb_flights) AS nb_flights FROM agg_monthly "
            "GROUP BY ym ORDER BY ym"
        )
    return make_response(jsonify(lignes), 200)


@app.route("/api/routes", methods=["GET"])
def routes():
    limite = _entier_positif("limit", 200, 2000)
    lignes = db.query(
        "SELECT r.dep_airport, r.arr_airport, r.nb_flights, r.distance_km, "
        "       d.latitude AS dep_lat, d.longitude AS dep_lon, "
        "       a.latitude AS arr_lat, a.longitude AS arr_lon "
        "FROM agg_route r "
        "JOIN airport d ON d.ident = r.dep_airport "
        "JOIN airport a ON a.ident = r.arr_airport "
        "ORDER BY r.nb_flights DESC LIMIT %s",
        (limite,),
    )
    return make_response(jsonify(lignes), 200)


@app.route("/api/airports", methods=["GET"])
def airports():
    limite = _entier_positif("limit", 100, 2000)
    pays = request.args.get("country")
    if pays:
        lignes = db.query(
            "SELECT ident, iata_code, name, iso_country, latitude, longitude, type "
            "FROM airport WHERE iso_country = %s ORDER BY name LIMIT %s",
            (pays.upper(), limite),
        )
    else:
        lignes = db.query(
            "SELECT ident, iata_code, name, iso_country, latitude, longitude, type "
            "FROM airport ORDER BY name LIMIT %s", (limite,)
        )
    return make_response(jsonify(lignes), 200)


@app.route("/api/live", methods=["GET"])
def live():
    """Positions instantanees des avions. Le serveur fait l'appel a OpenSky :
    le navigateur n'a ainsi jamais connaissance des identifiants."""
    from collecte import opensky
    try:
        donnees = opensky.etats_temps_reel()
    except Exception as erreur:
        return make_response(jsonify({"erreur": f"OpenSky indisponible : {erreur}"}), 503)

    avions = [
        {"icao24": e[0], "callsign": (e[1] or "").strip(),
         "pays": e[2], "longitude": e[5], "latitude": e[6],
         "altitude": e[7], "cap": e[10]}
        for e in (donnees.get("states") or [])
        if e[5] is not None and e[6] is not None
    ]
    return make_response(jsonify({"time": donnees.get("time"), "avions": avions}), 200)


@app.route("/api/collect-log", methods=["GET"])
def collect_log():
    limite = _entier_positif("limit", 50, 500)
    lignes = db.query(
        "SELECT source, window_begin, window_end, nb_rows, status, message, collected_at "
        "FROM collect_log ORDER BY collected_at DESC LIMIT %s", (limite,)
    )
    for ligne in lignes:
        for cle in ("window_begin", "window_end", "collected_at"):
            if ligne[cle] is not None:
                ligne[cle] = str(ligne[cle])
    return make_response(jsonify(lignes), 200)


if __name__ == "__main__":
    app.run(debug=True, port=5000)
```

- [ ] **Step 4 : Créer un gabarit minimal pour que la route `/` réponde**

`templates/index.html` (provisoire, étoffé en Task 15) :
```html
<!DOCTYPE html>
<html lang="fr">
<head><meta charset="utf-8"><title>Observatoire du trafic aérien</title></head>
<body><h1>Observatoire du trafic aérien</h1></body>
</html>
```

- [ ] **Step 5 : Lancer les tests**

Run : `python -m pytest tests/test_api_lecture.py -v`
Expected : 11 tests PASS

- [ ] **Step 6 : Vérifier manuellement avec curl**

Lancer `python app.py` dans un terminal, puis dans un autre :
```bash
curl -s localhost:5000/api/stats/overview | python -m json.tool
curl -s "localhost:5000/api/stats/top-airports?limit=3" | python -m json.tool
curl -s -o /dev/null -w "%{http_code}\n" "localhost:5000/api/stats/hourly?mode=martien"
```
Expected : les deux premiers renvoient du JSON cohérent, le troisième affiche `400`.

- [ ] **Step 7 : Commit**

```bash
git add app.py templates/index.html tests/test_api_lecture.py
git commit -m "feat: services web REST de lecture (stats, routes, aeroports, live)"
```

---

## Task 14 : CRUD REST sur les annotations

**Files:**
- Modify: `app.py` (ajout des 4 routes d'annotation)
- Test: `tests/test_api_annotations.py`

**Interfaces:**
- Consumes: `db`, table `annotation`
- Produits : `GET/POST /api/annotations`, `PUT/DELETE /api/annotations/<id>`

Un analyste annote un aéroport ou une période (« pic lié au Hajj », « grève ATC »).
Cette entité justifie l'exposition des **quatre verbes REST** — un observatoire en
lecture seule n'en démontrerait qu'un.

- [ ] **Step 1 : Écrire les tests**

`tests/test_api_annotations.py` :
```python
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
```

- [ ] **Step 2 : Lancer le test pour le voir échouer**

Run : `python -m pytest tests/test_api_annotations.py -v`
Expected : FAIL — les routes renvoient 404 ou 405

- [ ] **Step 3 : Ajouter les routes dans `app.py`**

À insérer avant le bloc `if __name__ == "__main__":` :
```python
SCOPES_VALIDES = ("airport", "country", "period")


def _lire_formulaire_annotation():
    """Valide et normalise les champs d'une annotation."""
    scope = request.form.get("scope", "").strip()
    if scope not in SCOPES_VALIDES:
        raise ValueError(f"scope doit valoir l'un de {SCOPES_VALIDES}")
    texte = request.form.get("texte", "").strip()
    if not texte:
        raise ValueError("texte est obligatoire")
    return (
        scope,
        (request.form.get("target") or "").strip()[:16] or None,
        request.form.get("date_debut") or None,
        request.form.get("date_fin") or None,
        (request.form.get("auteur") or "anonyme").strip()[:64],
        texte,
    )


@app.route("/api/annotations", methods=["GET"])
def lister_annotations():
    lignes = db.query(
        "SELECT id, scope, target, date_debut, date_fin, auteur, texte, created_at "
        "FROM annotation ORDER BY created_at DESC"
    )
    for ligne in lignes:
        for cle in ("date_debut", "date_fin", "created_at"):
            if ligne[cle] is not None:
                ligne[cle] = str(ligne[cle])
    return make_response(jsonify(lignes), 200)


@app.route("/api/annotations", methods=["POST"])
def creer_annotation():
    valeurs = _lire_formulaire_annotation()
    conn = db.get_connection()
    try:
        with conn.cursor() as curseur:
            curseur.execute(
                "INSERT INTO annotation (scope, target, date_debut, date_fin, auteur, texte) "
                "VALUES (%s, %s, %s, %s, %s, %s)",
                valeurs,
            )
            identifiant = curseur.lastrowid
        conn.commit()
    finally:
        conn.close()
    return make_response(jsonify({"id": identifiant}), 201)


@app.route("/api/annotations/<int:identifiant>", methods=["PUT"])
def modifier_annotation(identifiant):
    valeurs = _lire_formulaire_annotation()
    nb = db.execute(
        "UPDATE annotation SET scope = %s, target = %s, date_debut = %s, "
        "date_fin = %s, auteur = %s, texte = %s WHERE id = %s",
        valeurs + (identifiant,),
    )
    if nb == 0:
        # Aucune ligne touchee : soit l'id n'existe pas, soit rien n'a change.
        # On distingue les deux cas, sinon une modification a l'identique
        # renverrait un 404 trompeur.
        existe = db.query("SELECT id FROM annotation WHERE id = %s", (identifiant,))
        if not existe:
            return make_response(jsonify({"erreur": "annotation introuvable"}), 404)
    return make_response(jsonify({"id": identifiant}), 200)


@app.route("/api/annotations/<int:identifiant>", methods=["DELETE"])
def supprimer_annotation(identifiant):
    nb = db.execute("DELETE FROM annotation WHERE id = %s", (identifiant,))
    if nb == 0:
        return make_response(jsonify({"erreur": "annotation introuvable"}), 404)
    return make_response("", 204)
```

- [ ] **Step 4 : Lancer les tests**

Run : `python -m pytest tests/test_api_annotations.py -v`
Expected : 8 tests PASS

- [ ] **Step 5 : Vérifier les quatre verbes au curl (étape ARC du TP8)**

```bash
ID=$(curl -s -X POST localhost:5000/api/annotations \
  -d "scope=airport&target=DAAG&texte=Essai manuel&auteur=equipe" | python -c "import sys,json;print(json.load(sys.stdin)['id'])")
curl -s localhost:5000/api/annotations | python -m json.tool | head -20
curl -s -o /dev/null -w "PUT    %{http_code}\n" -X PUT localhost:5000/api/annotations/$ID \
  -d "scope=airport&target=DAAG&texte=Essai modifie"
curl -s -o /dev/null -w "DELETE %{http_code}\n" -X DELETE localhost:5000/api/annotations/$ID
```
Expected : `PUT 200` puis `DELETE 204`.

- [ ] **Step 6 : Commit**

```bash
git add app.py tests/test_api_annotations.py
git commit -m "feat: CRUD REST complet sur les annotations"
```

---

## Task 15 : Socle de la SPA — page, styles, couche d'appel REST

**Files:**
- Create: `templates/index.html` (remplace le gabarit provisoire), `static/css/style.css`,
  `static/js/api.js`, `static/js/dashboard.js`, `static/vendor/` (Chart.js, Leaflet)
- Test: `tests/test_spa.py`

**Interfaces:**
- Consumes: les endpoints de lecture (Task 13) et le CRUD (Task 14)
- Produits (globaux JS) : `API.get(chemin)`, `API.post(chemin, donnees)`,
  `API.put(chemin, donnees)`, `API.delete(chemin)`, `Dashboard.afficherOnglet(nom)`

### Système visuel — valeurs imposées

Ces couleurs ont été **validées par le script `validate_palette.js`** (séparation
daltonisme protan/tritan, contraste sur fond, bande de luminosité) en mode clair **et**
sombre. Ne pas les remplacer par des couleurs choisies à l'œil.

| Rôle | Clair | Sombre |
|---|---|---|
| Surface | `#fcfcfb` | `#1a1a19` |
| Texte principal | `#0b0b0b` | `#ffffff` |
| Texte secondaire | `#52514e` | `#c3c2b7` |
| Série 1 (bleu) | `#2a78d6` | `#3987e5` |
| Série 2 (orange) | `#eb6834` | `#d95926` |
| Grille / repère | `#e5e4e0` | `#383835` |

Règles non négociables, valables pour **tous** les graphiques du tableau de bord :

- **Deux séries au maximum** par graphique, toujours dans l'ordre bleu puis orange.
- **Une seule échelle par axe.** Jamais deux axes y de grandeurs différentes.
- **Les droites de référence** (diagonale d'égalité de Lorenz, droite `y = x` du nuage
  observé/prédit) sont en **gris pointillé** : ce sont des repères, pas des séries.
- **Légende dès deux séries** ; aucune légende pour une série unique, le titre suffit.
- **Grille discrète**, axes effacés, marques fines (lignes de 2 px, points d'au moins 8 px).
- **Infobulles au survol activées partout** — un graphique HTML est interactif par nature.
- **Le texte porte les couleurs de texte**, jamais la couleur d'une série.

- [ ] **Step 1 : Télécharger Chart.js et Leaflet en local**

```bash
mkdir -p static/vendor
curl -sL -o static/vendor/chart.umd.js https://cdn.jsdelivr.net/npm/chart.js@4.4.4/dist/chart.umd.js
curl -sL -o static/vendor/leaflet.js  https://unpkg.com/leaflet@1.9.4/dist/leaflet.js
curl -sL -o static/vendor/leaflet.css https://unpkg.com/leaflet@1.9.4/dist/leaflet.css
mkdir -p static/vendor/images
for img in marker-icon.png marker-shadow.png; do
  curl -sL -o static/vendor/images/$img https://unpkg.com/leaflet@1.9.4/dist/images/$img
done
du -sh static/vendor
```
Expected : environ 400 Ko au total.

Pourquoi en local et non par CDN : si le réseau de la salle est indisponible pendant la
soutenance, un tableau de bord dépendant d'un CDN n'affiche plus rien.

- [ ] **Step 2 : Écrire le test**

`tests/test_spa.py` :
```python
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
```

- [ ] **Step 3 : Lancer le test pour le voir échouer**

Run : `python -m pytest tests/test_spa.py -v`
Expected : FAIL — les onglets n'existent pas dans le gabarit provisoire

- [ ] **Step 4 : Écrire `templates/index.html`**

```html
<!DOCTYPE html>
<html lang="fr">
<head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>Observatoire du trafic aérien mondial</title>
    <link rel="stylesheet" href="{{ url_for('static', filename='vendor/leaflet.css') }}">
    <link rel="stylesheet" href="{{ url_for('static', filename='css/style.css') }}">
</head>
<body class="viz-root">

<header class="entete">
    <div>
        <h1>Observatoire du trafic aérien mondial</h1>
        <p class="sous-titre">Qu'est-ce qui détermine la structure du trafic aérien ?</p>
    </div>
    <button id="bascule-theme" class="bouton-discret" type="button">Mode sombre</button>
</header>

<nav class="onglets" role="tablist">
    <button class="onglet actif" data-onglet="apercu" role="tab">Vue d'ensemble</button>
    <button class="onglet" data-onglet="h1" role="tab">H1 · Concentration</button>
    <button class="onglet" data-onglet="h2" role="tab">H2 · Rythme</button>
    <button class="onglet" data-onglet="h3" role="tab">H3 · Gravité</button>
    <button class="onglet" data-onglet="live" role="tab">Temps réel</button>
    <button class="onglet" data-onglet="methodo" role="tab">Méthodologie</button>
    <button class="onglet" data-onglet="annotations" role="tab">Annotations</button>
</nav>

<main>
    <section id="panneau-apercu" class="panneau actif">
        <div id="tuiles" class="tuiles"></div>
        <figure class="carte-figure">
            <figcaption>Aéroports, dimensionnés par volume de trafic</figcaption>
            <div id="carte-monde" class="carte"></div>
        </figure>
        <figure>
            <figcaption>Les 20 aéroports les plus actifs</figcaption>
            <canvas id="graphe-top20" height="420"></canvas>
        </figure>
    </section>

    <section id="panneau-h1" class="panneau">
        <h2>H1 — Le trafic est très inégalement réparti</h2>
        <p id="verdict-h1" class="verdict"></p>
        <div class="grille-deux">
            <figure>
                <figcaption>Courbe de Lorenz — l'écart à la diagonale mesure l'inégalité</figcaption>
                <canvas id="graphe-lorenz" height="340"></canvas>
            </figure>
            <figure>
                <figcaption>Rang contre fréquence, en échelles logarithmiques</figcaption>
                <canvas id="graphe-zipf" height="340"></canvas>
            </figure>
        </div>
        <button class="bouton-discret bascule-table" data-cible="table-h1">
            Afficher les données
        </button>
        <div id="table-h1" class="table-donnees" hidden></div>
    </section>

    <section id="panneau-h2" class="panneau">
        <h2>H2 — Le rythme journalier suit l'heure locale</h2>
        <p id="verdict-h2" class="verdict"></p>
        <figure>
            <figcaption>Départs par heure : en temps universel et en heure locale</figcaption>
            <canvas id="graphe-horaire" height="380"></canvas>
        </figure>
        <button class="bouton-discret bascule-table" data-cible="table-h2">
            Afficher les données
        </button>
        <div id="table-h2" class="table-donnees" hidden></div>
    </section>

    <section id="panneau-h3" class="panneau">
        <h2>H3 — Le modèle gravitaire</h2>
        <p class="formule">log(F) = k + a·log(PIB<sub>i</sub>) + b·log(PIB<sub>j</sub>) − c·log(d)</p>
        <p id="verdict-h3" class="verdict"></p>
        <div id="coefficients" class="tuiles"></div>
        <figure>
            <figcaption>Trafic observé contre trafic prédit par le modèle (échelles log)</figcaption>
            <canvas id="graphe-gravite" height="420"></canvas>
        </figure>
    </section>

    <section id="panneau-live" class="panneau">
        <h2>Avions actuellement en vol</h2>
        <p id="info-live" class="sous-titre"></p>
        <div id="carte-live" class="carte haute"></div>
    </section>

    <section id="panneau-methodo" class="panneau">
        <h2>Chaîne de collecte et qualité des données</h2>
        <div id="qualite" class="tuiles"></div>
        <div class="encart-avertissement">
            <strong>Biais de couverture assumé.</strong>
            Le réseau OpenSky repose sur des récepteurs bénévoles dont le nombre
            a crû au fil des mois. Les volumes anciens sont donc mécaniquement
            plus faibles. Toute comparaison entre périodes se fait en
            <strong>parts</strong>, jamais en volumes absolus.
        </div>
        <h3>Journal de collecte</h3>
        <div id="journal" class="table-donnees"></div>
    </section>

    <section id="panneau-annotations" class="panneau">
        <h2>Annotations de l'analyste</h2>
        <form id="form-annotation" class="formulaire">
            <input type="hidden" id="annotation-id">
            <label>Portée
                <select id="annotation-scope" required>
                    <option value="airport">Aéroport</option>
                    <option value="country">Pays</option>
                    <option value="period">Période</option>
                </select>
            </label>
            <label>Cible <input type="text" id="annotation-target" maxlength="16"
                                placeholder="DAAG"></label>
            <label>Du <input type="date" id="annotation-debut"></label>
            <label>Au <input type="date" id="annotation-fin"></label>
            <label>Auteur <input type="text" id="annotation-auteur" maxlength="64"></label>
            <label class="pleine-largeur">Observation
                <textarea id="annotation-texte" required rows="3"></textarea>
            </label>
            <div class="actions">
                <button type="submit" id="btn-enregistrer">Enregistrer</button>
                <button type="button" id="btn-annuler" hidden>Annuler</button>
            </div>
        </form>
        <div id="liste-annotations" class="table-donnees"></div>
    </section>
</main>

<script src="{{ url_for('static', filename='vendor/chart.umd.js') }}"></script>
<script src="{{ url_for('static', filename='vendor/leaflet.js') }}"></script>
<script src="{{ url_for('static', filename='js/api.js') }}"></script>
<script src="{{ url_for('static', filename='js/charts.js') }}"></script>
<script src="{{ url_for('static', filename='js/map.js') }}"></script>
<script src="{{ url_for('static', filename='js/dashboard.js') }}"></script>
</body>
</html>
```

- [ ] **Step 5 : Écrire `static/css/style.css`**

```css
/* Systeme visuel de l'observatoire.
   Les couleurs de series sont validees (daltonisme et contraste) :
   ne pas les remplacer par des couleurs choisies a l'oeil. */

.viz-root {
    color-scheme: light;
    --surface-1: #fcfcfb;
    --surface-2: #f4f3f0;
    --text-primary: #0b0b0b;
    --text-secondary: #52514e;
    --grille: #e5e4e0;
    --serie-1: #2a78d6;
    --serie-2: #eb6834;
}

@media (prefers-color-scheme: dark) {
    :root:where(:not([data-theme="light"])) .viz-root {
        color-scheme: dark;
        --surface-1: #1a1a19;
        --surface-2: #242423;
        --text-primary: #ffffff;
        --text-secondary: #c3c2b7;
        --grille: #383835;
        --serie-1: #3987e5;
        --serie-2: #d95926;
    }
}

:root[data-theme="dark"] .viz-root {
    color-scheme: dark;
    --surface-1: #1a1a19;
    --surface-2: #242423;
    --text-primary: #ffffff;
    --text-secondary: #c3c2b7;
    --grille: #383835;
    --serie-1: #3987e5;
    --serie-2: #d95926;
}

* { box-sizing: border-box; }

body {
    margin: 0;
    padding: 0 2rem 4rem;
    background: var(--surface-1);
    color: var(--text-primary);
    font-family: system-ui, -apple-system, "Segoe UI", Roboto, sans-serif;
    line-height: 1.5;
}

.entete {
    display: flex;
    align-items: flex-start;
    justify-content: space-between;
    gap: 1rem;
    padding: 2rem 0 1rem;
}

h1 { font-size: 1.6rem; margin: 0; letter-spacing: -0.01em; }
h2 { font-size: 1.2rem; margin: 0 0 0.5rem; }
h3 { font-size: 1rem; margin: 1.5rem 0 0.5rem; }
.sous-titre { color: var(--text-secondary); margin: 0.25rem 0 0; }

/* Onglets */
.onglets {
    display: flex;
    flex-wrap: wrap;
    gap: 0.25rem;
    border-bottom: 1px solid var(--grille);
    margin-bottom: 1.5rem;
}

.onglet {
    background: none;
    border: none;
    border-bottom: 2px solid transparent;
    color: var(--text-secondary);
    cursor: pointer;
    font-size: 0.9rem;
    padding: 0.6rem 0.9rem;
}

.onglet:hover { color: var(--text-primary); }
.onglet.actif { border-bottom-color: var(--serie-1); color: var(--text-primary); }

.panneau { display: none; }
.panneau.actif { display: block; }

/* Tuiles de chiffres cles */
.tuiles {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(170px, 1fr));
    gap: 0.75rem;
    margin-bottom: 1.5rem;
}

.tuile {
    background: var(--surface-2);
    border-radius: 8px;
    padding: 1rem;
}

.tuile .valeur {
    display: block;
    font-size: 1.6rem;
    font-variant-numeric: tabular-nums;
    font-weight: 600;
}

.tuile .libelle {
    color: var(--text-secondary);
    font-size: 0.8rem;
}

/* Figures et graphiques */
figure { margin: 0 0 2rem; }

figcaption {
    color: var(--text-secondary);
    font-size: 0.85rem;
    margin-bottom: 0.6rem;
}

.grille-deux {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(380px, 1fr));
    gap: 1.5rem;
}

.carte { height: 420px; border-radius: 8px; }
.carte.haute { height: 560px; }

.verdict {
    border-left: 3px solid var(--grille);
    font-size: 0.95rem;
    margin: 0 0 1.25rem;
    padding-left: 0.8rem;
}

.verdict.validee { border-left-color: var(--serie-1); }
.verdict.refutee { border-left-color: var(--serie-2); }

.formule {
    background: var(--surface-2);
    border-radius: 6px;
    font-family: ui-monospace, "SF Mono", Menlo, monospace;
    padding: 0.6rem 0.8rem;
}

.encart-avertissement {
    background: var(--surface-2);
    border-left: 3px solid var(--serie-2);
    border-radius: 0 6px 6px 0;
    font-size: 0.9rem;
    margin: 1.5rem 0;
    padding: 0.9rem 1rem;
}

/* Tables de donnees (alternative accessible aux graphiques) */
.table-donnees { overflow-x: auto; }

table { border-collapse: collapse; font-size: 0.85rem; width: 100%; }

th, td {
    border-bottom: 1px solid var(--grille);
    padding: 0.4rem 0.6rem;
    text-align: left;
}

th { color: var(--text-secondary); font-weight: 600; }
td.nombre, th.nombre { font-variant-numeric: tabular-nums; text-align: right; }

/* Formulaires et boutons */
.formulaire {
    display: grid;
    gap: 0.75rem;
    grid-template-columns: repeat(auto-fit, minmax(170px, 1fr));
    margin-bottom: 2rem;
}

.formulaire label {
    color: var(--text-secondary);
    display: flex;
    flex-direction: column;
    font-size: 0.8rem;
    gap: 0.25rem;
}

.formulaire .pleine-largeur { grid-column: 1 / -1; }
.formulaire .actions { align-items: end; display: flex; gap: 0.5rem; }

input, select, textarea {
    background: var(--surface-1);
    border: 1px solid var(--grille);
    border-radius: 6px;
    color: var(--text-primary);
    font: inherit;
    padding: 0.45rem 0.6rem;
}

button[type="submit"] {
    background: var(--serie-1);
    border: none;
    border-radius: 6px;
    color: #ffffff;
    cursor: pointer;
    font: inherit;
    padding: 0.5rem 1rem;
}

.bouton-discret {
    background: none;
    border: 1px solid var(--grille);
    border-radius: 6px;
    color: var(--text-secondary);
    cursor: pointer;
    font-size: 0.85rem;
    padding: 0.4rem 0.8rem;
}

.bouton-discret:hover { color: var(--text-primary); }

.erreur { color: var(--serie-2); }

@media (max-width: 640px) {
    body { padding: 0 1rem 3rem; }
    .grille-deux { grid-template-columns: 1fr; }
}
```

- [ ] **Step 6 : Écrire `static/js/api.js`**

```javascript
'use strict';

/* Couche d'appel aux services web REST.
   On utilise fetch plutot que XMLHttpRequest : c'est la meme technique AJAX,
   dans sa forme moderne, en nettement plus lisible. */

const API = {
    async get(chemin) {
        const reponse = await fetch(chemin);
        if (!reponse.ok) {
            throw new Error(`GET ${chemin} a echoue (HTTP ${reponse.status})`);
        }
        return reponse.json();
    },

    // Les trois methodes d'ecriture envoient un formulaire encode,
    // comme au TP8, ce que Flask lit dans request.form
    async post(chemin, donnees) {
        const reponse = await fetch(chemin, {
            method: 'POST',
            body: new URLSearchParams(donnees)
        });
        if (!reponse.ok) {
            throw new Error(`POST ${chemin} a echoue (HTTP ${reponse.status})`);
        }
        return reponse.json();
    },

    async put(chemin, donnees) {
        const reponse = await fetch(chemin, {
            method: 'PUT',
            body: new URLSearchParams(donnees)
        });
        if (!reponse.ok) {
            throw new Error(`PUT ${chemin} a echoue (HTTP ${reponse.status})`);
        }
        return reponse.json();
    },

    async delete(chemin) {
        const reponse = await fetch(chemin, { method: 'DELETE' });
        if (!reponse.ok && reponse.status !== 204) {
            throw new Error(`DELETE ${chemin} a echoue (HTTP ${reponse.status})`);
        }
        return true;
    }
};

/* Lit une couleur du systeme visuel depuis le CSS.
   Les graphiques suivent ainsi automatiquement le mode clair ou sombre,
   sans dupliquer les valeurs hexadecimales dans le JavaScript. */
function couleur(nom) {
    return getComputedStyle(document.body).getPropertyValue(`--${nom}`).trim();
}

/* Formate un entier a la francaise : 1234567 -> "1 234 567" */
function nombreFr(valeur) {
    return Number(valeur || 0).toLocaleString('fr-FR');
}

/* Construit une table HTML, alternative accessible aux graphiques. */
function construireTable(colonnes, lignes) {
    const entetes = colonnes
        .map((c) => `<th class="${c.nombre ? 'nombre' : ''}">${c.titre}</th>`)
        .join('');
    const corps = lignes.map((ligne) => {
        const cellules = colonnes
            .map((c) => `<td class="${c.nombre ? 'nombre' : ''}">${ligne[c.cle] ?? ''}</td>`)
            .join('');
        return `<tr>${cellules}</tr>`;
    }).join('');
    return `<table><thead><tr>${entetes}</tr></thead><tbody>${corps}</tbody></table>`;
}
```

- [ ] **Step 7 : Lancer les tests**

Run : `python -m pytest tests/test_spa.py -v`
Expected : 4 tests PASS

- [ ] **Step 8 : Commit**

```bash
git add templates/index.html static/css/style.css static/js/api.js static/vendor tests/test_spa.py
git commit -m "feat: socle de la SPA (onglets, systeme visuel valide, couche REST)"
```

---

## Task 16 : Graphiques des trois hypothèses

**Files:**
- Create: `static/js/charts.js`
- Test: vérification visuelle guidée (étapes 3 à 6)

**Interfaces:**
- Consumes: `couleur()`, `nombreFr()` (Task 15), endpoints `/api/stats/*`
- Produits : `Graphiques.top20(donnees)`, `Graphiques.lorenz(h1)`, `Graphiques.zipf(h1)`,
  `Graphiques.horaire(h2)`, `Graphiques.gravite(h3)`

Chaque fonction détruit le graphique précédent avant d'en créer un nouveau : sans cela,
revenir sur un onglet empilerait des canevas fantômes qui réagiraient encore au survol.

- [ ] **Step 1 : Écrire `static/js/charts.js`**

```javascript
'use strict';

/* Graphiques du tableau de bord.

   Regles appliquees partout :
   - deux series au maximum, toujours bleu (serie-1) puis orange (serie-2)
   - une seule echelle par axe, jamais deux axes y
   - les droites de reference sont en gris pointille : ce sont des reperes,
     pas des series de donnees
   - legende des deux series, aucune pour une serie unique
   - grille discrete, marques fines, infobulles au survol partout
*/

const instances = {};

/* Detruit le graphique precedent attache a ce canevas.
   Sans cela, revenir sur un onglet empilerait des graphiques invisibles
   qui continueraient de repondre au survol. */
function remplacer(idCanevas, configuration) {
    if (instances[idCanevas]) {
        instances[idCanevas].destroy();
    }
    const contexte = document.getElementById(idCanevas).getContext('2d');
    instances[idCanevas] = new Chart(contexte, configuration);
    return instances[idCanevas];
}

/* Options communes : grille effacee, textes en couleur de texte,
   infobulle active au survol. */
function optionsCommunes(options = {}) {
    const texte = couleur('text-secondary');
    const grille = couleur('grille');
    return {
        responsive: true,
        maintainAspectRatio: false,
        interaction: { mode: 'nearest', intersect: false },
        plugins: {
            legend: {
                display: options.legende === true,
                position: 'top',
                align: 'end',
                labels: { color: texte, boxWidth: 12, usePointStyle: true }
            },
            tooltip: { callbacks: options.tooltip || {} }
        },
        scales: {
            x: {
                title: { display: !!options.titreX, text: options.titreX, color: texte },
                ticks: { color: texte },
                grid: { color: grille, drawTicks: false },
                border: { display: false }
            },
            y: {
                title: { display: !!options.titreY, text: options.titreY, color: texte },
                ticks: { color: texte },
                grid: { color: grille, drawTicks: false },
                border: { display: false }
            }
        }
    };
}

const Graphiques = {

    /* Les 20 aeroports les plus actifs : barres horizontales, serie unique.
       Les barres horizontales laissent la place d'ecrire les noms d'aeroports
       en entier, ce que des barres verticales obligeraient a incliner. */
    top20(donnees) {
        remplacer('graphe-top20', {
            type: 'bar',
            data: {
                labels: donnees.map((a) => a.iata_code || a.airport_ident),
                datasets: [{
                    data: donnees.map((a) => a.nb_total),
                    backgroundColor: couleur('serie-1'),
                    borderRadius: 4,
                    borderSkipped: 'start',
                    barPercentage: 0.8
                }]
            },
            options: Object.assign(optionsCommunes({
                titreX: 'Mouvements (départs + arrivées)',
                tooltip: {
                    title: (items) => donnees[items[0].dataIndex].name,
                    label: (item) => `${nombreFr(item.raw)} mouvements`
                }
            }), { indexAxis: 'y' })
        });
    },

    /* Courbe de Lorenz. La diagonale d'egalite parfaite est un REPERE
       (gris pointille), pas une serie : l'ecart entre les deux est
       exactement ce que mesure l'indice de Gini. */
    lorenz(h1) {
        remplacer('graphe-lorenz', {
            type: 'line',
            data: {
                datasets: [
                    {
                        label: 'Répartition observée',
                        data: h1.lorenz,
                        borderColor: couleur('serie-1'),
                        borderWidth: 2,
                        pointRadius: 0,
                        fill: false,
                        tension: 0
                    },
                    {
                        label: 'Égalité parfaite',
                        data: [{ x: 0, y: 0 }, { x: 1, y: 1 }],
                        borderColor: couleur('grille'),
                        borderWidth: 2,
                        borderDash: [5, 5],
                        pointRadius: 0,
                        fill: false
                    }
                ]
            },
            options: optionsCommunes({
                legende: true,
                titreX: "Part cumulée des aéroports",
                titreY: 'Part cumulée des vols',
                tooltip: {
                    label: (item) =>
                        `${(item.parsed.x * 100).toFixed(0)} % des aéroports `
                        + `→ ${(item.parsed.y * 100).toFixed(1)} % des vols`
                }
            })
        });
    },

    /* Rang contre frequence en echelles logarithmiques.
       Une loi de puissance s'y lit comme une droite : c'est tout l'interet
       du passage au logarithme. */
    zipf(h1) {
        const points = h1.zipf.points.map((p) => ({ x: p.rang, y: p.nb }));
        const premier = points[0] ? points[0].x : 1;
        const dernier = points.length ? points[points.length - 1].x : 1;
        const ajustee = [premier, dernier].map((rang) => ({
            x: rang,
            y: Math.exp(h1.zipf.ordonnee + h1.zipf.pente * Math.log(rang))
        }));

        remplacer('graphe-zipf', {
            type: 'scatter',
            data: {
                datasets: [
                    {
                        label: 'Aéroports',
                        data: points,
                        backgroundColor: couleur('serie-1'),
                        pointRadius: 4
                    },
                    {
                        label: `Ajustement (pente ${h1.zipf.pente.toFixed(2)})`,
                        data: ajustee,
                        type: 'line',
                        borderColor: couleur('serie-2'),
                        borderWidth: 2,
                        pointRadius: 0
                    }
                ]
            },
            options: Object.assign(optionsCommunes({
                legende: true,
                titreX: 'Rang (log)',
                titreY: 'Nombre de vols (log)',
                tooltip: {
                    label: (item) => `rang ${item.parsed.x} : ${nombreFr(item.parsed.y)} vols`
                }
            }), {
                scales: {
                    x: { type: 'logarithmic', title: { display: true, text: 'Rang (log)',
                         color: couleur('text-secondary') },
                         ticks: { color: couleur('text-secondary') },
                         grid: { color: couleur('grille') }, border: { display: false } },
                    y: { type: 'logarithmic', title: { display: true,
                         text: 'Nombre de vols (log)', color: couleur('text-secondary') },
                         ticks: { color: couleur('text-secondary') },
                         grid: { color: couleur('grille') }, border: { display: false } }
                }
            })
        });
    },

    /* Les deux distributions horaires sur UN SEUL axe y : elles comptent
       la meme chose (des departs), donc elles sont directement comparables.
       C'est precisement la superposition qui rend l'hypothese lisible. */
    horaire(h2) {
        remplacer('graphe-horaire', {
            type: 'line',
            data: {
                labels: Array.from({ length: 24 }, (_, h) => `${h} h`),
                datasets: [
                    {
                        label: 'Heure UTC',
                        data: h2.utc,
                        borderColor: couleur('serie-1'),
                        borderWidth: 2,
                        pointRadius: 0,
                        tension: 0.3,
                        fill: false
                    },
                    {
                        label: 'Heure locale',
                        data: h2.local,
                        borderColor: couleur('serie-2'),
                        borderWidth: 2,
                        pointRadius: 0,
                        tension: 0.3,
                        fill: false
                    }
                ]
            },
            options: optionsCommunes({
                legende: true,
                titreX: 'Heure de départ',
                titreY: 'Nombre de départs',
                tooltip: { label: (item) => `${item.dataset.label} : ${nombreFr(item.raw)}` }
            })
        });
    },

    /* Nuage observe contre predit. La droite y = x est un REPERE :
       un point qui tombe dessus est parfaitement predit par le modele.
       La dispersion autour de cette droite, c'est le R2 rendu visible. */
    gravite(h3) {
        const points = h3.points.map((p) => ({ x: p.predit, y: p.observe,
                                               origine: p.origine, destination: p.destination }));
        const valeurs = points.flatMap((p) => [p.x, p.y]);
        const minimum = Math.min(...valeurs);
        const maximum = Math.max(...valeurs);

        remplacer('graphe-gravite', {
            type: 'scatter',
            data: {
                datasets: [
                    {
                        label: 'Paires de pays',
                        data: points,
                        backgroundColor: couleur('serie-1'),
                        pointRadius: 4
                    },
                    {
                        label: 'Prédiction parfaite',
                        data: [{ x: minimum, y: minimum }, { x: maximum, y: maximum }],
                        type: 'line',
                        borderColor: couleur('grille'),
                        borderWidth: 2,
                        borderDash: [5, 5],
                        pointRadius: 0
                    }
                ]
            },
            options: optionsCommunes({
                legende: true,
                titreX: 'log(vols) prédit par le modèle',
                titreY: 'log(vols) observé',
                tooltip: {
                    label: (item) => {
                        const p = points[item.dataIndex];
                        const paire = p.origine ? `${p.origine} → ${p.destination}` : 'paire';
                        return `${paire} — observé ${p.y}, prédit ${p.x}`;
                    }
                }
            })
        });
    }
};
```

- [ ] **Step 2 : Vérifier la syntaxe JavaScript**

Run : `node --check static/js/charts.js`
Expected : aucune sortie (le fichier est syntaxiquement valide)

- [ ] **Step 3 : Vérification visuelle — Lorenz**

Lancer `python app.py`, ouvrir `http://127.0.0.1:5000/`, onglet **H1**.
Expected : une courbe bleue **sous** la diagonale grise pointillée, partant de (0,0) et
arrivant à (1,1). Si elle passe **au-dessus** de la diagonale, le tri des valeurs est
inversé dans `courbe_lorenz`.

- [ ] **Step 4 : Vérification visuelle — Zipf**

Onglet **H1**, graphique de droite.
Expected : un nuage de points qui s'aligne approximativement sur une droite
descendante, les deux axes étant logarithmiques. Une courbe incurvée signifie que la
distribution n'est pas une loi de puissance — c'est un résultat, à rapporter tel quel.

- [ ] **Step 5 : Vérification visuelle — rythme horaire**

Onglet **H2**.
Expected : la courbe orange (heure locale) présente un **creux marqué vers 2 h – 4 h**
et des pics en journée, là où la courbe bleue (UTC) est nettement plus plate. C'est
exactement ce que l'hypothèse prédit : voir les deux courbes se distinguer *est* le
résultat.

- [ ] **Step 6 : Vérification visuelle — gravité**

Onglet **H3**.
Expected : un nuage allongé le long de la diagonale grise. Un nuage circulaire sans
orientation signifierait un R² proche de zéro.

- [ ] **Step 7 : Commit**

```bash
git add static/js/charts.js
git commit -m "feat: graphiques des trois hypotheses (Lorenz, Zipf, horaires, gravite)"
```

---

## Task 17 : Cartes et orchestration du tableau de bord

**Files:**
- Create: `static/js/map.js`, `static/js/dashboard.js`
- Test: vérification fonctionnelle guidée (étapes 4 à 8)

**Interfaces:**
- Consumes: `API`, `Graphiques`, `couleur()`, `nombreFr()`, `construireTable()`
- Produits : `Cartes.monde(aeroports)`, `Cartes.live(avions)`, `Dashboard.afficherOnglet(nom)`

- [ ] **Step 1 : Écrire `static/js/map.js`**

```javascript
'use strict';

/* Cartes Leaflet.

   Le volume de trafic est une grandeur continue : on l'encode par la TAILLE
   des cercles et par une rampe d'une seule teinte (bleu, clair vers fonce),
   jamais par un arc-en-ciel de couleurs categorielles. */

const RAMPE_BLEUE = ['#cde2fb', '#9ec5f4', '#6da7ec', '#3987e5', '#256abf', '#104281'];

const cartes = {};

function creerCarte(idConteneur, vue) {
    if (cartes[idConteneur]) {
        return cartes[idConteneur];
    }
    const carte = L.map(idConteneur, { worldCopyJump: true }).setView(vue, 2);
    L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png', {
        attribution: '© OpenStreetMap',
        maxZoom: 10
    }).addTo(carte);
    cartes[idConteneur] = carte;
    return carte;
}

/* Rayon proportionnel a la RACINE du trafic : c'est l'AIRE du disque que
   l'oeil compare, pas son rayon. Un rayon proportionnel au volume
   exagererait massivement les plus gros hubs. */
function rayon(valeur, maximum) {
    return 3 + 14 * Math.sqrt(valeur / maximum);
}

function teinte(valeur, maximum) {
    const position = Math.sqrt(valeur / maximum);
    const index = Math.min(RAMPE_BLEUE.length - 1,
                           Math.floor(position * RAMPE_BLEUE.length));
    return RAMPE_BLEUE[index];
}

const Cartes = {

    monde(aeroports) {
        const carte = creerCarte('carte-monde', [25, 10]);
        if (carte.coucheAeroports) {
            carte.removeLayer(carte.coucheAeroports);
        }
        const maximum = Math.max(...aeroports.map((a) => a.nb_total), 1);
        const groupe = L.layerGroup();

        aeroports.forEach((a) => {
            L.circleMarker([a.latitude, a.longitude], {
                radius: rayon(a.nb_total, maximum),
                fillColor: teinte(a.nb_total, maximum),
                color: '#ffffff',       // anneau de 2 px : separe les cercles qui se chevauchent
                weight: 2,
                fillOpacity: 0.85
            })
            .bindTooltip(
                `<strong>${a.name}</strong><br>${a.iso_country} — `
                + `${nombreFr(a.nb_total)} mouvements`,
                { direction: 'top' }
            )
            .addTo(groupe);
        });

        groupe.addTo(carte);
        carte.coucheAeroports = groupe;
        setTimeout(() => carte.invalidateSize(), 50);
    },

    live(avions) {
        const carte = creerCarte('carte-live', [25, 10]);
        if (carte.coucheAvions) {
            carte.removeLayer(carte.coucheAvions);
        }
        const groupe = L.layerGroup();

        avions.forEach((avion) => {
            L.circleMarker([avion.latitude, avion.longitude], {
                radius: 2,
                fillColor: couleur('serie-1'),
                color: couleur('serie-1'),
                weight: 0,
                fillOpacity: 0.7
            })
            .bindTooltip(
                `${avion.callsign || avion.icao24} — ${avion.pays}<br>`
                + `${avion.altitude ? Math.round(avion.altitude) + ' m' : 'au sol'}`,
                { direction: 'top' }
            )
            .addTo(groupe);
        });

        groupe.addTo(carte);
        carte.coucheAvions = groupe;
        setTimeout(() => carte.invalidateSize(), 50);
    }
};
```

- [ ] **Step 2 : Écrire `static/js/dashboard.js`**

```javascript
'use strict';

/* Orchestration du tableau de bord : navigation par onglets, chargement
   des donnees a la demande, formulaire d'annotations.

   Chaque onglet charge ses donnees au PREMIER affichage seulement : inutile
   de rappeler le serveur a chaque aller-retour entre deux onglets. */

const dejaCharge = {};
let minuterieLive = null;

function tuile(libelle, valeur) {
    return `<div class="tuile"><span class="valeur">${valeur}</span>`
         + `<span class="libelle">${libelle}</span></div>`;
}

function afficherErreur(idConteneur, erreur) {
    document.getElementById(idConteneur).innerHTML =
        `<p class="erreur">Impossible de charger les données : ${erreur.message}</p>`;
}

/* ---- Onglet : vue d'ensemble ---- */
async function chargerApercu() {
    try {
        const vue = await API.get('/api/stats/overview');
        document.getElementById('tuiles').innerHTML = [
            tuile('vols collectés', nombreFr(vue.nb_vols)),
            tuile('vols exploitables', nombreFr(vue.nb_vols_valides)),
            tuile('aéroports actifs', nombreFr(vue.nb_aeroports)),
            tuile('pays reliés', nombreFr(vue.nb_pays)),
            tuile('liaisons distinctes', nombreFr(vue.nb_routes)),
            tuile('taux de rejet', `${vue.taux_rejet} %`)
        ].join('');

        const top = await API.get('/api/stats/top-airports?limit=20');
        Graphiques.top20(top);

        const pourCarte = await API.get('/api/stats/top-airports?limit=200');
        Cartes.monde(pourCarte);
    } catch (erreur) {
        afficherErreur('tuiles', erreur);
    }
}

/* ---- Onglet : H1 ---- */
async function chargerH1() {
    try {
        const h1 = await API.get('/api/stats/concentration');
        Graphiques.lorenz(h1);
        Graphiques.zipf(h1);

        const verdict = document.getElementById('verdict-h1');
        verdict.className = `verdict ${h1.validee ? 'validee' : 'refutee'}`;
        verdict.innerHTML =
            `Indice de Gini <strong>${h1.gini}</strong>. Les 10 % d'aéroports les plus `
            + `actifs concentrent <strong>${(h1.part_top_10pct * 100).toFixed(1)} %</strong> `
            + `du trafic. Pente de Zipf <strong>${h1.zipf.pente.toFixed(2)}</strong> `
            + `(R² = ${h1.zipf.r2.toFixed(3)}). `
            + `Hypothèse <strong>${h1.validee ? 'validée' : 'non validée'}</strong>.`;

        document.getElementById('table-h1').innerHTML = construireTable(
            [
                { cle: 'rang', titre: 'Rang', nombre: true },
                { cle: 'nom', titre: 'Aéroport' },
                { cle: 'pays', titre: 'Pays' },
                { cle: 'nb', titre: 'Mouvements', nombre: true }
            ],
            h1.top20.map((a, index) => ({
                rang: index + 1, nom: a.nom, pays: a.pays, nb: nombreFr(a.nb)
            }))
        );
    } catch (erreur) {
        afficherErreur('verdict-h1', erreur);
    }
}

/* ---- Onglet : H2 ---- */
async function chargerH2() {
    try {
        const utc = await API.get('/api/stats/hourly?mode=utc');
        const local = await API.get('/api/stats/hourly?mode=local');
        Graphiques.horaire({ utc: utc.effectifs, local: local.effectifs });

        const comparaison = local.comparaison;
        const verdict = document.getElementById('verdict-h2');
        verdict.className = `verdict ${comparaison.validee ? 'validee' : 'refutee'}`;
        verdict.innerHTML =
            `Contraste de la distribution horaire : <strong>${comparaison.cv_utc}</strong> `
            + `en temps universel contre <strong>${comparaison.cv_local}</strong> en heure `
            + `locale, soit un gain de <strong>×${comparaison.gain_contraste}</strong>. `
            + `Hypothèse <strong>${comparaison.validee ? 'validée' : 'non validée'}</strong>.`;

        document.getElementById('table-h2').innerHTML = construireTable(
            [
                { cle: 'heure', titre: 'Heure' },
                { cle: 'utc', titre: 'Départs (UTC)', nombre: true },
                { cle: 'local', titre: 'Départs (heure locale)', nombre: true }
            ],
            utc.effectifs.map((valeur, heure) => ({
                heure: `${heure} h`,
                utc: nombreFr(valeur),
                local: nombreFr(local.effectifs[heure])
            }))
        );
    } catch (erreur) {
        afficherErreur('verdict-h2', erreur);
    }
}

/* ---- Onglet : H3 ---- */
async function chargerH3() {
    try {
        const h3 = await API.get('/api/stats/gravity');
        Graphiques.gravite(h3);

        document.getElementById('coefficients').innerHTML = [
            tuile('a — PIB d\'origine', h3.a.toFixed(3)),
            tuile('b — PIB de destination', h3.b.toFixed(3)),
            tuile('c — frein de la distance', h3.c.toFixed(3)),
            tuile('R² — variance expliquée', h3.r2.toFixed(3)),
            tuile('paires de pays', nombreFr(h3.nb_observations))
        ].join('');

        const verdict = document.getElementById('verdict-h3');
        verdict.className = `verdict ${h3.validee ? 'validee' : 'refutee'}`;
        verdict.innerHTML = h3.validee
            ? `Le modèle explique <strong>${(h3.r2 * 100).toFixed(1)} %</strong> de la `
              + `variance. Doubler la distance divise le trafic par `
              + `<strong>${Math.pow(2, h3.c).toFixed(2)}</strong>. Hypothèse validée.`
            : `Le modèle n'explique que <strong>${(h3.r2 * 100).toFixed(1)} %</strong> de `
              + `la variance : hypothèse non validée sur ces données. `
              + `Un résultat négatif reste un résultat.`;
    } catch (erreur) {
        afficherErreur('verdict-h3', erreur);
    }
}

/* ---- Onglet : temps réel ---- */
async function rafraichirLive() {
    try {
        const donnees = await API.get('/api/live');
        Cartes.live(donnees.avions);
        document.getElementById('info-live').textContent =
            `${nombreFr(donnees.avions.length)} avions localisés — `
            + `dernière mise à jour à ${new Date().toLocaleTimeString('fr-FR')}`;
    } catch (erreur) {
        document.getElementById('info-live').innerHTML =
            `<span class="erreur">Flux temps réel indisponible : ${erreur.message}</span>`;
    }
}

function demarrerLive() {
    rafraichirLive();
    // On ne rafraichit que pendant que l'onglet est visible :
    // inutile de solliciter OpenSky quand personne ne regarde la carte.
    minuterieLive = setInterval(rafraichirLive, 10000);
}

function arreterLive() {
    if (minuterieLive) {
        clearInterval(minuterieLive);
        minuterieLive = null;
    }
}

/* ---- Onglet : méthodologie ---- */
async function chargerMethodo() {
    try {
        const vue = await API.get('/api/stats/overview');
        document.getElementById('qualite').innerHTML = [
            tuile('vols bruts collectés', nombreFr(vue.nb_vols)),
            tuile('vols retenus', nombreFr(vue.nb_vols_valides)),
            tuile('taux de rejet', `${vue.taux_rejet} %`),
            tuile('période couverte', `${vue.periode_debut} → ${vue.periode_fin}`)
        ].join('');

        const journal = await API.get('/api/collect-log?limit=100');
        document.getElementById('journal').innerHTML = construireTable(
            [
                { cle: 'source', titre: 'Source' },
                { cle: 'fenetre', titre: 'Fenêtre' },
                { cle: 'nb_rows', titre: 'Lignes', nombre: true },
                { cle: 'status', titre: 'État' },
                { cle: 'collected_at', titre: 'Horodatage' }
            ],
            journal.map((l) => ({
                source: l.source,
                fenetre: l.window_begin ? `${l.window_begin} → ${l.window_end}` : '—',
                nb_rows: nombreFr(l.nb_rows),
                status: l.status,
                collected_at: l.collected_at
            }))
        );
    } catch (erreur) {
        afficherErreur('qualite', erreur);
    }
}

/* ---- Onglet : annotations (CRUD) ---- */
async function chargerAnnotations() {
    try {
        const annotations = await API.get('/api/annotations');
        const conteneur = document.getElementById('liste-annotations');

        if (annotations.length === 0) {
            conteneur.innerHTML = '<p class="sous-titre">Aucune annotation pour le moment.</p>';
            return;
        }

        conteneur.innerHTML =
            '<table><thead><tr><th>Portée</th><th>Cible</th><th>Période</th>'
            + '<th>Auteur</th><th>Observation</th><th></th></tr></thead><tbody>'
            + annotations.map((a) => `
                <tr>
                    <td>${a.scope}</td>
                    <td>${a.target || '—'}</td>
                    <td>${a.date_debut || '—'} → ${a.date_fin || '—'}</td>
                    <td>${a.auteur}</td>
                    <td>${a.texte}</td>
                    <td>
                        <button class="bouton-discret" data-modifier="${a.id}">Modifier</button>
                        <button class="bouton-discret" data-supprimer="${a.id}">Supprimer</button>
                    </td>
                </tr>`).join('')
            + '</tbody></table>';

        conteneur.querySelectorAll('[data-supprimer]').forEach((bouton) => {
            bouton.onclick = async () => {
                if (window.confirm('Supprimer cette annotation ?')) {
                    await API.delete(`/api/annotations/${bouton.dataset.supprimer}`);
                    chargerAnnotations();
                }
            };
        });

        conteneur.querySelectorAll('[data-modifier]').forEach((bouton) => {
            bouton.onclick = () => {
                const a = annotations.find(
                    (x) => String(x.id) === bouton.dataset.modifier);
                document.getElementById('annotation-id').value = a.id;
                document.getElementById('annotation-scope').value = a.scope;
                document.getElementById('annotation-target').value = a.target || '';
                document.getElementById('annotation-debut').value = a.date_debut || '';
                document.getElementById('annotation-fin').value = a.date_fin || '';
                document.getElementById('annotation-auteur').value = a.auteur || '';
                document.getElementById('annotation-texte').value = a.texte;
                document.getElementById('btn-annuler').hidden = false;
                document.getElementById('btn-enregistrer').textContent = 'Mettre à jour';
            };
        });
    } catch (erreur) {
        afficherErreur('liste-annotations', erreur);
    }
}

function reinitialiserFormulaire() {
    document.getElementById('form-annotation').reset();
    document.getElementById('annotation-id').value = '';
    document.getElementById('btn-annuler').hidden = true;
    document.getElementById('btn-enregistrer').textContent = 'Enregistrer';
}

async function soumettreAnnotation(evenement) {
    evenement.preventDefault();
    const donnees = {
        scope: document.getElementById('annotation-scope').value,
        target: document.getElementById('annotation-target').value,
        date_debut: document.getElementById('annotation-debut').value,
        date_fin: document.getElementById('annotation-fin').value,
        auteur: document.getElementById('annotation-auteur').value,
        texte: document.getElementById('annotation-texte').value
    };
    const identifiant = document.getElementById('annotation-id').value;

    try {
        if (identifiant) {
            await API.put(`/api/annotations/${identifiant}`, donnees);
        } else {
            await API.post('/api/annotations', donnees);
        }
        reinitialiserFormulaire();
        chargerAnnotations();
    } catch (erreur) {
        window.alert(`Enregistrement impossible : ${erreur.message}`);
    }
}

/* ---- Navigation ---- */
const chargeurs = {
    apercu: chargerApercu,
    h1: chargerH1,
    h2: chargerH2,
    h3: chargerH3,
    live: demarrerLive,
    methodo: chargerMethodo,
    annotations: chargerAnnotations
};

const Dashboard = {
    afficherOnglet(nom) {
        document.querySelectorAll('.onglet').forEach((bouton) => {
            bouton.classList.toggle('actif', bouton.dataset.onglet === nom);
        });
        document.querySelectorAll('.panneau').forEach((panneau) => {
            panneau.classList.toggle('actif', panneau.id === `panneau-${nom}`);
        });

        if (nom !== 'live') {
            arreterLive();
        }
        // Les annotations et le temps reel se rechargent a chaque visite
        // (leur contenu change) ; les analyses sont figees, donc chargees une fois.
        if (!dejaCharge[nom] || nom === 'live' || nom === 'annotations') {
            dejaCharge[nom] = true;
            chargeurs[nom]();
        }
    }
};

function initialiser() {
    document.querySelectorAll('.onglet').forEach((bouton) => {
        bouton.onclick = () => Dashboard.afficherOnglet(bouton.dataset.onglet);
    });

    document.querySelectorAll('.bascule-table').forEach((bouton) => {
        bouton.onclick = () => {
            const cible = document.getElementById(bouton.dataset.cible);
            cible.hidden = !cible.hidden;
            bouton.textContent = cible.hidden ? 'Afficher les données'
                                              : 'Masquer les données';
        };
    });

    document.getElementById('form-annotation').onsubmit = soumettreAnnotation;
    document.getElementById('btn-annuler').onclick = reinitialiserFormulaire;

    document.getElementById('bascule-theme').onclick = () => {
        const sombre = document.documentElement.dataset.theme === 'dark';
        document.documentElement.dataset.theme = sombre ? 'light' : 'dark';
        document.getElementById('bascule-theme').textContent =
            sombre ? 'Mode sombre' : 'Mode clair';
        // Les graphiques lisent leurs couleurs dans le CSS : il faut les
        // reconstruire pour qu'ils adoptent les couleurs du nouveau theme.
        Object.keys(dejaCharge).forEach((nom) => { dejaCharge[nom] = false; });
        Dashboard.afficherOnglet(
            document.querySelector('.onglet.actif').dataset.onglet);
    };

    Dashboard.afficherOnglet('apercu');
}

document.addEventListener('DOMContentLoaded', initialiser);
```

- [ ] **Step 3 : Vérifier la syntaxe**

Run : `node --check static/js/map.js && node --check static/js/dashboard.js`
Expected : aucune sortie

- [ ] **Step 4 : Vérifier la navigation**

Lancer `python app.py`, ouvrir `http://127.0.0.1:5000/`, cliquer sur les 7 onglets.
Expected : aucune erreur dans la console du navigateur, et **l'URL ne change jamais** —
c'est bien une application monopage.

- [ ] **Step 5 : Vérifier la carte mondiale**

Onglet **Vue d'ensemble**.
Expected : des cercles bleus concentrés sur l'Europe, l'Amérique du Nord et l'Asie de
l'Est, les plus gros sur les hubs connus. Survoler un cercle affiche le nom de
l'aéroport et son nombre de mouvements.

- [ ] **Step 6 : Vérifier le temps réel**

Onglet **Temps réel**, patienter 30 secondes.
Expected : plusieurs milliers de points, et un horodatage qui se met à jour toutes les
10 secondes. Quitter l'onglet doit **arrêter** le rafraîchissement — à vérifier dans
l'onglet Réseau des outils de développement : plus aucun appel à `/api/live`.

- [ ] **Step 7 : Vérifier le CRUD depuis l'interface**

Onglet **Annotations** : créer une annotation, la modifier, la supprimer.
Expected : les trois opérations se reflètent immédiatement dans la table, sans
rechargement de page.

- [ ] **Step 8 : Vérifier le mode sombre**

Cliquer sur « Mode sombre ».
Expected : fond sombre, textes lisibles, **et les graphiques repeints** avec les
couleurs de la variante sombre. Si un graphique reste en couleurs claires, c'est que la
reconstruction n'a pas eu lieu.

- [ ] **Step 9 : Commit**

```bash
git add static/js/map.js static/js/dashboard.js
git commit -m "feat: cartes Leaflet et orchestration du tableau de bord"
```

---

## Task 18 : Vérification d'ensemble et livrables rédactionnels

**Files:**
- Create: `README.md` (racine — **livrable obligatoire**), `docs/rapport.md`
- Test: `tests/test_integration.py`

**Interfaces:**
- Consumes: l'ensemble du projet

Le README à la racine et le rapport sont **notés au même titre que le code**. Ils sont
planifiés avant le dernier jour parce que ce sont toujours eux qu'on sacrifie quand on
les repousse.

- [ ] **Step 1 : Écrire le test d'intégration**

`tests/test_integration.py` :
```python
"""Verifie que la chaine complete tient debout, de la collecte a la restitution."""
import json
import os
import pytest
import db
from app import app as application


@pytest.fixture
def client():
    application.config["TESTING"] = True
    with application.test_client() as c:
        yield c


def test_les_trois_canaux_ont_collecte():
    """L'enonce impose scraping + API + open data : les trois doivent avoir servi."""
    sources = {l["source"] for l in db.query(
        "SELECT DISTINCT source FROM collect_log WHERE status = 'ok'")}
    assert "ourairports" in sources, "canal open data absent"
    assert "worldbank" in sources, "canal API (indicateurs) absent"
    assert "opensky" in sources, "canal API (vols) absent"
    assert any(s.startswith("wikipedia") for s in sources), "canal scraping absent"


def test_le_volume_de_donnees_est_suffisant():
    nb = db.query("SELECT COUNT(*) AS n FROM flight WHERE is_valid = 1")[0]["n"]
    assert nb > 100000, f"seulement {nb} vols valides : relancer la collecte"


def test_les_trois_analyses_ont_produit_un_resultat():
    for nom in ("h1", "h2", "h3"):
        chemin = os.path.join("traitement", "resultats", f"{nom}.json")
        assert os.path.exists(chemin), f"{nom} non calculee"
        with open(chemin, encoding="utf-8") as fichier:
            assert "validee" in json.load(fichier)


def test_aucun_doublon_de_vol():
    ligne = db.query(
        "SELECT COUNT(*) AS total, COUNT(DISTINCT icao24, first_seen) AS uniques "
        "FROM flight")[0]
    assert ligne["total"] == ligne["uniques"]


def test_tous_les_endpoints_de_lecture_repondent(client):
    chemins = [
        "/api/stats/overview", "/api/stats/top-airports?limit=5",
        "/api/stats/concentration", "/api/stats/hourly?mode=local",
        "/api/stats/gravity", "/api/stats/monthly", "/api/routes?limit=10",
        "/api/airports?limit=10", "/api/collect-log?limit=5", "/api/annotations",
    ]
    for chemin in chemins:
        assert client.get(chemin).status_code == 200, f"{chemin} ne repond pas 200"


def test_les_agregats_sont_a_jour():
    """Un agregat perime donnerait un tableau de bord qui ment."""
    vols = db.query("SELECT COUNT(*) AS n FROM flight WHERE is_valid = 1")[0]["n"]
    agrege = db.query("SELECT SUM(nb_departures) AS n FROM agg_airport_traffic")[0]["n"]
    assert agrege == vols, "relancer traitement.agregats"
```

- [ ] **Step 2 : Lancer la suite complète**

Run : `python -m pytest tests/ -v`
Expected : **tous les tests PASS**. En cas d'échec sur `test_les_agregats_sont_a_jour`,
relancer `python -m traitement.agregats` puis les trois analyses.

- [ ] **Step 3 : Vérifier la taille et la propreté du dépôt**

```bash
du -sh .git
git count-objects -vH | grep size-pack
git ls-files | xargs du -ch 2>/dev/null | tail -1
git ls-files | grep -E "config\.py$|\.csv$|\.mp4$" || echo "OK : aucun fichier interdit suivi"
```
Expected : taille totale **bien inférieure à 20 Mo**, et aucun fichier interdit.

⚠️ Si `config.py` apparaît, il a été commité : changer immédiatement le
`client_secret` OpenSky depuis le compte, puis purger l'historique. Un secret poussé
sur un dépôt public est à considérer comme révoqué.

- [ ] **Step 4 : Écrire le `README.md` à la racine**

Structure imposée par l'énoncé — les sept rubriques sont obligatoires :

```markdown
# Observatoire du trafic aérien mondial

## Cadre du projet
Mini-projet final du module **Programmation Avancée (PRAVAN)**,
Master 1 Informatique BIG-DATA, USTHB. Encadrant : Dr. BOUBENIA Mohamed.

## Module concerné
PRAVAN — HTML, CSS, JavaScript, Python, Flask, MySQL, API REST, AJAX.

## Équipe
[Les 4 noms et prénoms]

## Concepts clés utilisés
[Chaîne de traitement de données, services web REST, SPA et AJAX, scraping,
authentification OAuth2, modèle gravitaire, indice de Gini, loi de Zipf…]

## Questions d'analyse posées
[Les trois hypothèses, avec leur méthode de vérification]

## Chaîne de collecte
[Les quatre sources, les volumes réels, la stratégie d'échantillonnage,
et le biais de couverture avec la façon dont il est traité]

## Résultats obtenus
[Les valeurs effectivement mesurées : Gini, pente de Zipf, gain de contraste
horaire, coefficients et R² du modèle gravitaire, et la conclusion
— validée ou non — pour chacune des trois hypothèses]

## Installation
```bash
pip install -r requirements.txt
cp config.example.py config.py   # puis renseigner les identifiants OpenSky
mysql -u root -ppass_root < schema.sql
```

## Collecte et traitement
```bash
python -m collecte.run_all          # les 4 sources (peut demander 2 jours de quota)
python -m traitement.nettoyage
python -m traitement.agregats
python -m traitement.h1_concentration
python -m traitement.h2_rythme
python -m traitement.h3_gravite
```

## Lancement
```bash
python app.py       # puis ouvrir http://127.0.0.1:5000/
```
```

**Renseigner les résultats avec les valeurs réellement obtenues**, en les relisant dans
`traitement/resultats/*.json`. Ne jamais recopier les valeurs attendues de ce plan.

- [ ] **Step 5 : Écrire le rapport (2 à 3 pages)**

`docs/rapport.md`, quatre parties imposées par l'énoncé :
1. **Contexte** — pourquoi la structure du trafic aérien mérite d'être étudiée
2. **Concepts clés** — concentration, rythme circadien, modèle gravitaire
3. **Motivation de chaque question** — ce que chaque hypothèse cherche à établir
4. **Interprétation des résultats** — y compris les hypothèses **non validées**, qui
   s'expliquent au lieu d'être tues, et le biais de couverture d'OpenSky

- [ ] **Step 6 : Préparer la vidéo de 3 minutes**

Déroulé proposé : contexte (20 s) → les trois questions (30 s) → chaîne de collecte,
en montrant l'onglet Méthodologie (40 s) → démonstration du tableau de bord, onglets
H1 à H3 (60 s) → carte temps réel et résultats principaux (30 s).

**La vidéo n'est pas commitée** (limite de 20 Mo) : la déposer selon les consignes de
Google Classroom.

- [ ] **Step 7 : Répétition générale**

```bash
pkill -f "python app.py" || true
python -m pytest tests/ -q
python app.py &
sleep 3
curl -s -o /dev/null -w "page d'accueil : %{http_code}\n" localhost:5000/
```
Puis parcourir les 7 onglets, console du navigateur ouverte.
Expected : **aucune erreur rouge** dans la console, les 7 onglets s'affichent, et les
trois verdicts d'hypothèse sont renseignés.

- [ ] **Step 8 : Commit final**

```bash
git add README.md docs/rapport.md tests/test_integration.py
git commit -m "docs: README, rapport et tests d'integration"
git push origin main
```

---

## Task 19 : Exploitation des données scrapées — validation croisée

> À réaliser après la Task 13 (les endpoints de lecture doivent exister).

**Files:**
- Modify: `app.py` (deux endpoints), `static/js/dashboard.js` (affichage dans Méthodologie),
  `templates/index.html` (un bloc dans l'onglet Méthodologie)
- Test: `tests/test_api_validation.py`

**Interfaces:**
- Consumes: tables `airport_traffic` et `airline` (Task 5), `agg_airport_traffic` (Task 9)
- Produits : `GET /api/stats/validation`, `GET /api/stats/top-airlines`

**Pourquoi cette tâche existe.** Sans elle, les données scrapées sur Wikipedia seraient
collectées puis jamais utilisées — un canal d'acquisition décoratif, ce qu'un correcteur
repère immédiatement. Les exploiter transforme le scraping en **validation croisée** :
notre classement d'aéroports, reconstruit à partir de vols observés, concorde-t-il avec
le classement officiel du trafic passagers ? Si oui, cela atteste la qualité de notre
collecte ; si non, c'est une limite à rapporter honnêtement.

- [ ] **Step 1 : Écrire les tests**

`tests/test_api_validation.py` :
```python
"""Tests de la validation croisee entre donnees scrapees et donnees collectees."""
import pytest
from app import app as application


@pytest.fixture
def client():
    application.config["TESTING"] = True
    with application.test_client() as c:
        yield c


def test_validation_renvoie_une_correlation(client):
    donnees = client.get("/api/stats/validation").get_json()
    assert "correlation_rangs" in donnees
    assert -1.0 <= donnees["correlation_rangs"] <= 1.0
    assert "nb_aeroports_compares" in donnees


def test_validation_renvoie_les_paires_de_rangs(client):
    donnees = client.get("/api/stats/validation").get_json()
    if donnees["nb_aeroports_compares"] > 0:
        premier = donnees["comparaison"][0]
        assert {"ident", "rang_observe", "rang_officiel", "passagers"} <= set(premier)


def test_top_airlines_respecte_la_limite(client):
    reponse = client.get("/api/stats/top-airlines?limit=5")
    assert reponse.status_code == 200
    assert len(reponse.get_json()) <= 5


def test_top_airlines_refuse_une_limite_invalide(client):
    assert client.get("/api/stats/top-airlines?limit=zero").status_code == 400
```

- [ ] **Step 2 : Lancer le test pour le voir échouer**

Run : `python -m pytest tests/test_api_validation.py -v`
Expected : FAIL — les deux endpoints renvoient 404

- [ ] **Step 3 : Ajouter les endpoints dans `app.py`**

À insérer avant le bloc `if __name__ == "__main__":` :
```python
@app.route("/api/stats/validation", methods=["GET"])
def validation_croisee():
    """Confronte notre classement (vols observes) au classement officiel
    (trafic passagers scrape sur Wikipedia).

    Une forte correlation de rangs atteste que notre collecte reflete bien
    le trafic reel, malgre la couverture partielle du reseau OpenSky.
    """
    lignes = db.query(
        "SELECT a.airport_ident AS ident, ap.name, a.rank_traffic AS rang_observe, "
        "       t.rank_world AS rang_officiel, t.passengers "
        "FROM agg_airport_traffic a "
        "JOIN airport ap ON ap.ident = a.airport_ident "
        "JOIN airport_traffic t ON t.airport_ident = a.airport_ident "
        "WHERE t.rank_world IS NOT NULL "
        "ORDER BY t.rank_world"
    )

    correlation = 0.0
    if len(lignes) >= 3:
        import numpy as np
        observes = np.array([l["rang_observe"] for l in lignes], dtype=float)
        officiels = np.array([l["rang_officiel"] for l in lignes], dtype=float)
        # Correlation de Pearson sur les RANGS, ce qui equivaut au rho de Spearman
        if observes.std() > 0 and officiels.std() > 0:
            correlation = float(np.corrcoef(observes, officiels)[0, 1])

    return make_response(jsonify({
        "nb_aeroports_compares": len(lignes),
        "correlation_rangs": round(correlation, 4),
        "interpretation": (
            "forte concordance" if correlation > 0.7
            else "concordance moderee" if correlation > 0.4
            else "faible concordance"
        ),
        "comparaison": lignes[:30],
    }), 200)


@app.route("/api/stats/top-airlines", methods=["GET"])
def top_airlines():
    """Compagnies les plus actives : le prefixe du callsign (3 lettres)
    est joint au referentiel scrape sur Wikipedia pour obtenir un vrai nom."""
    limite = _entier_positif("limit", 20, 200)
    lignes = db.query(
        "SELECT f.airline_prefix, COALESCE(al.name, f.airline_prefix) AS nom, "
        "       al.country, COUNT(*) AS nb_vols "
        "FROM flight f LEFT JOIN airline al ON al.icao_prefix = f.airline_prefix "
        "WHERE f.is_valid = 1 AND f.airline_prefix IS NOT NULL "
        "GROUP BY f.airline_prefix, al.name, al.country "
        "ORDER BY nb_vols DESC LIMIT %s",
        (limite,),
    )
    return make_response(jsonify(lignes), 200)
```

- [ ] **Step 4 : Ajouter le bloc dans l'onglet Méthodologie**

Dans `templates/index.html`, à l'intérieur de `<section id="panneau-methodo">`,
juste avant `<h3>Journal de collecte</h3>` :
```html
<h3>Validation croisée avec les données officielles</h3>
<p id="verdict-validation" class="verdict"></p>
<div id="table-validation" class="table-donnees"></div>

<h3>Compagnies les plus actives</h3>
<div id="table-compagnies" class="table-donnees"></div>
```

- [ ] **Step 5 : Afficher ces données dans `static/js/dashboard.js`**

Dans `chargerMethodo()`, juste avant le `} catch`, ajouter :
```javascript
        const validation = await API.get('/api/stats/validation');
        const verdictValidation = document.getElementById('verdict-validation');
        verdictValidation.className =
            `verdict ${validation.correlation_rangs > 0.4 ? 'validee' : 'refutee'}`;
        verdictValidation.innerHTML =
            `Notre classement, reconstruit à partir des vols observés, est comparé au `
            + `classement officiel du trafic passagers (source : Wikipedia). `
            + `Corrélation des rangs sur ${validation.nb_aeroports_compares} aéroports : `
            + `<strong>${validation.correlation_rangs}</strong> `
            + `(${validation.interpretation}).`;

        document.getElementById('table-validation').innerHTML = construireTable(
            [
                { cle: 'name', titre: 'Aéroport' },
                { cle: 'rang_observe', titre: 'Rang observé', nombre: true },
                { cle: 'rang_officiel', titre: 'Rang officiel', nombre: true },
                { cle: 'passagers', titre: 'Passagers/an', nombre: true }
            ],
            validation.comparaison.map((l) => ({
                name: l.name,
                rang_observe: l.rang_observe,
                rang_officiel: l.rang_officiel,
                passagers: nombreFr(l.passagers)
            }))
        );

        const compagnies = await API.get('/api/stats/top-airlines?limit=20');
        document.getElementById('table-compagnies').innerHTML = construireTable(
            [
                { cle: 'airline_prefix', titre: 'Code OACI' },
                { cle: 'nom', titre: 'Compagnie' },
                { cle: 'country', titre: 'Pays' },
                { cle: 'nb_vols', titre: 'Vols', nombre: true }
            ],
            compagnies.map((c) => ({
                airline_prefix: c.airline_prefix,
                nom: c.nom,
                country: c.country || '—',
                nb_vols: nombreFr(c.nb_vols)
            }))
        );
```

- [ ] **Step 6 : Lancer les tests**

Run : `python -m pytest tests/test_api_validation.py -v`
Expected : 4 tests PASS

- [ ] **Step 7 : Vérifier le résultat**

Run : `curl -s localhost:5000/api/stats/validation | python -m json.tool | head -12`
Expected : une corrélation de rangs **supérieure à 0,5**. Une corrélation faible ou
négative n'est pas un bug : elle signifie que le réseau OpenSky couvre inégalement les
grands hubs mondiaux — une limite réelle, à rapporter dans le rapport.

- [ ] **Step 8 : Commit**

```bash
git add app.py templates/index.html static/js/dashboard.js tests/test_api_validation.py
git commit -m "feat: validation croisee des donnees scrapees et top compagnies"
```

---

## Vérification finale avant remise

- [ ] Les 4 livrables existent : code, README à la racine, rapport, vidéo
- [ ] Le dépôt a été **cloné et non forké**, et pousse sur le compte de l'équipe
- [ ] `config.py` **n'est pas** dans l'historique Git
- [ ] Le dépôt pèse moins de 20 Mo
- [ ] `python -m pytest tests/ -q` : tout passe
- [ ] Les 7 onglets fonctionnent sans erreur de console
- [ ] Le README affiche les résultats **réellement mesurés**
- [ ] Les trois canaux (scraping, API, open data) sont visibles dans `collect_log`
- [ ] Le biais de couverture est documenté dans le README **et** dans l'interface
- [ ] Les hypothèses non validées sont rapportées honnêtement, pas dissimulées
- [ ] Les données scrapées sont **exploitées** et pas seulement collectées (onglet Méthodologie : validation croisée + top compagnies)
