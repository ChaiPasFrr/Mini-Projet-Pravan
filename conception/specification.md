# Observatoire du trafic aérien mondial — Spécification de conception

**Module** : Programmation Avancée (PRAVAN) — Master 1 Informatique BIG-DATA, USTHB
**Encadrant** : Dr. BOUBENIA Mohamed
**Date de rédaction** : 16 décembre 2026
**Échéance** : 31 décembre 2026 à 23h59
**Équipe** : 4 étudiants

---

## 1. Problématique

> **Qu'est-ce qui détermine la structure du trafic aérien mondial ?**

Le transport aérien relie quelques milliers d'aéroports par des centaines de milliers de
vols quotidiens. Cette structure n'est ni uniforme ni aléatoire : une poignée de hubs
concentre l'essentiel du trafic, les départs se massent à certaines heures, et les flux
entre pays semblent obéir à des régularités économiques et géographiques.

L'observatoire collecte des vols réels, les croise avec des référentiels aéroportuaires et
des indicateurs économiques, et met trois hypothèses à l'épreuve.

### Hypothèses

**H1 — Concentration.** Le trafic aérien est très inégalement réparti : une petite
fraction des aéroports concentre la majorité des vols, selon une loi de puissance.
*Vérification* : courbe de Lorenz, indice de Gini, régression rang-fréquence en log-log
(loi de Zipf). Hypothèse validée si Gini > 0,7 et si la pente de Zipf est proche de −1.

**H2 — Rythme circadien local.** Le rythme journalier du trafic est gouverné par l'heure
**locale** de l'aéroport de départ, et non par l'heure UTC.
*Vérification* : on reconstruit l'heure locale à partir de la longitude
(`heure_locale = heure_utc + longitude / 15`), puis on compare la distribution horaire des
départs dans les deux référentiels. En UTC, les pics de longitudes différentes se
compensent et la courbe s'aplatit ; en heure locale, ils s'alignent. Hypothèse validée si
le coefficient de variation de la distribution horaire est nettement supérieur en heure
locale, confirmé par un test du χ² d'écart à l'uniforme.

**H3 — Modèle gravitaire.** Le nombre de vols entre deux pays croît avec leur poids
économique et décroît avec la distance qui les sépare — l'analogue, pour les échanges, de
la loi de la gravitation.

```
log(F_ij) = k + a · log(PIB_i) + b · log(PIB_j) − c · log(d_ij) + ε
```

*Vérification* : régression linéaire multiple par moindres carrés (numpy), sur les paires
de pays reliées par au moins 10 vols. Hypothèse validée si R² > 0,5, si `c` est
significativement positif et si `a` et `b` le sont également.

C'est le modèle mathématique que l'énoncé encourage explicitement à développer.

---

## 2. Sources de données

Les trois canaux imposés par l'énoncé sont couverts. **Toutes les sources ont été testées
le 16/12/2026** ; les volumes indiqués sont mesurés, pas estimés.

| Source | Canal | Accès | Volume mesuré |
|---|---|---|---|
| **OpenSky Network** `/api/flights/all` | API REST | OAuth2 (compte gratuit) | 5 600 à 7 100 vols/heure, historique sur **1 an** |
| **OpenSky Network** `/api/states/all` | API REST | OAuth2 | 10 207 avions en vol, rafraîchi en continu |
| **OurAirports** `airports.csv` | Open data | HTTP direct, sans clé | **86 551 aéroports**, 1 169 majeurs |
| **Wikipedia** — *List of busiest airports by passenger traffic* | **Scraping** | HTML, BeautifulSoup | 37 tables exploitables |
| **Wikipedia** — *List of airline codes* | **Scraping** | HTML, BeautifulSoup | ~5 000 compagnies |
| **World Bank API** | API REST | Sans clé | PIB, population, superficie par pays |

### Authentification OpenSky

Le compte de l'équipe donne accès au flux OAuth2 *client credentials* :

```
POST https://auth.opensky-network.org/auth/realms/opensky-network/protocol/openid-connect/token
grant_type=client_credentials&client_id=...&client_secret=...
→ access_token valable 1800 s
```

**Quotas mesurés** (en-tête `X-Rate-Limit-Remaining`) : **4 000 crédits/jour**
authentifié, contre 390 en anonyme. Un appel `/flights/all` sur une fenêtre de 2 h coûte
**30 crédits** — mesuré, et non documenté publiquement. Soit **~133 appels par jour**,
c'est-à-dire **266 heures de trafic mondial achetables par jour de quota**.

