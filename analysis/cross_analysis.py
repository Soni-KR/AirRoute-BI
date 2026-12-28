"""Analyse croisée : la centralité calculée par Neo4j rejoint la ponctualité stockée dans MongoDB.

1. Neo4j -> MongoDB : copie de PageRank, intermédiarité et communauté dans airport_network.
2. MongoDB : jointure $lookup avec mv_airport_performance et corrélation de Spearman.
3. Neo4j GDS : robustesse du réseau, fermetures ciblées contre fermetures aléatoires.
"""
from __future__ import annotations

import random

import pandas as pd
from pymongo import ReplaceOne

from connections import mongo, neo

MIN_FLIGHTS = 300  # environ 10 départs par jour : en dessous, un taux est trop instable
CLOSURES = [0, 10, 25, 50, 100, 200, 300]
RANDOM_DRAWS = 5

JOIN = [
    {"$match": {"vols": {"$gte": MIN_FLIGHTS}}},
    {"$lookup": {"from": "airport_network", "localField": "_id", "foreignField": "_id", "as": "n"}},
    {"$unwind": "$n"},
    {"$project": {"_id": 0, "iata": 1, "name": "$n.name", "vols": 1, "taux_retard": 1, "taux_annulation": 1,
                  "destinations": 1, "pagerank": "$n.pagerank", "betweenness": "$n.betweenness"}},
    {"$sort": {"pagerank": -1}},
]


def copy_metrics(session, db) -> int:
    rows = session.run(
        """MATCH (a:ARConnected)
        RETURN a.id AS _id, a.iata AS iata, a.name AS name, a.country AS country, a.latitude AS lat,
               a.longitude AS lon, a.pagerank AS pagerank, a.betweenness AS betweenness,
               a.betweenness_rank AS betweenness_rank, a.community AS community,
               COUNT { (a)-[:AR_DIRECT]->() } AS destinations"""
    ).data()
    if not rows or rows[0]["pagerank"] is None:
        raise RuntimeError("Exécuter d'abord neo4j/03_advanced.cypher.")
    db.airport_network.bulk_write([ReplaceOne({"_id": r["_id"]}, r, upsert=True) for r in rows])
    return len(rows)


def correlations(db) -> tuple[pd.DataFrame, dict]:
    frame = pd.DataFrame(db.mv_airport_performance.aggregate(JOIN))
    # Spearman = Pearson sur les rangs ; insensible aux très gros hubs.
    ranks = frame[["pagerank", "betweenness", "vols", "taux_retard", "taux_annulation"]].rank()
    matrix = ranks.corr()
    return frame, {
        "airports": len(frame),
        **{f"{x}/{y}": round(float(matrix.loc[x, y]), 3)
           for x in ("pagerank", "betweenness", "vols") for y in ("taux_retard", "taux_annulation")},
    }


def largest_component(session, closed_ids: list[int]) -> int:
    """Taille de la plus grande composante faiblement connexe sans les aéroports fermés."""
    session.run("CALL gds.graph.drop('ar_closed', false) YIELD graphName RETURN graphName").consume()
    session.run(
        """MATCH (s:ARConnected) WHERE NOT s.id IN $closed
        OPTIONAL MATCH (s)-[:AR_DIRECT]->(t:ARConnected) WHERE NOT t.id IN $closed
        RETURN gds.graph.project('ar_closed', s, t)""",
        closed=closed_ids,
    ).consume()
    size = session.run(
        "CALL gds.wcc.stats('ar_closed') YIELD componentDistribution RETURN componentDistribution.max AS m"
    ).single()["m"]
    session.run("CALL gds.graph.drop('ar_closed') YIELD graphName RETURN graphName").consume()
    return size


def robustness(session, db) -> pd.DataFrame:
    ranked = [r["id"] for r in session.run("MATCH (a:ARConnected) RETURN a.id AS id ORDER BY a.betweenness_rank")]
    rows = []
    for n in CLOSURES:
        draws = [largest_component(session, random.Random(2014 + i).sample(ranked, n))
                 for i in range(RANDOM_DRAWS if n else 1)]
        rows.append({"_id": n, "fermes": n, "cible": largest_component(session, ranked[:n]) / len(ranked),
                     "aleatoire": sum(draws) / len(draws) / len(ranked)})
    db.network_robustness.delete_many({})
    db.network_robustness.insert_many(rows)
    return pd.DataFrame(rows).drop(columns="_id")


def main() -> None:
    client, db = mongo()
    driver, database = neo()
    with client, driver, driver.session(database=database) as session:
        print("Aéroports copiés de Neo4j vers MongoDB :", copy_metrics(session, db))
        frame, stats = correlations(db)
        print("\nCorrélations de Spearman, aéroports américains d'au moins", MIN_FLIGHTS, "vols")
        for key, value in stats.items():
            print(f"  {key:30} {value}")
        print("\nDix aéroports américains les plus centraux")
        print(frame.head(10)[["iata", "vols", "pagerank", "taux_retard", "taux_annulation"]].round(3).to_string(index=False))
        print("\nPart du réseau encore reliée après fermeture de N aéroports")
        print(robustness(session, db).round(3).to_string(index=False))


if __name__ == "__main__":
    main()
