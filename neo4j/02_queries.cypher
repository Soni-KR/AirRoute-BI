// Q1. Afficher des aéroports.
MATCH (a:ARAirport) RETURN a LIMIT 20;
// Q2. Afficher les aéroports tunisiens.
MATCH (a:ARAirport {country:'Tunisia'}) RETURN a;
// Q3. Créer, modifier puis supprimer un nœud de démonstration.
CREATE (a:ARDemo {id:'tp_demo',name:'Tunis'}) RETURN a;
MATCH (a:ARDemo {id:'tp_demo'}),(b:ARAirport {iata:'TUN'}) CREATE (a)-[:AR_DEMO_LINK]->(b) RETURN a,b;
MATCH (a:ARDemo {id:'tp_demo'}) SET a.name='Tunis-Carthage' RETURN a;
MATCH (a:ARDemo {id:'tp_demo'}) DETACH DELETE a;
// Q4. Destinations directes depuis Tunis.
MATCH (a:ARAirport {iata:'TUN'})-[r:AR_DIRECT]->(b:ARAirport) RETURN a,r,b;
// Q5. Compagnies au départ de Tunis.
MATCH (a:ARAirline)-[:AR_OPERATES_ROUTE]->(:ARRoute)-[:AR_ROUTE_FROM]->(:ARAirport {iata:'TUN'})
RETURN DISTINCT a.name AS airline,a.iata AS iata ORDER BY airline,iata;
// Q6. Les dix hubs les plus connectés.
MATCH (a:ARAirport)-[:AR_DIRECT]->(b:ARAirport) RETURN a.name AS airport,a.iata AS iata,count(DISTINCT b) AS destinations ORDER BY destinations DESC,airport,iata LIMIT 10;
// Q7. Pays accessibles depuis Tunis.
MATCH (:ARAirport {iata:'TUN'})-[:AR_DIRECT]->(a:ARAirport)-[:AR_IN_COUNTRY]->(c:ARCountry) RETURN c.name AS country,count(DISTINCT a) AS airports ORDER BY airports DESC,country;
// Q8. Destinations avec une correspondance, sans liaison directe.
MATCH (a:ARAirport {iata:'TUN'})-[:AR_DIRECT]->(b:ARAirport)-[:AR_DIRECT]->(c:ARAirport) WHERE a<>c AND NOT (a)-[:AR_DIRECT]->(c) RETURN c.name AS destination,c.iata AS iata,count(DISTINCT b) AS connections ORDER BY connections DESC,destination,iata LIMIT 10;
// Bonus : chemin le plus court.
MATCH (a:ARAirport {iata:'TUN'}),(b:ARAirport {iata:'JFK'}) MATCH p=shortestPath((a)-[:AR_DIRECT*1..6]->(b)) RETURN p;
// BTS Q9. Liaisons aéroport avec le plus de vols observés (juin 2014).
MATCH (s:ARAirport)-[p:AR_BTS_PERFORMANCE]->(t:ARAirport)
RETURN s.iata AS origin,t.iata AS destination,sum(p.flight_records) AS flight_records,
       sum(p.cancelled_flights) AS cancelled
ORDER BY flight_records DESC,origin,destination LIMIT 10;
// BTS Q10. Retards d'arrivée par compagnie; moyenne pondérée par les observations.
MATCH ()-[p:AR_BTS_PERFORMANCE]->()
WITH p.carrier_code AS carrier,p.dot_airline_id AS dot_airline_id,
     sum(p.flight_records) AS flights,
     sum(p.cancelled_flights) AS cancelled,sum(p.arrival_delay_observations) AS observed,
     sum(p.arrival_delayed_15) AS delayed,
     sum(coalesce(p.average_arrival_delay_min,0)*p.arrival_delay_observations) AS weighted_arrival_delay
RETURN carrier,dot_airline_id,flights,cancelled,
       CASE WHEN flights=0 THEN null ELSE toFloat(cancelled)/flights END AS cancellation_rate,
       CASE WHEN observed=0 THEN null ELSE weighted_arrival_delay/observed END AS average_arrival_delay_min,
       CASE WHEN observed=0 THEN null ELSE toFloat(delayed)/observed END AS arrival_delay_rate
ORDER BY arrival_delay_rate DESC,carrier LIMIT 10;
// BTS Q11. Comparer les routes historiques et celles observées dans le mois.
MATCH (s:ARAirport)-[r:AR_DIRECT]->(t:ARAirport)
OPTIONAL MATCH (s)-[p:AR_BTS_PERFORMANCE]->(t)
RETURN s.iata AS origin,t.iata AS destination,r.route_count AS OpenFlights_routes,
       coalesce(sum(p.flight_records),0) AS BTS_flight_records
ORDER BY BTS_flight_records DESC,origin,destination LIMIT 20;
// Q12. Routes historiques détaillées par compagnie et paire d'aéroports.
MATCH (a:ARAirline)-[:AR_OPERATES_ROUTE]->(r:ARRoute)-[:AR_ROUTE_FROM]->(s:ARAirport),
      (r)-[:AR_ROUTE_TO]->(t:ARAirport)
RETURN a.name AS airline,s.iata AS origin,t.iata AS destination,r.stops AS stops,
       r.codeshare AS codeshare
ORDER BY airline,origin,destination LIMIT 25;