Un crédit n'achète pas un vol mais un appel : un seul appel ramène *tous* les vols du
monde sur sa fenêtre, soit de 3 000 à 14 000 vols selon l'ancienneté. La consommation de
quota est donc indépendante du volume de données obtenu.

Les identifiants résident dans `config.py`, **exclu du dépôt par `.gitignore`**.
Un `config.example.py` documente les clés attendues sans les divulguer. Pousser un
`client_secret` sur un dépôt public équivaut à le révoquer.

### Stratégie d'échantillonnage

L'API n'accepte que des fenêtres de 2 h maximum. Deux jeux complémentaires :

- **Fenêtre dense** — les 7 derniers jours en continu : 84 appels, ~1,2 M de vols.
  Support de H1, H2 et H3.
- **Échantillon saisonnier** — une journée complète par mois sur 12 mois : 144 appels,
  ~430 k vols. Support de l'analyse de variation annuelle.

Total : **228 appels, soit 6 840 crédits ≈ 1,7 jour de quota**. La collecte s'étale donc
sur **deux journées civiles** (17 et 18 décembre). Le collecteur surveille
`X-Rate-Limit-Remaining` et s'interrompt proprement à l'épuisement du quota, en
journalisant la dernière fenêtre traitée : la reprise du lendemain repart exactement de
là, sans trou ni doublon (garantis par `UNIQUE (icao24, first_seen)`).

### ⚠️ Biais de couverture — à traiter explicitement

Les volumes mesurés chutent fortement sur les fenêtres anciennes :

| Fenêtre | Vols/heure |
|---|---|
| Aujourd'hui | 5 605 |
| J−1 | 7 094 |
| J−3 | 1 198 |
| J−30 | 1 526 |
| J−365 | 1 458 |

Le trafic aérien n'a pas quintuplé en un an : c'est la **couverture du réseau OpenSky**
(récepteurs bénévoles, consolidations postérieures) qui s'est densifiée.

**Conséquence méthodologique contraignante** : toute comparaison de **volumes absolus
entre époques est invalide**. L'analyse saisonnière raisonne exclusivement en **parts**
(part d'un aéroport ou d'un pays dans le total du mois). Ce biais est documenté dans le
rapport et dans l'onglet Méthodologie du tableau de bord.

---

## 3. Architecture

Quatre couches aux responsabilités disjointes. La structure du dépôt donne à voir la
chaîne de traitement : acquisition → stockage → traitement → exposition → restitution.

```
MiniProjet/
├── README.md                  # livrable obligatoire
├── requirements.txt
├── .gitignore                 # exclut config.py
├── config.example.py          # modèle, sans secrets
├── config.py                  # identifiants — NON COMMITÉ
├── schema.sql                 # DDL complet
├── db.py                      # connexion MySQL partagée
├── app.py                     # services web REST uniquement
│
├── collecte/                  # COUCHE 1 — acquisition
│   ├── opensky.py             #   API  : vols (OAuth2, fenêtres de 2 h)
│   ├── ourairports.py         #   Open data : référentiel aéroports
│   ├── wikipedia_scraper.py   #   Scraping : trafic passagers, compagnies
│   ├── worldbank.py           #   API  : PIB, population (avec cache disque)
│   └── run_all.py             #   orchestrateur + journalisation
│
├── traitement/                # COUCHE 2 — traitement et analyse
│   ├── nettoyage.py           #   filtres qualité, distance haversine
│   ├── agregats.py            #   remplit les tables agg_*
│   ├── h1_concentration.py    #   Lorenz, Gini, Zipf
│   ├── h2_rythme.py           #   heure locale vs UTC, χ²
│   └── h3_gravite.py          #   régression gravitaire
│
├── templates/index.html       # COUCHE 4 — page unique de la SPA
├── static/
│   ├── css/style.css
│   ├── js/                    #   api.js, dashboard.js, charts.js, map.js
│   └── vendor/                #   Chart.js + Leaflet en local
│
└── docs/rapport.md
```

### Justification des choix

