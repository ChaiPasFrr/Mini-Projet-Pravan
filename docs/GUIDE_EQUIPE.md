# Guide de l'équipe — Observatoire du trafic aérien mondial

Ce document répartit le projet en **5 parties**, une par personne. Chacun doit être
capable d'expliquer sa partie **sans dépendre des autres** le jour de la soutenance —
quelqu'un qui pose une question sur ta partie doit pouvoir obtenir une réponse précise,
pas "c'est un autre qui a fait ça".

## Vue d'ensemble — ce que fait le projet, en une minute

On étudie la structure du trafic aérien mondial à partir de **vols réels** (426 062
vols collectés via l'API OpenSky, 273 020 valides après nettoyage). On teste trois
hypothèses : le trafic est-il concentré sur quelques hubs (H1) ? Le rythme des départs
suit-il l'heure locale plutôt que l'heure universelle (H2) ? Les flux entre pays
suivent-ils un modèle gravitaire où le PIB attire et la distance freine (H3) ? Le tout
est restitué dans un tableau de bord web (Flask + MySQL + REST + AJAX).

La chaîne complète : **Collecte → Nettoyage/Agrégats → Analyses statistiques → API →
Interface**. Chaque partie ci-dessous correspond à un maillon.

## Structure du dépôt

```
MiniProjet/
  app.py                   Point d'entree Flask (lance l'appli : python app.py)
  config.py                 Identifiants (jamais commite - voir config.example.py)
  schema.sql                 Schema complet de la base MySQL
  requirements.txt

  noyau/                    Infrastructure partagee par tout le reste
    db.py                      Connexion MySQL (utilise par collecte/, traitement/, app.py)
    utils_geo.py                Distance entre coordonnees, heure locale

  collecte/                  PARTIE 1 - acquisition des donnees
  traitement/                 PARTIE 2 (nettoyage/agregats) + PARTIE 3 (3 hypotheses)
  app.py                      PARTIE 4 - API REST (seul fichier, a la racine)
  templates/ + static/         PARTIE 5 - interface web

  tests/                     107+ tests automatises (pytest tests/ -v)
  docs/                      Livrables notes : rapport.md, GUIDE_EQUIPE.md
  conception/                 Historique de conception (spec + plan detaille du
                               developpement) - pas un livrable note, utile si
                               quelqu'un veut comprendre une decision en detail
```

---

## Partie 1 — Collecte des données (3 canaux)

**Dossier : `collecte/`** (612 lignes au total)

C'est le point de départ obligatoire de tout le projet : sans cette partie, aucune des
quatre autres n'a de données à traiter. L'énoncé du mini-projet impose explicitement
trois canaux d'acquisition différents, et c'est cette partie qui les couvre tous.

| Fichier | Canal | Rôle |
|---|---|---|
| `opensky.py` (194 lignes) | **API** | Récupère les vols réels. OAuth2, découpage en fenêtres de 2h (limite de l'API), suivi de quota (4000 crédits/jour, 30 crédits/appel), reprise automatique si ça plante en cours de route. |
| `ourairports.py` (77 lignes) | **Open data** | Télécharge le référentiel mondial des aéroports (CSV, 48 063 aéroports retenus) : coordonnées, pays, type. |
| `worldbank.py` (119 lignes) | **API** | PIB, population et centroïde géographique de 265 pays — sert de base à H3. |
| `wikipedia_scraper.py` (159 lignes) | **Scraping** | Classement officiel du trafic passagers + liste des compagnies aériennes, extraits de pages Wikipedia avec BeautifulSoup. |
| `run_all.py` (63 lignes) | Orchestrateur | Enchaîne les quatre collectes dans le bon ordre (référentiels d'abord, vols ensuite). |

**Ce qu'il faut savoir expliquer :**
- **Pourquoi OAuth2 et des fenêtres de 2h ?** L'API OpenSky limite chaque requête à 2h
  de données et facture par appel (pas par volume). Le module découpe la période
  demandée en tranches de 2h et les enchaîne.
- **Pourquoi le scraping est "tolérant" ?** Wikipedia change ses tableaux sans
  prévenir. Le code cherche les colonnes par mot-clé (`"iata"`, `"airline"`...) plutôt
  que par position fixe, pour ne pas casser au moindre changement de mise en page.
- **Un bug réel trouvé en cours de projet** : la détection "cette fenêtre a-t-elle déjà
  été collectée" utilisait une fonction MySQL (`UNIX_TIMESTAMP`) sensible au fuseau
  horaire du serveur — ça aurait pu faire regaspiller du quota. Corrigé en calculant
  l'heure côté Python (`calendar.timegm`), insensible à tout fuseau horaire.
- **Limite assumée à savoir citer** : la collecte saisonnière (12 mois) n'a pu se faire
  que sur 1 mois, le quota API s'étant épuisé avant la fin — documenté honnêtement,
  pas caché.

---

## Partie 2 — Nettoyage et agrégats (qualité des données)

**Dossier : `traitement/` — fichiers `nettoyage.py` (95 lignes) et `agregats.py` (139 lignes)**

Cette partie transforme les vols bruts, imparfaits, en données exploitables par les
analyses. C'est le maillon "qualité" — la partie à défendre si quelqu'un demande
« comment savez-vous que vos chiffres sont fiables ? ».

**`nettoyage.py`** — marque chaque vol comme valide ou invalide, **sans jamais le
supprimer** (il garde `is_valid=0` + un motif `reject_reason`). Sur 426 062 vols,
273 020 sont valides (taux de rejet 35,92 %). Les motifs : vol sans aéroport de départ
ou d'arrivée connu, boucle (même aéroport aux deux bouts — souvent un vol
d'entraînement), durée aberrante (moins de 5 min ou plus de 20h).

**Ce qu'il faut savoir expliquer :**
- **Pourquoi garder les vols rejetés au lieu de les supprimer ?** Pour pouvoir calculer
  et montrer le taux de rejet par motif — une vraie démarche de qualité de données,
  pas un filtrage silencieux.
- **Un vrai problème trouvé et corrigé** : au début, le référentiel d'aéroports ne
  gardait que ceux à "service commercial régulier", ce qui faisait grimper le taux de
  rejet à 65 % — beaucoup de vols réels touchent des petits aéroports/aviation
  générale. Élargir le filtre l'a ramené à 35,92 %, dans la fourchette attendue.

**`agregats.py`** — précalcule 5 tables de résultats (classement des aéroports,
distribution horaire, flux entre pays, liaisons, parts mensuelles) pour que le tableau
de bord n'ait jamais à recalculer un `GROUP BY` sur 426 000 lignes à chaque clic.

**Ce qu'il faut savoir expliquer :**
- **Pourquoi précalculer plutôt que calculer à la demande ?** Un `GROUP BY` sur 426 000
  lignes à chaque clic ferait ramer le tableau de bord. Les agrégats se recalculent une
  fois (`python -m traitement.agregats`) après chaque collecte.
- **Un bug Critical trouvé et corrigé** : le classement des aéroports utilisait une
  "variable de session" MySQL (`@r`) répartie sur deux requêtes séparées — or chaque
  requête ouvre sa propre connexion, donc la variable ne survivait pas d'une requête à
  l'autre. Résultat : tous les rangs étaient à `NULL`. Corrigé avec `ROW_NUMBER()`, une
  fonction qui fait tout en une seule requête.

---

## Partie 3 — Les trois hypothèses (analyse statistique)

**Dossier : `traitement/` — fichiers `h1_concentration.py`, `h2_rythme.py`,
`h3_gravite.py` (126 + 84 + 102 = 312 lignes)**

C'est le cœur scientifique du projet — probablement la partie la plus posée en
question pendant la soutenance. Chaque fichier répond à une hypothèse, calcule un
résultat chiffré, et le sauvegarde dans `traitement/resultats/h{1,2,3}.json`.

### H1 — Le trafic est très inégalement réparti (`h1_concentration.py`)

Mesure si une minorité d'aéroports concentre l'essentiel du trafic.
- **Indice de Gini** (0 = parfaite égalité, 1 = concentration totale) : **0,8592**
- **Loi de Zipf** (si le 2ème aéroport fait la moitié du trafic du 1er, le 3ème le
  tiers, etc., la pente vaut -1) : pente mesurée = **-1,49**
- **Résultat : hypothèse VALIDÉE**

**À savoir expliquer :** la courbe de Lorenz et l'indice de Gini viennent de
l'économie (mesure des inégalités de revenus) ; on les détourne ici pour mesurer
l'inégalité du trafic entre aéroports. La loi de Zipf vient de la linguistique
(fréquence des mots) — son apparition ici est un indice que la concentration suit une
vraie loi mathématique, pas juste "quelques gros aéroports par hasard".

### H2 — Le rythme suit l'heure locale, pas l'heure universelle (`h2_rythme.py`)

Idée : vu du monde entier, le trafic agrégé en heure UTC (temps universel) devrait
sembler plat (le pic du matin tokyoïte tombe en pleine nuit UTC, celui de New York tombe
l'après-midi — ça se compense). Réaligné sur l'heure **locale** de chaque aéroport de
départ, un vrai rythme journalier devrait apparaître.
- Coefficient de variation (mesure du contraste d'une courbe) en UTC : **0,34**
- Coefficient de variation en heure locale : **0,64** (quasi doublé)
- Creux de trafic observé à **3h du matin** en heure locale — cohérent avec l'intuition
- **Résultat : hypothèse VALIDÉE**

**À savoir expliquer :** l'heure locale est reconstruite par le calcul
`heure_UTC + longitude/15` (la Terre tourne de 15° par heure) — pas de base de données
de fuseaux horaires, juste de la géométrie.

### H3 — Modèle gravitaire du trafic entre pays (`h3_gravite.py`)

Par analogie avec la gravitation physique : le flux entre deux pays devrait croître
avec leur poids économique et décroître avec la distance.
```
log(vols) = k + a * log(PIB_pays_1) + b * log(PIB_pays_2) - c * log(distance)
```
Résolu par régression (moindres carrés, `numpy.linalg.lstsq`) sur 555 paires de pays.
- a = 0,306, b = 0,286, c = 0,815 — **tous positifs, signes économiquement cohérents**
  (le PIB attire, la distance freine)
- R² = 0,416 (le modèle explique 41,6 % de la variance observée)
- **Résultat : hypothèse NON VALIDÉE** (seuil de validation fixé à R² > 0,5)

**À savoir expliquer — c'est le point le plus important de cette partie :** H3 n'est
**pas un échec**. Les coefficients ont le bon signe, ce qui confirme que le modèle
gravitaire est pertinent en théorie ; le R² insuffisant s'explique par le faible volume
de données (une seule semaine de collecte dense, pas les 12 mois prévus) et par le
biais de couverture d'OpenSky (concentré sur les USA/Europe, donc les paires de pays
hors de ces zones sont sous-représentées). Un résultat négatif honnêtement rapporté est
plus solide scientifiquement qu'un résultat maquillé.

---

## Partie 4 — API REST (backend Flask)

**Fichier : `app.py`** (355 lignes) — point d'entrée unique de l'application

Cette partie expose toutes les données des parties 1-3 au monde extérieur (navigateur)
via des routes HTTP, et gère le seul endroit où l'utilisateur peut **écrire** des
données (les annotations).

**13 routes de lecture** (`GET`) : statistiques globales, classement d'aéroports,
résultats des 3 hypothèses, liaisons pour la carte, position des avions en temps réel,
journal de collecte, validation croisée scraping/réel.

**4 routes d'écriture (CRUD complet sur les annotations)** :
`GET/POST /api/annotations`, `PUT/DELETE /api/annotations/<id>` — un analyste peut
annoter un aéroport ou une période ("pic lié au Hajj", "grève ATC"). C'est la partie du
projet qui démontre la maîtrise des 4 verbes HTTP (GET/POST/PUT/DELETE), explicitement
visée par le module.

**À savoir expliquer :**
- **Pourquoi H1/H2/H3 ne sont jamais recalculées par l'API ?** Elles sont lues depuis
  les fichiers JSON déjà produits par la Partie 3 (`traitement/resultats/*.json`) —
  recalculer une régression à chaque clic serait inutilement lent.
- **Sécurité** : toutes les requêtes SQL sont **paramétrées** (`%s`), jamais de
  concaténation de texte — ça élimine le risque d'injection SQL. Vérifié
  systématiquement sur tout le fichier lors d'une revue de sécurité finale.
- **Un vrai bug de sécurité trouvé et corrigé** : le contenu des annotations (et des
  données scrapées) était affiché côté interface sans échappement HTML — une faille
  XSS (un texte malveillant du type `<script>...</script>` aurait pu s'exécuter).
  Corrigé en échappant systématiquement tout contenu affiché.
- **Codes HTTP utilisés et pourquoi** : 200 (succès), 201 (création), 204 (suppression,
  sans contenu à renvoyer), 400 (paramètre invalide), 404 (ressource introuvable), 503
  (OpenSky indisponible, le serveur ne plante pas pour autant).

---

## Partie 5 — Interface (SPA : HTML, CSS, JavaScript)

**Dossiers `templates/` et `static/`** (164 + 1289 = 1453 lignes)

C'est la partie visible, celle que verra le jury en premier. Une **unique page HTML**
(`templates/index.html`) avec 7 onglets, sans aucun rechargement de page — tout se fait
en AJAX (`fetch`) vers les routes de la Partie 4.

| Fichier | Rôle |
|---|---|
| `static/js/api.js` (82 lignes) | Fonctions `API.get/post/put/delete` (via `fetch`), utilitaires de formatage |
| `static/js/charts.js` (269 lignes) | Les graphiques Chart.js des 3 hypothèses (Lorenz, Zipf, rythme horaire, gravité) |
| `static/js/map.js` (126 lignes) | Cartes Leaflet (aéroports, routes, avions en temps réel) |
| `static/js/dashboard.js` (408 lignes) | Navigation entre onglets, chargement des données, formulaire CRUD annotations |
| `static/css/style.css` (240 lignes) | Palette de couleurs **validée contre le daltonisme** (outil de vérification automatique), light/dark mode |

**Les 7 onglets :** Vue d'ensemble (carte + classement) · H1 · H2 · H3 · Temps réel ·
Méthodologie (qualité des données, biais assumés) · Annotations (CRUD).

**À savoir expliquer :**
- **`fetch` plutôt que `XMLHttpRequest`** : techniquement la même chose (AJAX), mais
  `fetch` est la forme moderne, plus lisible.
- **Pourquoi Chart.js et Leaflet sont téléchargés en local (`static/vendor/`) et pas
  via un CDN ?** Si le réseau de la salle de soutenance tombe, un CDN externe ne
  répondrait plus et le tableau de bord afficherait une page cassée.
- **Règle de couleur stricte** : les couleurs des graphiques (bleu/orange) sont
  validées par un script qui vérifie qu'elles restent distinguables pour les
  daltoniens — ce n'est pas un choix esthétique au hasard.
- **Un bug visuel réel rencontré et corrigé** : les graphiques Chart.js s'étiraient
  indéfiniment vers le bas à chaque rafraîchissement. Cause : un graphique configuré en
  mode "non carré" doit avoir un conteneur parent de hauteur fixe en CSS, sinon
  conteneur et graphique se font grandir mutuellement en boucle.

---

## Comment ça s'articule — pour comprendre les 4 autres parties en 2 minutes

```
Partie 1 (Collecte)
      remplit les tables MySQL (vols, aeroports, pays, compagnies)
      |
      v
Partie 2 (Nettoyage/Agregats)
      marque les vols valides, precalcule les classements/statistiques
      |
      v
Partie 3 (3 hypotheses)
      produit 3 fichiers JSON de resultats (Gini, rythme, gravite)
      |
      v
Partie 4 (API REST)
      expose tout ca en HTTP (+ CRUD annotations, ecriture seulement ici)
      |
      v
Partie 5 (Interface)
      affiche tout dans un tableau de bord navigable
```

Si quelqu'un pose une question qui déborde de ta partie, situe-la dans ce schéma avant
de répondre — ça montre que tu maîtrises l'ensemble, pas juste ton bout.

## Chiffres à connaître par cœur (toute l'équipe)

- **426 062** vols collectés, **273 020** valides (taux de rejet **35,92 %**)
- **48 063** aéroports, **265** pays, **50** aéroports + **5 891** compagnies scrapés
- H1 : Gini = **0,8592**, pente de Zipf = **-1,49** → **validée**
- H2 : gain de contraste UTC→local = **×1,9**, creux à **3h du matin** → **validée**
- H3 : R² = **0,416** (seuil 0,5), coefficients signés correctement → **non validée**,
  limite expliquée (volume de données, biais géographique OpenSky)
- **3** canaux d'acquisition (API, open data, scraping) — imposé par l'énoncé
- **107+** tests automatisés, dépôt < 1 Mo (bien sous la limite de 20 Mo)
