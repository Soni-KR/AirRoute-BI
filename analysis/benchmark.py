"""Même question posée aux deux bases : combien d'aéroports atteint-on depuis Tunis en k vols au plus ?

Les résultats doivent être identiques ; seuls les temps diffèrent. Médiane de 5 exécutions après une
exécution de chauffe. Mesure sur un seul poste : elle illustre le modèle de données, pas une performance
générale des deux produits.
"""
from __future__ import annotations

import statistics
import time

from connections import mongo, neo


def mongo_reach(db, hops: int) -> int:
    """Parcours en largeur : une agrégation par niveau, comme une jointure répétée."""
    start = db.airports.find_one({"iata": "TUN"}, {"_id": 1})["_id"]
    seen, frontier = {start}, [start]
    for _ in range(hops):
        found = db.routes.aggregate([
            {"$match": {"source_id": {"$in": frontier}, "stops": 0}}, {"$group": {"_id": "$destination_id"}}])
        frontier = [d["_id"] for d in found if d["_id"] not in seen]
        seen.update(frontier)
    return len(seen) - 1


def mongo_graphlookup(db, hops: int) -> int:
    rows = list(db.airports.aggregate([
        {"$match": {"iata": "TUN"}},
        {"$graphLookup": {"from": "routes", "startWith": "$_id", "connectFromField": "destination_id",
                          "connectToField": "source_id", "as": "r", "maxDepth": hops - 1,
                          "restrictSearchWithMatch": {"stops": 0}}},
        {"$unwind": "$r"}, {"$match": {"$expr": {"$ne": ["$r.destination_id", "$_id"]}}},
        {"$group": {"_id": "$r.destination_id"}}, {"$count": "n"}], allowDiskUse=True))
    return rows[0]["n"]


def neo_reach(session, hops: int) -> int:
    return session.run(
        f"MATCH (a:ARAirport {{iata:'TUN'}})-[:AR_DIRECT*1..{hops}]->(b) WHERE b<>a "
        "RETURN count(DISTINCT b) AS n").single()["n"]


def timed(function, *args) -> tuple[int, float]:
    result = function(*args)
    samples = []
    for _ in range(5):
        start = time.perf_counter()
        assert function(*args) == result
        samples.append((time.perf_counter() - start) * 1000)
    return result, statistics.median(samples)


def main() -> None:
    client, db = mongo()
    driver, database = neo()
    with client, driver, driver.session(database=database) as session:
        print(f"{'vols max':>8} {'aéroports':>10} {'Mongo $graphLookup':>19} {'Mongo par niveau':>17} {'Neo4j':>10}   (ms)")
        for hops in (1, 2, 3):
            n1, t1 = timed(mongo_graphlookup, db, hops)
            n2, t2 = timed(mongo_reach, db, hops)
            n3, t3 = timed(neo_reach, session, hops)
            if not n1 == n2 == n3:
                raise SystemExit(f"Résultats différents pour {hops} vols : {n1}, {n2}, {n3}")
            print(f"{hops:>8} {n1:>10} {t1:>19.1f} {t2:>17.1f} {t3:>10.1f}")


if __name__ == "__main__":
    main()