**Pas de pandas.** Les agrégations lourdes (plusieurs millions de lignes) sont déléguées à
**MySQL** via `GROUP BY` ; `numpy` n'intervient que sur les quelques milliers de points
déjà agrégés, pour les régressions. C'est plus rapide qu'un chargement en mémoire, ça
réutilise directement les compétences du TP7, et ça réduit la surface de dépendances.

**Table d'agrégats séparée.** Avec ~1,6 M de lignes dans `flight`, un `GROUP BY` déclenché
à chaque clic ferait attendre le tableau de bord plusieurs secondes en démonstration. Les
agrégats sont recalculés en batch et lus instantanément.

**Dépendances** : `flask`, `pymysql`, `requests`, `beautifulsoup4`, `numpy`
(+ `pytest` en développement). Cinq bibliothèques matures et largement maintenues.

**`pymysql` seul, pas `flask-mysql`.** Les scripts de `collecte/` et `traitement/`
s'exécutent hors contexte Flask, alors que `flask-mysql` exige une application Flask
initialisée. Un module `db.py` unique en pymysql sert les deux mondes — c'est d'ailleurs
la bibliothèque que `flask-mysql` utilise en interne, donc une dépendance en moins.

---

## 4. Schéma MySQL

Base `db_observatoire`, en `utf8mb4`. Paramètres de connexion identiques aux TP7/TP8
(`localhost:3306`, `root` / `pass_root`).

### Référentiel

```sql
CREATE TABLE airport (
    ident             VARCHAR(8) PRIMARY KEY,   -- code ICAO
    iata_code         VARCHAR(4),
    name              VARCHAR(255),
    type              VARCHAR(32),              -- large_airport, medium_airport...
    latitude          DOUBLE,
    longitude         DOUBLE,
    elevation_ft      INT,
    continent         VARCHAR(4),
    iso_country       VARCHAR(2),
    municipality      VARCHAR(128),
    scheduled_service VARCHAR(8),
    INDEX idx_country (iso_country),
    INDEX idx_type (type)
);

CREATE TABLE country (
    iso2           VARCHAR(2) PRIMARY KEY,
    name           VARCHAR(128),
    continent      VARCHAR(4),
    population     BIGINT,
    gdp_usd        DOUBLE,
    gdp_per_capita DOUBLE,
    area_km2       DOUBLE,
    centroid_lat   DOUBLE,   -- barycentre des aéroports du pays
    centroid_lon   DOUBLE
);

CREATE TABLE airline (
    icao_prefix VARCHAR(3) PRIMARY KEY,   -- 3 premières lettres du callsign
    iata_code   VARCHAR(3),
    name        VARCHAR(128),
    country     VARCHAR(128)
);

CREATE TABLE airport_traffic (
    airport_ident VARCHAR(8),
    year          SMALLINT,
    passengers    BIGINT,
    rank_world    SMALLINT,
    PRIMARY KEY (airport_ident, year)
);
```

### Faits

```sql
CREATE TABLE flight (
    id             BIGINT AUTO_INCREMENT PRIMARY KEY,
    icao24         VARCHAR(8)  NOT NULL,
    callsign       VARCHAR(16),
    airline_prefix VARCHAR(3),
    dep_airport    VARCHAR(8),
    arr_airport    VARCHAR(8),
    first_seen     DATETIME NOT NULL,
    last_seen      DATETIME,
    duration_s     INT,
    distance_km    DOUBLE,
    is_valid       TINYINT(1) DEFAULT 1,
    reject_reason  VARCHAR(32),
    UNIQUE KEY uq_flight (icao24, first_seen),
    INDEX idx_dep (dep_airport),
    INDEX idx_arr (arr_airport),
    INDEX idx_first_seen (first_seen),
    INDEX idx_valid (is_valid)
);
```

Deux points de conception :

- **`UNIQUE (icao24, first_seen)`** rend la collecte idempotente. Les fenêtres se
  chevauchent inévitablement lors des reprises ; sans cette clé, les doublons
  s'accumuleraient et fausseraient silencieusement les trois analyses.
- **Les vols rejetés sont conservés** (`is_valid = 0` + `reject_reason`) plutôt que
  supprimés. Le taux de rejet devient ainsi une statistique calculable et affichable,
  preuve d'une démarche de qualité de données.

