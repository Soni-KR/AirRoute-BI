# AirRoute BI

Projet Advanced Business Intelligence — Analyse du réseau aérien mondial avec MongoDB, Neo4j et Streamlit.

## 1. Jeux de données

Données historiques OpenFlights (routes de juin 2014) :

- 7 698 aéroports
- 6 161 compagnies aériennes
- 66 632 routes aériennes

## 2. Installation

Prérequis : Python, MongoDB, MongoDB Compass, MongoDB Database Tools et Neo4j Desktop.

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

## 3. Prétraitement

Le notebook `01_Preprocessing.ipynb` présente l'exploration, le nettoyage et la transformation des données.

- `data/raw/` : données originales.
- `data/clean/` : données préparées pour MongoDB et Neo4j.

Les données nettoyées sont déjà disponibles. Il n'est pas nécessaire de réexécuter le notebook.

## 4. MongoDB

1. Démarrer MongoDB.
2. Exécuter les commandes d'importation de `mongodb/01_import.txt` depuis PowerShell.
3. Ouvrir MongoDB Compass et se connecter à `mongodb://localhost:27017`.
4. Sélectionner la base `airroute_bi`.
5. Exécuter les commandes de vérification et de création des index dans MongoDB Shell.
6. Exécuter les requêtes de `mongodb/02_queries.js` dans MongoDB Shell.

## 5. Neo4j

1. Créer et démarrer un DBMS dans Neo4j Desktop.
2. Copier les trois fichiers CSV de `data/clean/` dans le dossier `import` du DBMS.
3. Ouvrir Neo4j Browser.
4. Exécuter les instructions de `neo4j/01_import.cypher`.
5. Exécuter les requêtes de `neo4j/02_queries.cypher`.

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

L'importation des données est nécessaire uniquement lors de la configuration initiale.

## 7. Sources

- https://openflights.org/data
- https://github.com/jpatokal/openflights/tree/master/data

Licences : ODbL et DbCL.