// Copier les trois CSV de data/clean/ dans le dossier import du DBMS Neo4j.
CREATE INDEX ar_airport_iata IF NOT EXISTS FOR (a:ARAirport) ON (a.iata);
CREATE CONSTRAINT ar_airport_id IF NOT EXISTS FOR (a:ARAirport) REQUIRE a.id IS UNIQUE;
CREATE CONSTRAINT ar_airline_id IF NOT EXISTS FOR (a:ARAirline) REQUIRE a.id IS UNIQUE;
CREATE CONSTRAINT ar_country_name IF NOT EXISTS FOR (c:ARCountry) REQUIRE c.name IS UNIQUE;

LOAD CSV WITH HEADERS FROM 'file:///airports.csv' AS row
MERGE (a:ARAirport {id:toInteger(row._id)})
SET a.name=row.name, a.city=row.city, a.country=row.country, a.iata=row.iata, a.icao=row.icao,
    a.latitude=toFloat(row.latitude), a.longitude=toFloat(row.longitude);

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
MATCH (s:ARAirport {id:toInteger(row.source_id)}), (t:ARAirport {id:toInteger(row.destination_id)}), (a:ARAirline {id:toInteger(row.airline_id)})
MERGE (s)-[r:AR_ROUTE {id:row._id}]->(t)
SET r.airline_id=a.id, r.stops=toInteger(row.stops), r.codeshare=(row.codeshare='True'), r.equipment=CASE WHEN row.equipment IS NULL OR row.equipment='' THEN [] ELSE split(row.equipment,' ') END
MERGE (a)-[:AR_OPERATES_FROM]->(s);

MATCH (s:ARAirport)-[r:AR_ROUTE]->(t:ARAirport) WHERE r.stops=0
WITH s,t,count(r) AS n,collect(DISTINCT r.airline_id) AS carriers
MERGE (s)-[d:AR_DIRECT]->(t)
SET d.route_count=n,d.carriers=carriers;

MATCH (a:ARAirport) RETURN count(a);
MATCH (a:ARAirline) RETURN count(a);
MATCH ()-[r:AR_ROUTE]->() RETURN count(r);