```sql
CREATE TABLE collect_log (
    id           INT AUTO_INCREMENT PRIMARY KEY,
    source       VARCHAR(32),
    window_begin DATETIME NULL,
    window_end   DATETIME NULL,
    nb_rows      INT,
    status       VARCHAR(16),     -- ok | erreur | vide
    message      VARCHAR(255),
    collected_at DATETIME DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE annotation (
    id         INT AUTO_INCREMENT PRIMARY KEY,
    scope      VARCHAR(16),       -- airport | country | period
    target     VARCHAR(16),
    date_debut DATE,
    date_fin   DATE,
    auteur     VARCHAR(64),
    texte      TEXT,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP
);
```

### Agrégats

```sql
CREATE TABLE agg_airport_traffic (
    airport_ident VARCHAR(8) PRIMARY KEY,
    nb_departures INT, nb_arrivals INT, nb_total INT,
    rank_traffic  INT, share DOUBLE
);

CREATE TABLE agg_hourly (
    mode       VARCHAR(8),   -- utc | local
    hour       TINYINT,
    nb_flights INT,
    PRIMARY KEY (mode, hour)
);

CREATE TABLE agg_country_pair (
    origin_country VARCHAR(2), dest_country VARCHAR(2),
    nb_flights     INT, distance_km DOUBLE,
    PRIMARY KEY (origin_country, dest_country)
);

CREATE TABLE agg_route (
    dep_airport VARCHAR(8), arr_airport VARCHAR(8),
    nb_flights  INT, distance_km DOUBLE,
    PRIMARY KEY (dep_airport, arr_airport)
);

CREATE TABLE agg_monthly (
    ym            CHAR(7),      -- AAAA-MM
    airport_ident VARCHAR(8),
    nb_flights    INT,
    share         DOUBLE,       -- part du mois, immunisée au biais de couverture
    PRIMARY KEY (ym, airport_ident)
);
```

---

## 5. Couche de collecte

Chaque module est exécutable seul et écrit une ligne dans `collect_log`.

**`collecte/opensky.py`** — obtient un token OAuth2 (renouvelé avant expiration), découpe
l'intervalle demandé en fenêtres de 2 h, appelle `/api/flights/all`, insère par lots
(`executemany`) en `INSERT IGNORE`.

Trois comportements imposés par les mesures :

- **Reprise sur erreur** : une fenêtre en échec est réessayée trois fois avec
  temporisation croissante, puis journalisée en `status = erreur` et la collecte
  continue. Une fenêtre manquante ne doit jamais interrompre les 227 autres.
- **Suivi du quota** : `X-Rate-Limit-Remaining` est lu à chaque réponse. En dessous de
  30 crédits, le collecteur s'arrête proprement plutôt que d'enchaîner des 429.
- **Reprise au bon endroit** : les fenêtres déjà traitées avec succès sont lues depuis
  `collect_log` au démarrage et ignorées, ce qui rend la relance sûre et gratuite.

**`collecte/ourairports.py`** — télécharge `airports.csv` (12,8 Mo), ne conserve que les
aéroports à service régulier ou de type `large`/`medium`, remplit `airport`.
Le CSV n'est pas commité : il est régénérable et pèserait sur la limite de 20 Mo du dépôt.

**`collecte/wikipedia_scraper.py`** — BeautifulSoup sur deux pages, avec un `User-Agent`
explicite et une temporisation entre requêtes, conformément aux usages d'un scraping
courtois. Remplit `airport_traffic` et `airline`.

**`collecte/worldbank.py`** — indicateurs `NY.GDP.MKTP.CD`, `SP.POP.TOTL`,
`NY.GDP.PCAP.CD`, `AG.SRF.TOTL.K2`. L'API s'est révélée lente par intermittence lors des
tests : les réponses sont mises en cache sur disque pour qu'un rejeu ne dépende pas de sa
disponibilité.

**`collecte/run_all.py`** — enchaîne référentiels puis vols, dans cet ordre (les clés
étrangères des vols pointent vers les aéroports).

---

## 6. Couche de traitement

**`traitement/nettoyage.py`** — marque `is_valid = 0` avec un motif pour :

| Motif | Règle |
|---|---|
| `sans_depart` | `estDepartureAirport` nul |
| `sans_arrivee` | `estArrivalAirport` nul |
| `boucle` | départ = arrivée |
| `duree_courte` | durée < 5 min |
| `duree_longue` | durée > 20 h |
| `aeroport_inconnu` | code absent du référentiel |

