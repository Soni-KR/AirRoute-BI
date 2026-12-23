"""Idempotent load of the included dataset into dedicated MongoDB collections and namespaced Neo4j graph."""
import json, argparse
from itertools import islice
from db import ROOT, mongo, neo

def records(name):
    with (ROOT/"data"/"clean"/f"{name}.jsonl").open(encoding="utf-8") as f:
        for line in f: yield json.loads(line)

def chunks(iterable,n=1000):
    iterator=iter(iterable)
    while batch:=list(islice(iterator,n)): yield batch

def mongo_load():
    from pymongo import ReplaceOne
    client,db=mongo()
    try:
        for name in ("airports","airlines","routes"):
            for batch in chunks(records(name)):
                db[name].bulk_write([ReplaceOne({"_id":r["_id"]},r,upsert=True) for r in batch],ordered=False)
            print("MongoDB",name,db[name].count_documents({}))
        db.airports.create_index("iata")
        db.airports.create_index("country")
        db.airports.create_index([("location","2dsphere")])
        db.routes.create_index([("source_id",1),("stops",1)])
        db.routes.create_index("destination_id")
        db.routes.create_index("airline_id")
        db.routes.create_index([("source_country",1),("destination_country",1)])
    finally: client.close()

AIRPORTS="""
UNWIND $rows AS x
MERGE (a:ARAirport {id:x._id})
SET a.name=x.name,a.city=x.city,a.country=x.country,a.iata=x.iata,a.icao=x.icao,
    a.latitude=x.location.coordinates[1],a.longitude=x.location.coordinates[0]
FOREACH (_ IN CASE WHEN x.country IS NULL THEN [] ELSE [1] END |
    MERGE (c:ARCountry {name:x.country})
    MERGE (a)-[:AR_IN_COUNTRY]->(c))
"""
AIRLINES="""
UNWIND $rows AS x
MERGE (a:ARAirline {id:x._id})
SET a.name=x.name,a.iata=x.iata,a.icao=x.icao,a.country=x.country,a.active=x.active
FOREACH (_ IN CASE WHEN x.country IS NULL THEN [] ELSE [1] END |
    MERGE (c:ARCountry {name:x.country})
    MERGE (a)-[:AR_BASED_IN]->(c))
"""
ROUTES="""
UNWIND $rows AS x
MATCH (s:ARAirport {id:x.source_id}), (t:ARAirport {id:x.destination_id}),
      (a:ARAirline {id:x.airline_id})
MERGE (s)-[r:AR_ROUTE {id:x._id}]->(t)
SET r.airline_id=x.airline_id,r.stops=x.stops,r.codeshare=x.codeshare,r.equipment=x.equipment
MERGE (a)-[:AR_OPERATES_FROM]->(s)
"""
DIRECT="""
MATCH (s:ARAirport)-[r:AR_ROUTE]->(t:ARAirport)
WHERE r.stops=0
WITH s,t,count(r) AS n,collect(DISTINCT r.airline_id) AS carriers
MERGE (s)-[d:AR_DIRECT]->(t)
SET d.route_count=n,d.carriers=carriers
"""
def neo_load():
    driver,database=neo()
    try:
        with driver.session(database=database) as s:
            for q in [
                "CREATE CONSTRAINT ar_airport_id IF NOT EXISTS FOR (a:ARAirport) REQUIRE a.id IS UNIQUE",
                "CREATE CONSTRAINT ar_airline_id IF NOT EXISTS FOR (a:ARAirline) REQUIRE a.id IS UNIQUE",
                "CREATE CONSTRAINT ar_country_name IF NOT EXISTS FOR (c:ARCountry) REQUIRE c.name IS UNIQUE",
                "CREATE INDEX ar_airport_iata IF NOT EXISTS FOR (a:ARAirport) ON (a.iata)"
            ]: s.run(q).consume()
            for name,q in [("airports",AIRPORTS),("airlines",AIRLINES),("routes",ROUTES)]:
                total=0
                for batch in chunks(records(name)):
                    s.run(q,rows=batch).consume()
                    total+=len(batch)
                print("Neo4j",name,total)
            s.run(DIRECT).consume()
    finally: driver.close()

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--only",choices=["mongo","neo","both"],default="both")
    args=parser.parse_args()
    if args.only in ("mongo","both"): mongo_load()
    if args.only in ("neo","both"): neo_load()

if __name__=="__main__": main()
