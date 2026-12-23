MONGO = {
"Pays avec le plus d'aéroports": ("airports",[
    {"$match":{"country":{"$ne":None}}},{"$group":{"_id":"$country","airports":{"$sum":1}}},
    {"$sort":{"airports":-1,"_id":1}},{"$limit":10}]),
"Compagnies avec le plus de routes":("routes",[
    {"$group":{"_id":"$airline_id","routes":{"$sum":1}}},{"$sort":{"routes":-1,"_id":1}},{"$limit":10},
    {"$lookup":{"from":"airlines","localField":"_id","foreignField":"_id","as":"airline"}},
    {"$unwind":"$airline"},{"$project":{"_id":0,"airline":"$airline.name","routes":1}}]),
"Corridors internationaux":("routes",[
    {"$match":{"source_country":{"$ne":None},"destination_country":{"$ne":None},
               "$expr":{"$ne":["$source_country","$destination_country"]}}},
    {"$group":{"_id":{"source":"$source_country","destination":"$destination_country"},"routes":{"$sum":1}}},
    {"$sort":{"routes":-1,"_id.source":1,"_id.destination":1}},{"$limit":10},
    {"$project":{"_id":0,"source":"$_id.source","destination":"$_id.destination","routes":1}}]),
"Équipements présents dans les routes":("routes",[
    {"$unwind":"$equipment"},{"$group":{"_id":"$equipment","routes":{"$sum":1}}},
    {"$sort":{"routes":-1,"_id":1}},{"$limit":10}]),
"Routes au départ de Tunis":("airports",[
    {"$match":{"iata":"TUN"}},{"$lookup":{"from":"routes","localField":"_id","foreignField":"source_id","as":"routes"}},
    {"$unwind":"$routes"},{"$lookup":{"from":"airports","localField":"routes.destination_id","foreignField":"_id","as":"destination"}},
    {"$unwind":"$destination"},{"$project":{"_id":0,"destination":"$destination.name","iata":"$destination.iata","country":"$destination.country","stops":"$routes.stops"}},
    {"$sort":{"iata":1,"destination":1,"country":1,"stops":1}},{"$limit":20}]),
"Aéroports proches de Tunis (bonus géospatial)":("airports",[
    {"$geoNear":{"near":{"type":"Point","coordinates":[10.2272,36.851]},"distanceField":"distance_m","maxDistance":500000,"spherical":True}},
    {"$project":{"_id":0,"airport":"$name","iata":1,"distance_km":{"$round":[{"$divide":["$distance_m",1000]},1]}}},
    {"$limit":10}])
}
CYPHER = {
"Hubs : destinations directes":"""MATCH (a:ARAirport)-[:AR_DIRECT]->(b:ARAirport)
RETURN a.name AS airport,a.iata AS iata,count(DISTINCT b) AS destinations
ORDER BY destinations DESC,airport,iata LIMIT 10""",
"Destinations de Tunis":"""MATCH (a:ARAirport {iata:'TUN'})-[r:AR_DIRECT]->(b:ARAirport)
RETURN b.name AS airport,b.iata AS iata,b.country AS country,r.route_count AS routes
ORDER BY routes DESC,airport,iata LIMIT 20""",
"Compagnies opérant au départ de Tunis":"""MATCH (a:ARAirline)-[:AR_OPERATES_FROM]->(s:ARAirport {iata:'TUN'})
RETURN a.name AS airline,a.iata AS iata ORDER BY airline,iata""",
"Pays accessibles directement depuis Tunis":"""MATCH (:ARAirport {iata:'TUN'})-[:AR_DIRECT]->(a:ARAirport)-[:AR_IN_COUNTRY]->(c:ARCountry)
RETURN c.name AS country,count(DISTINCT a) AS airports ORDER BY airports DESC,country""",
"Concurrence sur les liaisons":"""MATCH (a:ARAirport)-[r:AR_DIRECT]->(b:ARAirport)
RETURN a.iata AS source,b.iata AS destination,size(r.carriers) AS airlines
ORDER BY airlines DESC,source,destination LIMIT 10""",
"Correspondances possibles en deux segments":"""MATCH (a:ARAirport {iata:'TUN'})-[:AR_DIRECT]->(b:ARAirport)-[:AR_DIRECT]->(c:ARAirport)
WHERE a<>c AND NOT (a)-[:AR_DIRECT]->(c)
RETURN c.name AS destination,c.iata AS iata,count(DISTINCT b) AS connections
ORDER BY connections DESC,destination,iata LIMIT 10"""
}
PATH="""MATCH (a:ARAirport {iata:$source}),(b:ARAirport {iata:$destination})
WHERE a<>b
MATCH p=shortestPath((a)-[:AR_DIRECT*1..6]->(b))
RETURN [n IN nodes(p) | coalesce(n.iata,n.name)] AS itinerary,length(p) AS segments,length(p)-1 AS connections
ORDER BY segments LIMIT 1"""
def mongo_results(db,title):
    coll,pipeline=MONGO[title]
    return list(db[coll].aggregate(pipeline))
def neo_results(driver,database,query,**params):
    with driver.session(database=database) as s:
        return s.run(query,**params).data()