Calcule ensuite `distance_km` par formule de haversine entre les deux aéroports.
Le taux de rejet global et par motif est publié dans l'onglet Méthodologie.

**`traitement/agregats.py`** — remplit les cinq tables `agg_*` par requêtes SQL
d'agrégation. Idempotent : `TRUNCATE` puis `INSERT ... SELECT`.

**`traitement/h1_concentration.py`** — trie les aéroports par trafic, calcule les points
de la courbe de Lorenz, l'indice de Gini, puis régresse `log(fréquence)` sur `log(rang)`
pour obtenir la pente de Zipf et son R².

**`traitement/h2_rythme.py`** — pour chaque vol valide, calcule l'heure locale de départ à
partir de la longitude de l'aéroport d'origine, construit les deux distributions horaires,
compare leurs coefficients de variation et applique un test du χ² d'écart à l'uniforme.

**`traitement/h3_gravite.py`** — construit la matrice des paires de pays (≥ 10 vols),
joint PIB et distance entre barycentres, résout la régression log-log par moindres carrés
(`numpy.linalg.lstsq`), renvoie `a`, `b`, `c`, le R² et les résidus.

Les résultats des trois analyses sont sérialisés en JSON dans `traitement/resultats/`,
afin que les endpoints REST les servent sans recalcul.

---

## 7. Services Web REST

### Lecture

| Méthode | Endpoint | Réponse |
|---|---|---|
| GET | `/api/stats/overview` | nb de vols, aéroports actifs, pays, période couverte, taux de rejet |
| GET | `/api/stats/top-airports?limit=20` | classement des hubs |
| GET | `/api/stats/concentration` | **H1** — points de Lorenz, Gini, pente de Zipf, R² |
| GET | `/api/stats/hourly?mode=utc\|local` | **H2** — distribution horaire, CV, χ² |
| GET | `/api/stats/gravity` | **H3** — coefficients, R², nuage observé/prédit |
| GET | `/api/stats/monthly?airport=` | parts mensuelles (analyse saisonnière) |
| GET | `/api/routes?limit=200` | arcs origine→destination pour la carte |
| GET | `/api/airports?country=DZ&limit=` | référentiel filtrable |
| GET | `/api/live` | proxy temps réel vers OpenSky `/states/all` |
| GET | `/api/collect-log?limit=50` | journal de collecte |

### Écriture — CRUD sur `annotation`

| Méthode | Endpoint | Rôle |
|---|---|---|
| GET | `/api/annotations` | liste |
| POST | `/api/annotations` | création → `201` |
| PUT | `/api/annotations/<id>` | modification → `200` |
| DELETE | `/api/annotations/<id>` | suppression → `204` |

Un analyste annote un aéroport ou une période (« pic lié au Hajj », « grève ATC »).
Cette entité justifie l'exposition des quatre verbes REST — un observatoire uniquement en
lecture n'en démontrerait qu'un — tout en restant fonctionnellement sensée.

### Conventions

Réponses JSON via `make_response(jsonify(...), code)`, comme au TP8. Codes :
`200` succès, `201` création, `204` suppression, `400` paramètre invalide, `404` absent,
`500` erreur serveur. **Toutes les requêtes SQL sont paramétrées** (`%s`) — pas de
concaténation de chaînes, contrairement au TP8, afin d'écarter toute injection SQL.

---

## 8. Application monopage (SPA)

Une seule page HTML, navigation par onglets sans rechargement, données chargées en AJAX.

| Onglet | Contenu |
|---|---|
| **Vue d'ensemble** | tuiles de KPI + carte mondiale (Leaflet), aéroports dimensionnés par trafic |
| **H1 · Concentration** | courbe de Lorenz avec Gini, diagramme rang-fréquence log-log, top 20 |
| **H2 · Rythme** | histogrammes horaires UTC et heure locale superposés |
| **H3 · Gravité** | nuage observé vs prédit, droite de régression, coefficients et R² |
| **Temps réel** | carte animée des avions en vol, rafraîchie toutes les 10 s |
| **Méthodologie** | chaîne de collecte, `collect_log`, taux de rejet, biais de couverture |
| **Annotations** | formulaire CRUD complet sur `annotation` |

**Choix retenus :**

- **`fetch` plutôt que `XMLHttpRequest`.** Conceptuellement identique — de l'AJAX — mais
  nettement plus lisible. Le rapport le mentionnera comme la forme moderne d'AJAX, le TP8
  ayant couvert `XMLHttpRequest`.
