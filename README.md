# AirRoute BI
OpenFlights • réseau historique. Les routes remontent à juin 2014.

1. Ouvrir 01_Preprocessing.ipynb à la racine pour comprendre le nettoyage. Les exports sont déjà dans data/clean. Pour réexécuter le notebook, utiliser un noyau Jupyter avec pandas.
2. Démarrer MongoDB et Neo4j Desktop. Suivre mongodb/01_import.txt puis neo4j/01_import.cypher. Les CSV à copier dans le dossier import de Neo4j se trouvent dans data/clean. Les bases utilisées sont airroute_bi et neo4j (préfixe AR).
3. Exécuter chaque question de 02_queries dans le client correspondant. Dans mongosh, créer aussi les index du bonus pour la recherche géographique.
4. Double-cliquer sur START.bat pour ouvrir le dashboard. Il réutilise .venv et demande le mot de passe Neo4j. Le premier lancement requiert Python et Internet.

Pour charger les deux bases automatiquement à la place des imports manuels, exécuter `.\START.bat --import` une fois depuis PowerShell. Relancer ensuite START.bat normalement. Aucun import au lancement normal.

Variables facultatives : MONGO_URI, NEO4J_URI, NEO4J_DATABASE, NEO4J_USER, NEO4J_PASSWORD.
Source : https://openflights.org/data et https://github.com/jpatokal/openflights/tree/master/data
OpenFlights / Airline Route Mapper • ODbL et DbCL.
