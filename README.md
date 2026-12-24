# AirRoute BI

Projet Advanced Business Intelligence — Analyse du réseau aérien mondial avec MongoDB, Neo4j et Streamlit.

## 1. Jeux de données

Données historiques OpenFlights (routes de juin 2014) :

- 7 698 aéroports
- 6 161 compagnies aériennes
- 66 632 routes aériennes

Deuxième source : le jeu de données mensuel **Reporting Carrier On-Time Performance** du Bureau of Transportation Statistics (BTS), limité à juin 2014. Il décrit les vols domestiques sans escale déclarés aux États-Unis, avec notamment les aéroports origine/destination, la compagnie, les retards, les annulations et les déroutements. Il apporte des observations opérationnelles que le réseau OpenFlights ne contient pas.

## 2. Installation

Prérequis : Python, MongoDB, MongoDB Compass, MongoDB Database Tools et Neo4j Desktop.

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

## 3. Prétraitement et BTS

Le notebook `01_Preprocessing.ipynb` présente l'exploration et le nettoyage d'OpenFlights. Le script `bts/prepare_bts_performance.py` transforme l'extrait BTS téléchargé localement.

- `data/raw/` : données originales.
- `data/clean/` : données préparées pour MongoDB et Neo4j.
- Le fichier BTS brut n'est pas inclus dans le dépôt. Depuis la page officielle [BTS TranStats — On-Time Performance](https://www.transtats.bts.gov/DL_SelectFields.asp?gnoyr_VQ=FGJ&QO_fu146_anzr=b0-gvzr), sélectionner **June 2014** et les champs `FL_DATE`, `OP_UNIQUE_CARRIER`, `OP_CARRIER_AIRLINE_ID`, `ORIGIN`, `DEST`, `DEP_DELAY`, `ARR_DELAY`, `CANCELLED` et `DIVERTED`, puis enregistrer le CSV sous `data/raw/bts_on_time_2014_06.csv`. Le script accepte aussi les noms de champs équivalents `FlightDate`, `Reporting_Airline`, `DOT_ID_Reporting_Airline`, `DepDelay` et `ArrDelay`.
- Depuis la racine du projet, exécuter :

```powershell
python bts/prepare_bts_performance.py
```

- Le script exige `data/clean/airports.jsonl`, vérifie les colonnes BTS, ne rapproche que les codes IATA présents sur un seul aéroport OpenFlights et écrit `data/clean/bts_flight_performance.jsonl` et `.csv`. Il affiche les enregistrements hors période, les codes non rapprochés ou ambigus et le nombre de groupes produits. Les fichiers bruts BTS et les sorties générées ne doivent pas être ajoutés au dépôt.

Les données nettoyées sont déjà disponibles. Il n'est pas nécessaire de réexécuter le notebook.

## 4. MongoDB

1. Démarrer MongoDB.
2. Préparer d'abord les fichiers BTS comme indiqué à la section précédente, puis exécuter les commandes d'importation de `mongodb/01_import.txt` depuis PowerShell. L'import BTS utilise la collection `bts_flight_performance`.
3. Ouvrir MongoDB Compass et se connecter à `mongodb://localhost:27017`.
4. Sélectionner la base `airroute_bi`.
5. Exécuter les commandes de vérification et de création des index dans MongoDB Shell.
6. Exécuter les requêtes de `mongodb/02_queries.js` dans MongoDB Shell.

## 5. Neo4j

1. Créer et démarrer un DBMS dans Neo4j Desktop.
2. Préparer d'abord les fichiers BTS, puis copier les quatre fichiers CSV (`airports.csv`, `airlines.csv`, `routes.csv`, `bts_flight_performance.csv`) de `data/clean/` dans le dossier `import` du DBMS.
3. Ouvrir Neo4j Browser.
4. Exécuter les instructions de `neo4j/01_import.cypher`.
5. Exécuter les requêtes de `neo4j/02_queries.cypher`.

Le graphe modélise chaque route OpenFlights avec un nœud `ARRoute` lié à son aéroport de départ, à son aéroport d'arrivée et à sa compagnie ; cela permet d'interroger explicitement quel transporteur exploite quelle route. Les vols observés sont des relations `AR_BTS_PERFORMANCE` entre les nœuds aéroports, portant la date et le code transporteur BTS. Les identifiants DOT des transporteurs ne sont pas confondus avec les identifiants des compagnies OpenFlights.

