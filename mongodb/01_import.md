# Import dans MongoDB (chapitre 3 : import / export)

`python load_all.py` exécute automatiquement ces étapes. Voici la version manuelle.

## 1. mongoimport

L'option `--mode upsert` rend l'import rejouable : un document déjà présent est remplacé, pas dupliqué.

Avec Docker (le dossier `data/clean` est monté dans `/import`) :

```powershell
docker exec airroute-mongo mongoimport --db airroute_bi --collection airports --file /import/airports.jsonl --mode upsert
docker exec airroute-mongo mongoimport --db airroute_bi --collection airlines --file /import/airlines.jsonl --mode upsert
docker exec airroute-mongo mongoimport --db airroute_bi --collection routes --file /import/routes.jsonl --mode upsert
docker exec airroute-mongo mongoimport --db airroute_bi --collection bts_flight_performance --file /import/bts_flight_performance.jsonl --mode upsert
```

Avec une installation locale de MongoDB, depuis la racine du projet : mêmes commandes sans
`docker exec airroute-mongo`, et `data/clean/` à la place de `/import/`.

## 2. Index

```powershell
docker exec airroute-mongo mongosh airroute_bi --quiet --file /scripts/01_indexes.js
```

## 3. Requêtes

```powershell
docker exec airroute-mongo mongosh airroute_bi --quiet --file /scripts/02_queries.js
docker exec airroute-mongo mongosh airroute_bi --quiet --file /scripts/03_advanced.js
```

Pour travailler en interactif : `docker exec -it airroute-mongo mongosh airroute_bi`, puis coller les requêtes.

## 4. Export et sauvegarde

```powershell
docker exec airroute-mongo mongoexport --db airroute_bi --collection airlines --out /tmp/airlines.json
docker exec airroute-mongo mongodump --db airroute_bi --out /tmp/backup
docker exec airroute-mongo mongorestore --db airroute_restore /tmp/backup/airroute_bi
```
