# Observatoire du trafic aérien mondial

## 🌍 Présentation du projet

Dans de nombreux domaines (économie, santé, tourisme, éducation, environnement, transport, etc.), les données constituent une ressource essentielle pour comprendre des phénomènes, répondre à des questions et éclairer les prises de décision. Cependant, les données nécessaires à une analyse ne sont pas toujours disponibles sous une forme directement exploitable. Il faut parfois explorer différentes sources, trouver les moyens d'accéder aux informations, les collecter et les organiser avant de pouvoir les étudier.

Dans le cadre de ce mini-projet, chaque équipe devra choisir une problématique réelle et originale, puis concevoir un système d'information Web permettant de transformer des données issues du monde réel en informations exploitables. Le travail ne se limitera pas à la réalisation d'une interface graphique : il s'agira de mettre en œuvre une véritable chaîne de traitement de données, depuis leur acquisition jusqu'à leur exploitation, en passant par leur stockage, leur traitement et leur exposition à travers des services Web.

Le projet devra s'appuyer sur différentes sources et techniques d'acquisition, notamment le **Web scraping**, la consommation d'**API** et l'**exploitation de données ouvertes**. Les données recueillies devront être suffisamment riches et pertinentes pour permettre une véritable exploration du domaine étudié.

À partir de ces données, chaque équipe devra mener une réflexion analytique, formuler au moins trois hypothèses en rapport avec sa problématique et chercher à les vérifier à l'aide de méthodes appropriées. Les résultats devront être exploités et présentés au sein d'une application Web dynamique et interactive, développée avec les technologies étudiées durant le module : HTML, CSS, JavaScript, Python, Flask, MySQL, API REST et AJAX.

La qualité, la diversité et la pertinence des données seront aussi importantes que leur quantité. Les équipes pourront aller plus loin en développant des modèles mathématiques ou statistiques permettant d'expliquer ou de prédire certains phénomènes.

Le choix de la problématique, des sources, des méthodes de collecte, des traitements, des analyses et des solutions techniques relève de la responsabilité de chaque équipe. Ces choix devront être réfléchis, justifiés et cohérents avec les objectifs du projet.

## Cadre du projet

Mini-projet du module PRAVAN, Encadrant : Dr. BOUBENIA Mohamed.

## Module concerné

PRAVAN — HTML, CSS, JavaScript, Python, Flask, MySQL, API REST, AJAX.

## Équipe

Boukir Billal
Ammi Said Hadjer
Fethallah Manel
Bouterrouma Abdelmoumene
Ait Kaci Arab Toufiks

## Concepts clés utilisés

- Chaîne de traitement de données (collecte → nettoyage → agrégation → analyse → restitution)
- Services web REST et consommation d'API externes (OpenSky, World Bank)
- Scraping HTML (Wikipedia) avec BeautifulSoup
- Authentification OAuth2 (client credentials) côté OpenSky
- Application web monopage (SPA) et communication asynchrone (AJAX)
- Indice de Gini et courbe de Lorenz (mesure de concentration)
- Loi de Zipf (distribution rang-taille)
- Coefficient de variation et test du khi² (rythme circadien)
- Modèle gravitaire du trafic (régression log-linéaire)
- Validation croisée entre une source observée et une source déclarative

## Questions d'analyse posées

**H1 — Concentration du trafic.** Le trafic aérien mondial est-il concentré sur un
petit nombre d'aéroports (effet de hub), ou réparti de façon relativement homogène ?
Vérifiée en calculant l'indice de Gini et la courbe de Lorenz du nombre de vols par
aéroport, puis en ajustant une loi de Zipf sur le classement rang/trafic (seuil retenu :
Gini > 0,7).

**H2 — Rythme circadien.** Le trafic aérien suit-il un rythme calé sur l'heure locale
des aéroports plutôt que sur l'heure UTC globale (effet jour/nuit humain) ? Vérifiée en
comparant le coefficient de variation (CV) des effectifs horaires en UTC et en heure
locale, et en repérant le creux nocturne.

**H3 — Modèle gravitaire.** Le volume de trafic entre deux pays peut-il s'expliquer par
une loi gravitaire inspirée de la physique (flux proportionnel aux "masses" économiques
des deux pays — PIB — et inversement proportionnel à la distance) ? Vérifiée par une
régression log-linéaire log(F) = k + a·log(PIB_i) + b·log(PIB_j) − c·log(d), avec un
seuil de R² ≥ 0,5 et des coefficients a, b, c attendus positifs.

