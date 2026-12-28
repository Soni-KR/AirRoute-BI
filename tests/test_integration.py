"""Cohérence entre MongoDB et Neo4j. Ignoré si les bases ne sont pas démarrées et chargées."""
import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "analysis"), str(ROOT / "dashboard")]


@pytest.fixture(scope="module")
def stores():
    connections = pytest.importorskip("connections")
    try:
        client, db = connections.mongo()
        driver, database = connections.neo()
    except Exception as error:
        pytest.skip(f"bases indisponibles : {error}")
    with client, driver, driver.session(database=database) as session:
        if not db.bts_flight_performance.estimated_document_count():
            pytest.skip("données non chargées : python load_all.py")
        yield db, session


def total(db, field):
    return next(db.bts_flight_performance.aggregate([{"$group": {"_id": None, "n": {"$sum": f"${field}"}}}]))["n"]


@pytest.mark.parametrize("collection,label", [("airports", "ARAirport"), ("airlines", "ARAirline"), ("routes", "ARRoute")])
def test_same_entities_in_both_stores(stores, collection, label):
    db, session = stores
    nodes = session.run(f"MATCH (n:{label}) RETURN count(n) AS n").single()["n"]
    assert db[collection].count_documents({}) == nodes


@pytest.mark.parametrize("field", ["flight_records", "cancelled_flights", "arrival_delayed_15", "arrival_delay_observations"])
def test_same_bts_totals_in_both_stores(stores, field):
    db, session = stores
    graph = session.run(f"MATCH ()-[p:AR_BTS_PERFORMANCE]->() RETURN sum(p.{field}) AS n").single()["n"]
    assert total(db, field) == graph


def test_bts_figures_are_consistent(stores):
    db, _ = stores
    assert total(db, "operated_flights") + total(db, "cancelled_flights") == total(db, "flight_records")
    assert total(db, "arrival_delay_observations") <= total(db, "operated_flights")
    assert len(db.bts_flight_performance.distinct("flight_date")) == 30


def test_direct_links_match_nonstop_routes(stores):
    db, session = stores
    pairs = next(db.routes.aggregate([
        {"$match": {"stops": 0}}, {"$group": {"_id": {"s": "$source_id", "t": "$destination_id"}}}, {"$count": "n"}]))["n"]
    assert session.run("MATCH ()-[r:AR_DIRECT]->() RETURN count(r) AS n").single()["n"] == pairs


def test_distance_is_plausible(stores):
    _, session = stores
    km = session.run("MATCH (:ARAirport {iata:'TUN'})-[r:AR_DIRECT]->(:ARAirport {iata:'CDG'}) RETURN r.distance_km AS km").single()["km"]
    assert 1450 < km < 1520


def test_dijkstra_is_never_longer_than_fewest_flights(stores):
    from connections import ensure_graph
    from queries import FEWEST_FLIGHTS, SHORTEST_KM

    _, session = stores
    session.run("CALL gds.graph.drop('ar_network', false)").consume()  # comme après un redémarrage de Neo4j
    ensure_graph(session)
    for source, destination in (("TUN", "CPT"), ("TUN", "JFK"), ("CDG", "LAX")):
        parameters = {"source": source, "destination": destination}
        fewest = session.run(FEWEST_FLIGHTS, parameters).single()
        shortest = session.run(SHORTEST_KM, parameters).single()
        assert shortest["km"] <= fewest["km"]
        assert len(fewest["codes"]) <= len(shortest["codes"])


def test_metrics_were_copied_to_mongodb(stores):
    db, session = stores
    top = session.run("MATCH (a:ARConnected) RETURN a.iata AS iata ORDER BY a.pagerank DESC LIMIT 5").value()
    assert [d["iata"] for d in db.airport_network.find().sort("pagerank", -1).limit(5)] == top


def test_every_dashboard_query_returns_rows(stores):
    from queries import CYPHER, MONGO

    db, session = stores
    for title, (collection, pipeline) in MONGO.items():
        assert list(db[collection].aggregate(pipeline)), title
    for title, query in CYPHER.items():
        assert session.run(query).data(), title


def test_course_cypher_file_runs(stores):
    _, session = stores
    text = re.sub(r"^//.*$", "", (ROOT / "neo4j/02_queries.cypher").read_text(encoding="utf-8"), flags=re.M)
    statements = [s for s in text.split(";") if s.strip()]
    assert len(statements) > 18
    for statement in statements:
        session.run(statement).consume()
    assert session.run("MATCH (d:ARDemo) RETURN count(d) AS n").single()["n"] == 0
