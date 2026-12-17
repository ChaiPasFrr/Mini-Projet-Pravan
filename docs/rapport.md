# Rapport — Observatoire du trafic aérien mondial

Mini-projet final, module PRAVAN, Master 1 Informatique BIG-DATA, USTHB.

## 1. Contexte

Le trafic aérien mondial est l'un des réseaux de transport les plus documentés et les
plus ouverts aux données publiques : positions ADS-B en temps réel (OpenSky), statistiques
économiques par pays (World Bank), référentiels d'infrastructure (OurAirports) et
palmarès de trafic déclarés par les aéroports et compagnies eux-mêmes (pages Wikipedia).
Cette abondance de sources hétérogènes en fait un terrain d'étude naturel pour un
projet qui doit justement démontrer une maîtrise de la collecte multi-canal (open data,
API classique, API avec authentification, scraping) et du traitement qui s'ensuit.

Au-delà de l'exercice technique, la structure du trafic aérien pose des questions
concrètes et non triviales : le réseau est-il organisé en quelques points de passage
dominants ou de façon diffuse ? Le rythme des départs suit-il la vie humaine locale ou
une horloge globale ? Le volume d'échanges entre deux pays peut-il s'expliquer par des
grandeurs macro-économiques simples, comme on le ferait pour un flux commercial ? Ce
sont ces trois questions qui structurent l'ensemble du projet.

## 2. Concepts clés