## 6. Dashboard

Démarrer MongoDB et Neo4j, puis exécuter depuis la racine du projet :

```powershell
.\.venv\Scripts\Activate.ps1
$env:NEO4J_PASSWORD="votre_mot_de_passe"
streamlit run dashboard/app.py
```

Le dashboard est accessible à l'adresse http://localhost:8501.

Fonctionnalités :

- Analyse MongoDB
- Analyse Neo4j
- Visualisation du graphe aérien
- Recherche d'itinéraires
- Comparaison du réseau OpenFlights avec les volumes de vols et les indicateurs BTS de juin 2014

L'importation des données est nécessaire uniquement lors de la configuration initiale.

## 7. Correspondance avec les notions du cours

- **Chapitre 1 — NoSQL :** comparer deux modèles complémentaires et justifier leurs cas d'usage. Le projet illustre surtout la variété des données et les compromis de modélisation ; il ne prétend pas démontrer le passage à l'échelle ou la tolérance aux pannes d'un cluster distribué.
- **Chapitre 2 — Modèle documentaire :** collections MongoDB séparées pour les aéroports, compagnies, routes et performances BTS ; les équipements et la géolocalisation sont des propriétés documentaires structurées.
- **Chapitre 3 — CRUD :** imports, lectures, filtres, projections, mises à jour et suppressions de démonstration sont dans `mongodb/01_import.txt` et `mongodb/02_queries.js`.
- **Chapitre 4 — Agrégation :** les requêtes MongoDB montrent `$match`, `$group`, `$sort`, `$limit`, `$lookup`, `$unwind`, `$project` et `$geoNear`.
- **Chapitre 5 — Neo4j :** les scripts montrent des nœuds et relations typés, `MATCH`, `MERGE`, agrégations, chemins, contraintes et index. Les relations BTS portent leur date et leur code transporteur pour préserver ces dimensions.

Les index géospatiaux, le traitement de données externes et l'intégration du graphe avec les performances constituent des extensions. La sharding MongoDB, la haute disponibilité et les caractéristiques CAP/BASE sont à analyser dans le rapport comme notions, et non à présenter comme des fonctions déployées par ce projet.

## 8. Définitions et limites

- Un groupe de performance est agrégé par date, code de compagnie BTS et paire d'aéroports OpenFlights après rapprochement.
- `flight_records` compte les enregistrements BTS, annulations incluses ; `operated_flights` retire les annulations.
- Un retard est défini comme au moins 15 minutes. Le taux de retard à l'arrivée utilise les arrivées non annulées pour lesquelles `ArrDelay` est renseigné. Les moyennes sont calculées uniquement sur les retards observés.
- Le taux d'annulation est calculé sur l'ensemble des enregistrements du groupe. Le taux de retard et le taux d'annulation ont donc des dénominateurs différents.
- Les codes IATA ambigus ou absents d'OpenFlights ne sont pas fusionnés ; consultez le rapport du script avant d'interpréter les résultats.
- OpenFlights décrit un réseau historique mondial, tandis que BTS couvre les vols domestiques sans escale déclarés aux États-Unis. La comparaison porte uniquement sur les aéroports et liaisons rapprochés et ne représente ni tous les vols mondiaux ni un horaire réservable. Les routes OpenFlights ne constituent pas des comptages de vols.
- Les codes compagnies et identifiants DOT BTS restent propres à BTS ; aucune correspondance supposée vers les identifiants OpenFlights n'est appliquée.

## 9. Sources et attribution

- https://openflights.org/data
- https://github.com/jpatokal/openflights/tree/master/data
- https://www.transtats.bts.gov/TableInfo.asp?gnoyr_VQ=FGJ&QO_fu146_anzr=b0-gvzr
- https://transtats.bts.gov/DL_SelectFields.asp?gnoyr_VQ=FGJ&QO_fu146_anzr=b0-gvzr

OpenFlights indique les licences ODbL et DbCL pour ses données. Pour BTS, citer le Bureau of Transportation Statistics et vérifier les conditions affichées lors du téléchargement ; ne pas présenter la licence OpenFlights comme couvrant le fichier BTS.