// Avec Docker, data/clean/ est déjà monté dans le dossier import.
// Avec Neo4j Desktop, copier les quatre CSV de data/clean/ dans le dossier import du DBMS.
// Les deux gros imports sont découpés en transactions de 5 000 lignes pour limiter la mémoire.
// Dans Neo4j Browser, préfixer ces deux requêtes par :auto (inutile avec cypher-shell).
// Le script est rejouable : MERGE et les contraintes évitent les doublons.
CREATE INDEX ar_airport_iata IF NOT EXISTS FOR (a:ARAirport) ON (a.iata);
CREATE CONSTRAINT ar_airport_id IF NOT EXISTS FOR (a:ARAirport) REQUIRE a.id IS UNIQUE;
CREATE CONSTRAINT ar_airline_id IF NOT EXISTS FOR (a:ARAirline) REQUIRE a.id IS UNIQUE;
CREATE CONSTRAINT ar_country_name IF NOT EXISTS FOR (c:ARCountry) REQUIRE c.name IS UNIQUE;
CREATE CONSTRAINT ar_route_id IF NOT EXISTS FOR (r:ARRoute) REQUIRE r.id IS UNIQUE;
CREATE CONSTRAINT ar_route_rel_id IF NOT EXISTS FOR ()-[r:AR_ROUTE]-() REQUIRE r.id IS UNIQUE;
CREATE CONSTRAINT ar_bts_rel_id IF NOT EXISTS FOR ()-[p:AR_BTS_PERFORMANCE]-() REQUIRE p.id IS UNIQUE;
CREATE INDEX ar_bts_performance_date IF NOT EXISTS FOR ()-[p:AR_BTS_PERFORMANCE]-() ON (p.flight_date);

LOAD CSV WITH HEADERS FROM 'file:///airports.csv' AS row
MERGE (a:ARAirport {id:toInteger(row._id)})
SET a.name=row.name, a.city=row.city, a.country=row.country, a.iata=row.iata, a.icao=row.icao,
    a.latitude=toFloat(row.latitude), a.longitude=toFloat(row.longitude),
    a.location=point({latitude:toFloat(row.latitude), longitude:toFloat(row.longitude)});

LOAD CSV WITH HEADERS FROM 'file:///airlines.csv' AS row
MERGE (a:ARAirline {id:toInteger(row._id)})
SET a.name=row.name, a.country=row.country, a.iata=row.iata, a.icao=row.icao, a.active=row.active;

MATCH (a:ARAirport) WHERE a.country IS NOT NULL AND a.country<>''
MERGE (c:ARCountry {name:a.country})
MERGE (a)-[:AR_IN_COUNTRY]->(c);

MATCH (a:ARAirline) WHERE a.country IS NOT NULL AND a.country<>''
MERGE (c:ARCountry {name:a.country})
MERGE (a)-[:AR_BASED_IN]->(c);

LOAD CSV WITH HEADERS FROM 'file:///routes.csv' AS row
CALL (row) {
  MATCH (s:ARAirport {id:toInteger(row.source_id)}), (t:ARAirport {id:toInteger(row.destination_id)}), (a:ARAirline {id:toInteger(row.airline_id)})
  MERGE (s)-[r:AR_ROUTE {id:row._id}]->(t)
  SET r.airline_id=a.id, r.stops=toInteger(row.stops), r.codeshare=(row.codeshare='True'), r.equipment=CASE WHEN row.equipment IS NULL OR row.equipment='' THEN [] ELSE split(row.equipment,' ') END
  MERGE (route:ARRoute {id:row._id})
  SET route.stops=toInteger(row.stops), route.codeshare=(row.codeshare='True'),
      route.equipment=CASE WHEN row.equipment IS NULL OR row.equipment='' THEN [] ELSE split(row.equipment,' ') END
  MERGE (a)-[:AR_OPERATES_ROUTE]->(route)
  MERGE (route)-[:AR_ROUTE_FROM]->(s)
  MERGE (route)-[:AR_ROUTE_TO]->(t)
  MERGE (a)-[:AR_OPERATES_FROM]->(s)
} IN TRANSACTIONS OF 5000 ROWS;

// BTS carrier IDs belong to a separate namespace; preserve them as properties.
LOAD CSV WITH HEADERS FROM 'file:///bts_flight_performance.csv' AS row
CALL (row) {
  MATCH (s:ARAirport {id:toInteger(row.source_id)}), (t:ARAirport {id:toInteger(row.destination_id)})
  MERGE (s)-[p:AR_BTS_PERFORMANCE {id:row._id}]->(t)
  SET p.flight_date=row.flight_date,
      p.carrier_code=row.carrier_code,
      p.dot_airline_id=toInteger(row.dot_airline_id),
      p.origin_iata=row.origin_iata,
      p.destination_iata=row.destination_iata,
      p.flight_records=toInteger(row.flight_records),
      p.operated_flights=toInteger(row.operated_flights),
      p.cancelled_flights=toInteger(row.cancelled_flights),
      p.diverted_flights=toInteger(row.diverted_flights),
      p.cancellation_rate=toFloat(row.cancellation_rate),
      p.departure_delay_observations=toInteger(row.departure_delay_observations),
      p.departure_delayed_15=toInteger(row.departure_delayed_15),
      p.average_departure_delay_min=toFloat(row.average_departure_delay_min),
      p.arrival_delay_observations=toInteger(row.arrival_delay_observations),
      p.arrival_delayed_15=toInteger(row.arrival_delayed_15),
      p.average_arrival_delay_min=toFloat(row.average_arrival_delay_min),
      p.arrival_delay_rate=toFloat(row.arrival_delay_rate)
} IN TRANSACTIONS OF 5000 ROWS;

MATCH (s:ARAirport)-[r:AR_ROUTE]->(t:ARAirport) WHERE r.stops=0
WITH s,t,count(r) AS n,collect(DISTINCT r.airline_id) AS carriers
MERGE (s)-[d:AR_DIRECT]->(t)
SET d.route_count=n, d.carriers=carriers,
    d.distance_km=round(point.distance(s.location,t.location)/1000);

MATCH (a:ARAirport) RETURN count(a);
MATCH (a:ARAirline) RETURN count(a);
MATCH (r:ARRoute) RETURN count(r);
MATCH ()-[r:AR_ROUTE]->() RETURN count(r);
MATCH ()-[p:AR_BTS_PERFORMANCE]->() RETURN count(p);
