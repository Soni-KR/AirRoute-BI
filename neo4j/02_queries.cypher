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
MATCH (a:ARAirline)-[:AR_OPERATES_FROM]->(:ARAirport {iata:'TUN'}) RETURN a.name AS airline,a.iata AS iata ORDER BY airline,iata;
// Q6. Les dix hubs les plus connectés.
MATCH (a:ARAirport)-[:AR_DIRECT]->(b:ARAirport) RETURN a.name AS airport,a.iata AS iata,count(DISTINCT b) AS destinations ORDER BY destinations DESC,airport,iata LIMIT 10;
// Q7. Pays accessibles depuis Tunis.
MATCH (:ARAirport {iata:'TUN'})-[:AR_DIRECT]->(a:ARAirport)-[:AR_IN_COUNTRY]->(c:ARCountry) RETURN c.name AS country,count(DISTINCT a) AS airports ORDER BY airports DESC,country;
// Q8. Destinations avec une correspondance, sans liaison directe.
MATCH (a:ARAirport {iata:'TUN'})-[:AR_DIRECT]->(b:ARAirport)-[:AR_DIRECT]->(c:ARAirport) WHERE a<>c AND NOT (a)-[:AR_DIRECT]->(c) RETURN c.name AS destination,c.iata AS iata,count(DISTINCT b) AS connections ORDER BY connections DESC,destination,iata LIMIT 10;
// Bonus : chemin le plus court.
MATCH (a:ARAirport {iata:'TUN'}),(b:ARAirport {iata:'JFK'}) MATCH p=shortestPath((a)-[:AR_DIRECT*1..6]->(b)) RETURN p;