## Chaîne de collecte

Quatre sources, correspondant aux quatre canaux imposés (open data, API de données,
API de vols temps réel, scraping) :

| Source | Canal | Volume collecté |
|---|---|---|
| OurAirports | Open data | 48 063 aéroports référencés |
| World Bank | API (indicateurs) | 265 pays avec PIB et centroïdes |
| OpenSky Network | API (vols, OAuth2) | 426 062 vols bruts sur une fenêtre dense de 7 jours |
| Wikipedia | Scraping | 50 aéroports avec trafic officiel déclaré + 5 891 compagnies aériennes |

**Nettoyage.** Sur les 426 062 vols collectés, 273 020 ont été retenus comme valides
après nettoyage (rejet des vols sans aéroport identifié, des boucles, des durées
aberrantes et des aéroports hors référentiel), soit un taux de rejet de 35,92 %.

**Stratégie d'échantillonnage et limite assumée.** Le plan initial prévoyait une
collecte dense sur 7 jours *et* un échantillon saisonnier réparti sur 12 mois, afin
d'étudier aussi la variation annuelle du trafic. Le quota quotidien de l'API OpenSky
s'est épuisé sur la fenêtre dense avant que l'échantillonnage saisonnier n'ait pu être
réalisé : la table `agg_monthly` ne contient donc qu'un seul mois de données
(décembre 2026), et non les 12 mois prévus. Ce n'est pas un bug mais une limite de
calendrier/quota : relancer `python -m collecte.run_all` une journée supplémentaire
permettrait de compléter les 11 mois restants.

**Biais de couverture géographique.** OpenSky repose sur un réseau de récepteurs
ADS-B bénévoles, très majoritairement concentrés en Amérique du Nord et en Europe.
Le classement du trafic observé dans ce projet est donc dominé par des aéroports
américains (KORD Chicago, KATL Atlanta, KCLT Charlotte...), ce qui reflète la densité
du réseau de récepteurs et **non** le trafic mondial réel. Ce biais est documenté dans
l'application (onglet Méthodologie) et confronté, dans l'analyse, aux données de
trafic officiellement déclarées (scraping Wikipedia) : la corrélation de rangs entre
trafic observé (OpenSky) et trafic officiel déclaré n'est que de 0,1355, ce qui
illustre concrètement l'ampleur du biais de couverture plutôt que de le passer sous
silence.

## Résultats obtenus

**H1 — Concentration : VALIDÉE.**
Indice de Gini = 0,8592 (> seuil de 0,7). Pente de la loi de Zipf = −1,493
(R² = 0,965). Le trafic est très fortement concentré sur un petit nombre de hubs.

**H2 — Rythme circadien : VALIDÉE.**
CV en UTC = 0,3369 contre CV en heure locale = 0,6402, soit un gain de contraste de
×1,9 en heure locale. Le creux de trafic se situe à 3h heure locale, cohérent avec un
rythme humain jour/nuit plutôt qu'avec un cycle globalement synchronisé en UTC.

**H3 — Modèle gravitaire : NON VALIDÉE (au sens du seuil fixé), mais signes cohérents
avec la théorie.**
Coefficients estimés : a = 0,306, b = 0,286, c = 0,815, tous positifs et du signe
attendu (le trafic croît avec le PIB des deux pays et décroît avec la distance).
R² = 0,416, sous le seuil de validation fixé à 0,5 : le modèle gravitaire simple capture
une partie de la structure du trafic mais n'explique pas l'essentiel de sa variance.
Ce résultat n'est pas un échec de l'analyse : il montre que d'autres facteurs
(accords aériens, hubs de correspondance, biais de couverture OpenSky lui-même...)
pèsent davantage que le PIB et la distance seuls.

## Installation

```bash
pip install -r requirements.txt
cp config.example.py config.py   # puis renseigner les identifiants OpenSky
mysql -u root -ppass_root < schema.sql
```

Testé avec le Python système (/usr/bin/python3, version 3.9+) ; numpy est épinglé à
2.0.2 pour compatibilité, à ajuster si vous utilisez Python 3.10+.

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
python app.py       # puis ouvrir http://127.0.0.1:5050/
```

## Tests
Le projet compte 105+ tests automatisés (logique de traitement, endpoints REST,
régressions mathématiques des trois hypothèses) :
```bash
.venv/bin/python3 -m pytest tests/ -v
```