**Concentration.** Un réseau de transport peut être égalitaire (tous les nœuds reçoivent
un trafic comparable) ou très inégalitaire (quelques hubs concentrent l'essentiel des
flux, le reste des nœuds n'en recevant qu'une fraction marginale). L'indice de Gini et
la courbe de Lorenz quantifient cette inégalité de répartition ; la loi de Zipf, elle,
teste si le classement rang/trafic suit une loi de puissance, signature typique des
réseaux à effet de hub (aéroports, villes, mots d'une langue...).

**Rythme circadien.** Le trafic aérien mondial agrégé en heure UTC mélange des fuseaux
horaires différents : un pic local à un endroit du globe peut coïncider avec un creux
ailleurs, ce qui aplatit artificiellement la courbe globale. En reconvertissant chaque
vol dans l'heure locale de son aéroport de départ, on fait apparaître (ou non) un rythme
jour/nuit commun à l'espèce humaine. Le coefficient de variation (CV) mesure le
contraste de cette courbe horaire, et un test du khi² vérifie que l'écart à
l'uniformité n'est pas dû au hasard.

**Modèle gravitaire.** Par analogie avec la loi de gravitation universelle, le modèle
gravitaire du commerce et des transports postule qu'un flux entre deux points croît
avec la « masse » (ici économique, le PIB) de chacun et décroît avec la distance qui
les sépare. Sous forme logarithmique, cette relation devient linéaire et peut être
estimée par régression : log(F) = k + a·log(PIB_i) + b·log(PIB_j) − c·log(d).

## 3. Motivation de chaque question

**H1 (concentration).** Si le trafic aérien était réparti uniformément, l'ouverture
d'une route ou la fermeture d'un aéroport secondaire aurait un effet marginal sur le
réseau global. Mesurer la concentration permet d'évaluer la fragilité systémique du
réseau face à la perte d'un hub majeur, et de vérifier si le trafic aérien obéit aux
mêmes lois d'échelle que d'autres réseaux complexes (villes, citations scientifiques,
etc.).

**H2 (rythme circadien).** Comprendre si le trafic suit une horloge globale (UTC, par
exemple pilotée par les correspondances long-courrier) ou une horloge locale (vie
humaine, créneaux d'aéroport, bruit nocturne) a une portée opérationnelle directe : cela
conditionne les pics de charge des contrôleurs aériens et des aéroports selon l'heure
locale plutôt que selon une heure universelle.

**H3 (modèle gravitaire).** Tester un modèle économique simple sur des données réelles
permet de juger si le volume du trafic international s'explique principalement par des
fondamentaux économiques (richesse des pays, proximité géographique) ou si d'autres
facteurs (accords bilatéraux, stratégies de hub des compagnies, biais de couverture des
données elles-mêmes) dominent. Un modèle qui échoue partiellement est déjà informatif :
il borne ce que l'économie géographique explique à elle seule.

## 4. Interprétation des résultats

**H1 — VALIDÉE.** L'indice de Gini mesuré sur les 273 020 vols valides est de 0,8592,
largement au-dessus du seuil de validation (0,7), et la régression de Zipf sur le
classement rang/trafic donne une pente de −1,493 avec un R² de 0,965 : l'ajustement est
excellent. Le trafic aérien observé est donc très fortement concentré sur un petit
nombre d'aéroports, conforme à l'intuition d'un réseau organisé en hubs.

**H2 — VALIDÉE.** Le coefficient de variation des effectifs horaires passe de 0,3369 en
heure UTC à 0,6402 en heure locale (gain de contraste ×1,9), et le test du khi² confirme
que l'écart à l'uniformité est significatif dans les deux cas, mais bien plus marqué en
heure locale. Le creux de trafic se situe à 3h heure locale — l'heure la plus
improbable pour un décollage — ce qui confirme que le rythme du trafic aérien suit avant
tout la vie humaine locale, et que l'agrégation en UTC masquait une partie de ce signal.

**H3 — NON VALIDÉE, mais pas un échec.** Les trois coefficients estimés (a = 0,306,
b = 0,286, c = 0,815) sont tous positifs et du signe attendu par la théorie : le trafic
croît bien avec le PIB des deux pays et décroît avec la distance. Mais le R² de 0,416
reste sous le seuil de validation fixé à 0,5. Il faut l'interpréter honnêtement plutôt
que de maquiller le seuil : le modèle gravitaire simple capture une tendance réelle mais
n'explique pas l'essentiel de la variance du trafic international. Plusieurs facteurs
non modélisés peuvent l'expliquer — stratégies de hub des compagnies, accords aériens
bilatéraux, et surtout le biais de couverture d'OpenSky lui-même, qui ne reflète que les
routes passant à portée d'un récepteur ADS-B bénévole.

**Biais de couverture d'OpenSky.** C'est la limite la plus structurante du projet. Le
réseau de récepteurs ADS-B bénévoles qui alimente OpenSky est très majoritairement
concentré en Amérique du Nord et en Europe. Le classement de trafic observé dans ce
projet est en conséquence dominé par des aéroports américains (KORD Chicago, KATL
Atlanta, KCLT Charlotte...), ce qui ne reflète pas le trafic mondial réel mais la
densité du réseau de récepteurs. Pour objectiver ce biais plutôt que de le laisser
implicite, le trafic observé a été comparé, par corrélation de rangs, au trafic
officiellement déclaré par les 50 principaux aéroports (collecté par scraping
Wikipedia) : la corrélation obtenue n'est que de 0,1355, ce qui signale une
concordance faible entre ce que le réseau de récepteurs voit et ce que le trafic réel
mondial est. Cette confrontation entre deux sources indépendantes est la principale
garantie de rigueur de l'analyse face à ce biais.

**Limite de calendrier sur l'échantillon saisonnier.** Le plan de collecte prévoyait,
en plus de la fenêtre dense de 7 jours utilisée pour les analyses H1/H2/H3, un
échantillon réparti sur 12 mois pour étudier la variation annuelle du trafic. Le quota
quotidien de l'API OpenSky s'est épuisé sur la fenêtre dense avant que cet
échantillonnage saisonnier n'ait pu être réalisé : la table `agg_monthly` ne contient
donc qu'un seul mois de données (décembre 2026) au lieu des 12 prévus. Il s'agit d'une
limite de calendrier et de quota, documentée ici plutôt que dissimulée ; relancer la
collecte (`python -m collecte.run_all`) sur une journée supplémentaire suffirait à
compléter les 11 mois manquants.
