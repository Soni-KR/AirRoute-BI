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
"Vols BTS observés par liaison":("bts_flight_performance",[
    {"$group":{"_id":{"origin":"$origin_iata","destination":"$destination_iata"},
               "flight_records":{"$sum":"$flight_records"},
               "cancelled_flights":{"$sum":"$cancelled_flights"}}},
    {"$sort":{"flight_records":-1,"_id.origin":1,"_id.destination":1}},{"$limit":10},
    {"$project":{"_id":0,"origin":"$_id.origin","destination":"$_id.destination",
                 "flight_records":1,"cancelled_flights":1}}]),
"Retards et annulations BTS par compagnie":("bts_flight_performance",[
    {"$group":{"_id":{"carrier":"$carrier_code","dot_airline_id":"$dot_airline_id"},
               "flight_records":{"$sum":"$flight_records"},
               "cancelled_flights":{"$sum":"$cancelled_flights"},
               "arrival_observations":{"$sum":"$arrival_delay_observations"},
               "arrival_delayed_15":{"$sum":"$arrival_delayed_15"},
               "weighted_arrival_delay":{"$sum":{"$multiply":["$average_arrival_delay_min",
                                                              "$arrival_delay_observations"]}}}},
    {"$project":{"_id":0,"carrier":"$_id.carrier","dot_airline_id":"$_id.dot_airline_id",
                 "flight_records":1,"cancelled_flights":1,
                 "cancellation_rate":{"$cond":[{"$gt":["$flight_records",0]},
                                               {"$divide":["$cancelled_flights","$flight_records"]},None]},
                 "arrival_delay_rate":{"$cond":[{"$gt":["$arrival_observations",0]},
                                                {"$divide":["$arrival_delayed_15","$arrival_observations"]},None]},
                 "average_arrival_delay_min":{"$cond":[{"$gt":["$arrival_observations",0]},
                                                       {"$divide":["$weighted_arrival_delay","$arrival_observations"]},None]}}},
    {"$sort":{"arrival_delay_rate":-1,"carrier":1}},{"$limit":10}]),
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
"Compagnies opérant au départ de Tunis":"""MATCH (a:ARAirline)-[:AR_OPERATES_ROUTE]->(:ARRoute)-[:AR_ROUTE_FROM]->(s:ARAirport {iata:'TUN'})
RETURN a.name AS airline,a.iata AS iata ORDER BY airline,iata""",
"Pays accessibles directement depuis Tunis":"""MATCH (:ARAirport {iata:'TUN'})-[:AR_DIRECT]->(a:ARAirport)-[:AR_IN_COUNTRY]->(c:ARCountry)
RETURN c.name AS country,count(DISTINCT a) AS airports ORDER BY airports DESC,country""",
"Concurrence sur les liaisons":"""MATCH (a:ARAirport)-[r:AR_DIRECT]->(b:ARAirport)
RETURN a.iata AS source,b.iata AS destination,size(r.carriers) AS airlines
ORDER BY airlines DESC,source,destination LIMIT 10""",
"Correspondances possibles en deux segments":"""MATCH (a:ARAirport {iata:'TUN'})-[:AR_DIRECT]->(b:ARAirport)-[:AR_DIRECT]->(c:ARAirport)
WHERE a<>c AND NOT (a)-[:AR_DIRECT]->(c)
RETURN c.name AS destination,c.iata AS iata,count(DISTINCT b) AS connections
ORDER BY connections DESC,destination,iata LIMIT 10""",
"Vols BTS observés par liaison":"""MATCH (s:ARAirport)-[p:AR_BTS_PERFORMANCE]->(t:ARAirport)
RETURN s.iata AS origin,t.iata AS destination,sum(p.flight_records) AS flight_records,
       sum(p.cancelled_flights) AS cancelled
ORDER BY flight_records DESC,origin,destination LIMIT 10""",
"Retards et annulations BTS par compagnie":"""MATCH ()-[p:AR_BTS_PERFORMANCE]->()
WITH p.carrier_code AS carrier,p.dot_airline_id AS dot_airline_id,
     sum(p.flight_records) AS flights,
     sum(p.cancelled_flights) AS cancelled,sum(p.arrival_delay_observations) AS observed,
     sum(p.arrival_delayed_15) AS delayed,
     sum(coalesce(p.average_arrival_delay_min,0)*p.arrival_delay_observations) AS weighted_arrival_delay
RETURN carrier,dot_airline_id,flights,cancelled,
       CASE WHEN flights=0 THEN null ELSE toFloat(cancelled)/flights END AS cancellation_rate,
       CASE WHEN observed=0 THEN null ELSE weighted_arrival_delay/observed END AS average_arrival_delay_min,
       CASE WHEN observed=0 THEN null ELSE toFloat(delayed)/observed END AS arrival_delay_rate
ORDER BY arrival_delay_rate DESC,carrier LIMIT 10""",
"Routes détaillées par compagnie":"""MATCH (a:ARAirline)-[:AR_OPERATES_ROUTE]->(r:ARRoute)-[:AR_ROUTE_FROM]->(s:ARAirport),
      (r)-[:AR_ROUTE_TO]->(t:ARAirport)
RETURN a.name AS airline,s.iata AS origin,t.iata AS destination,r.stops AS stops,
       r.codeshare AS codeshare
ORDER BY airline,origin,destination LIMIT 25"""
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