- **Chart.js et Leaflet servis en local** depuis `static/vendor/` (~400 Ko), et non depuis
  un CDN : si le réseau de la salle est indisponible pendant la soutenance, un tableau de
  bord dépendant d'un CDN n'affiche plus rien.
- **Organisation du JS en modules** : `api.js` (appels REST), `charts.js` (graphiques),
  `map.js` (cartes), `dashboard.js` (navigation et orchestration). Quatre fichiers
  courts plutôt qu'un `script.js` de 800 lignes — plus simple à répartir entre quatre
  personnes et à relire.
- Le style visuel des graphiques est unifié (palette, typographie, grilles) sur l'ensemble
  des onglets, pour que le tableau de bord se lise comme un seul système.

---

## 9. Répartition et calendrier

Quatre lots aux interfaces nettes, afin de limiter les conflits Git.

| Lot | Périmètre | Dépend de |
|---|---|---|
| **A — Collecte** | `collecte/`, `schema.sql`, `db.py` | — |
| **B — Traitement** | `traitement/` (nettoyage, agrégats, H1/H2/H3) | schéma figé (A) |
| **C — API REST** | `app.py`, endpoints, CRUD annotations | schéma figé (A) |
| **D — Front SPA** | `templates/`, `static/` | contrat d'API figé (C) |

**Le schéma MySQL et le contrat d'API sont figés en premier.** Une fois ces deux
interfaces arrêtées, les quatre lots avancent en parallèle : B travaille sur des données
réelles, C sur le schéma, D sur des réponses d'exemple en attendant les vraies.

| Dates | Jalon |
|---|---|
| 17–18 déc. | Schéma créé, collecte opérationnelle, 1,6 M de vols en base |
| 19–21 déc. | Nettoyage, agrégats, les trois analyses rendent des résultats |
| 20–23 déc. | Endpoints REST complets et testés (ARC/curl) |
| 22–27 déc. | SPA, graphiques, cartes |
| 28–29 déc. | README, rapport 2–3 pages |
| 30 déc. | Vidéo de 3 minutes |
| 31 déc. | Marge de sécurité et remise |

La vidéo et le rapport sont planifiés **avant** le dernier jour : ce sont des livrables
notés au même titre que le code, et ce sont toujours eux qu'on sacrifie quand on les
repousse.

---

## 10. Risques

| Risque | Probabilité | Parade |
|---|---|---|
| Quota OpenSky épuisé en cours de collecte | **Attendue** (228 appels = 1,7 jour de quota) | Le collecteur détecte l'épuisement, journalise la dernière fenêtre et reprend le lendemain ; les données déjà collectées restent en base |
| Panne de l'API pendant la collecte | Moyenne | Reprise en trois tentatives, journalisation, relance idempotente |
| Structure Wikipedia modifiée | Faible | Scraping tolérant aux colonnes, résultat mis en cache dès la première collecte réussie |
| World Bank lente ou indisponible | Avérée en test | Cache disque dès la première réponse |
| Tableau de bord lent en démonstration | Moyenne | Tables d'agrégats pré-calculées |
| Dépôt au-delà de 20 Mo | Moyenne | `.gitignore` sur les CSV, le cache et les dumps ; aucune donnée brute commitée |
| `config.py` poussé par inadvertance | **Élevée si non traitée** | `.gitignore` dès le premier commit, `config.example.py` comme modèle |
| H3 non validée (R² faible) | Réelle | Une hypothèse réfutée reste un résultat scientifique : elle est rapportée comme telle, avec son interprétation |

---

## 11. Livrables

1. **Code source** sur le dépôt de l'équipe (cloné, **non forké**), < 20 Mo
2. **`README.md`** à la racine : cadre, module, noms des étudiants, concepts clés,
   questions d'analyse, chaîne de collecte, résultats obtenus
3. **Rapport** de 2 à 3 pages : contexte, concepts, motivation de chaque question,
   interprétation des résultats
4. **Vidéo** de 3 minutes : contexte, questions, processus de collecte, tableau de bord,
   résultats principaux

### Technologies du module couvertes

HTML · CSS · JavaScript · Python · Flask · MySQL · API REST · AJAX · Scraping —
l'intégralité du programme, du TP2 au TP8.
