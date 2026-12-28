# AirRoute BI

Projet Advanced Business Intelligence (3 IA, ENSI) : analyse du réseau aérien mondial et de la ponctualité des vols avec **MongoDB** et **Neo4j**.

Équipe : Assil, Mourad, Mouhaned.

## 1. Questions posées

| Question | Base utilisée |
|---|---|
| Quels pays, compagnies et avions dominent le réseau ? | MongoDB |
| Quelles compagnies et quels aéroports sont le plus en retard ? | MongoDB |
| Comment aller de Tunis au Cap, en moins de vols ou en moins de kilomètres ? | Neo4j |
| Quels aéroports sont indispensables au réseau ? Que se passe-t-il s'ils ferment ? | Neo4j (GDS) |
| Les aéroports centraux sont-ils plus souvent en retard ? | Les deux |

## 2. Jeux de données

| Source | Contenu | Volume | Période |
|---|---|---|---|
| [OpenFlights](https://openflights.org/data) | aéroports, compagnies, routes du monde entier | 7 698 / 6 161 / 66 632 après nettoyage | routes de juin 2014 |
| [BTS On-Time Performance](https://www.transtats.bts.gov/TableInfo.asp?gnoyr_VQ=FGJ&QO_fu146_anzr=b0-gvzr) | vols intérieurs américains : retards, annulations, déroutements | 502 617 vols | juin 2014 |

Les deux sources sont prises **au même mois** et reliées par le code IATA des aéroports.

## 3. Installation rapide (Docker)

Prérequis : Python 3.11 ou plus, Docker Desktop.

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
python load_all.py
streamlit run dashboard/app.py
```

`load_all.py` télécharge une seule fois le fichier BTS (25 Mo) et le plugin Neo4j GDS (65 Mo), démarre MongoDB et Neo4j, charge les données et lance toutes les analyses. Avec les images Docker, le premier lancement peut être long : **le faire avant le jour de la validation**. Ensuite, tout fonctionne sans réseau. Le script peut être relancé sans créer de doublons.

- Dashboard : http://localhost:8501
- Neo4j Browser : http://localhost:7474 (utilisateur `neo4j`, mot de passe dans `.env`)
- MongoDB Compass : `mongodb://localhost:27017`

Si un port est déjà pris, le changer dans `.env` (port **et** URI).

<details>
<summary>Installation sans Docker (MongoDB local et Neo4j Desktop)</summary>

1. Télécharger le mois de **juin 2014** depuis [BTS TranStats](https://www.transtats.bts.gov/DL_SelectFields.asp?gnoyr_VQ=FGJ&QO_fu146_anzr=b0-gvzr) avec les champs `FL_DATE`, `OP_UNIQUE_CARRIER`, `OP_CARRIER_AIRLINE_ID`, `ORIGIN`, `DEST`, `DEP_DELAY`, `ARR_DELAY`, `CANCELLED`, `DIVERTED`, et l'enregistrer sous `data/raw/bts_on_time_2014_06.csv`.
2. `python analysis/prepare_bts_performance.py`
3. MongoDB : suivre [mongodb/01_import.md](mongodb/01_import.md).
4. Neo4j Desktop : installer le plugin *Graph Data Science*, copier les quatre CSV de `data/clean/` dans le dossier `import`, puis exécuter `neo4j/01_import.cypher` et `neo4j/03_advanced.cypher`.
5. Renseigner `.env`, puis `python analysis/cross_analysis.py`.

</details>

## 4. Contenu du dépôt

| Chemin | Rôle |
|---|---|
| `01_Preprocessing.ipynb` | exploration et nettoyage d'OpenFlights |
| `analysis/prepare_bts_performance.py` | agrégation BTS par jour, compagnie et liaison |
| `mongodb/01_import.md`, `01_indexes.js` | import, export, index |
| `mongodb/02_queries.js` | 25 requêtes sur les notions du cours |
| `mongodb/03_advanced.js` | notions MongoDB hors cours |
| `neo4j/01_import.cypher` | contraintes, index, import du graphe |
| `neo4j/02_queries.cypher` | 18 requêtes sur les notions du cours |
| `neo4j/03_advanced.cypher` | algorithmes de graphe (GDS) |
| `analysis/cross_analysis.py` | analyse croisée et robustesse du réseau |
| `analysis/benchmark.py` | même question posée aux deux bases |
| `sharding/` | cluster partitionné : 2 shards, 1 serveur de configuration, 1 routeur |
| `dashboard/` | dashboard Streamlit, 7 vues |
| `presentation/` | diapositives, texte de chacun, questions possibles |
| `tests/` | tests unitaires, cohérence entre les bases, dashboard |

## 5. Correspondance avec le cours

| Cours | Où dans le projet |
|---|---|
| Chapitre 1, NoSQL | choix de deux modèles complémentaires, benchmark |
| Chapitre 2, modélisation et sharding | références entre collections, tableaux et GeoJSON imbriqués, `sharding/` |
| Chapitre 3, CRUD | `02_queries.js` Q1 à Q13, import et export |
| Chapitre 4, agrégation | `02_queries.js` Q14 à Q23 |
| Indexation (`explain`) | `02_queries.js` Q24 et Q25 |
| Neo4j, Cypher, modélisation | `01_import.cypher`, `02_queries.cypher` |

**Au-delà du cours :** validation `$jsonSchema`, `$facet`, `$setWindowFields`, `$bucket`, `$geoNear`, `$graphLookup`, vue matérialisée `$merge` ; PageRank, intermédiarité, Louvain, Dijkstra et composantes connexes avec Neo4j GDS ; échange de résultats entre les deux bases ; dashboard ; tests automatiques.

## 6. Modèle Neo4j

```text
(:ARAirline)-[:AR_OPERATES_ROUTE]->(:ARRoute)-[:AR_ROUTE_FROM|AR_ROUTE_TO]->(:ARAirport)
(:ARAirport)-[:AR_DIRECT {distance_km, route_count, carriers}]->(:ARAirport)
(:ARAirport)-[:AR_BTS_PERFORMANCE {flight_date, carrier_code, flight_records, ...}]->(:ARAirport)
(:ARAirport)-[:AR_IN_COUNTRY]->(:ARCountry)<-[:AR_BASED_IN]-(:ARAirline)
```

`AR_DIRECT` résume toutes les routes sans escale entre deux aéroports : c'est la relation utilisée pour les chemins et les algorithmes.

## 7. Résultats

- **Ponctualité** : 26,4 % des vols américains de juin 2014 arrivent avec au moins 15 minutes de retard, de 4,5 % (Hawaiian) à 33,2 % (American Eagle).
- **Indexation** : la recherche des 84 routes au départ de Tunis lit 66 632 documents sans index, 84 avec index, 0 avec une requête couverte.
- **Itinéraire Tunis - Le Cap** : 2 vols par Amsterdam (11 471 km) ou 4 vols par Ouagadougou, Accra et Windhoek (8 687 km).
- **Points de passage** : Anchorage est 4e mondial en intermédiarité avec seulement 34 destinations, car il relie l'Alaska au reste du réseau.
- **Robustesse** : fermer les 100 aéroports les plus centraux (3 % du réseau) laisse 71 % des aéroports reliés ; 100 fermetures au hasard en laissent 95 %.
- **Analyse croisée** (149 aéroports américains) : les aéroports centraux sont un peu plus souvent en retard (Spearman 0,21) mais annulent nettement moins (-0,50).
- **Parcours jusqu'à 3 vols depuis Tunis** : même résultat dans les deux bases (2 448 aéroports), en 9 ms avec Neo4j, 90 ms avec MongoDB niveau par niveau et 863 ms avec `$graphLookup`. À un seul vol, les temps sont équivalents. Mesure sur un seul poste, à refaire avec `python analysis/benchmark.py`.

## 8. Tests

```powershell
python -m pytest tests
```

Les tests d'intégration vérifient que MongoDB et Neo4j contiennent les mêmes volumes et les mêmes totaux. Ils sont ignorés si les bases ne sont pas démarrées.

## 9. Définitions et limites

- **Retard** : au moins 15 minutes. Les taux sont recalculés à partir des effectifs, jamais par moyenne de moyennes.
- **Taux d'annulation** : rapporté à tous les vols programmés. Le taux de retard ne porte que sur les vols dont le retard est connu.
- OpenFlights décrit un réseau mondial historique ; BTS ne couvre que les vols **intérieurs américains** déclarés. L'analyse croisée ne concerne donc que les aéroports américains.
- Une route OpenFlights n'est pas un nombre de vols, et les itinéraires affichés ne sont pas réservables.
- Un seul mois est étudié : les résultats ne décrivent pas les autres saisons, et une corrélation ne prouve pas une cause.
- Les codes compagnies BTS ne sont pas rapprochés des identifiants OpenFlights, faute de correspondance fiable.
- La démonstration de sharding tourne sur une seule machine : elle montre la répartition et le routage, pas la haute disponibilité.

## 10. Sources et licences

- OpenFlights : https://openflights.org/data et https://github.com/jpatokal/openflights (ODbL et DbCL).
- Bureau of Transportation Statistics, Reporting Carrier On-Time Performance : https://www.transtats.bts.gov
