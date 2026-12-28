// AirRoute BI : notions Neo4j vues en cours (TP5, TP6, chapitre Neo4j).
// Dans Neo4j Browser, exécuter les requêtes une par une pour voir le graphe.

// Q1. Tous les nœuds (extrait).
MATCH (n) RETURN labels(n) AS label, count(*) AS noeuds ORDER BY noeuds DESC;
// Q2. Toutes les relations par type.
MATCH ()-[r]->() RETURN type(r) AS relation, count(*) AS total ORDER BY total DESC;
// Q3. Trouver un nœud par propriété, avec WHERE et une expression régulière.
MATCH (a:ARAirport) WHERE a.name =~ '(?i).*carthage.*' RETURN a.name, a.iata, a.city;
// Q4. Aéroports tunisiens reliés à leur pays (motif avec relation).
MATCH (a:ARAirport)-[:AR_IN_COUNTRY]->(c:ARCountry {name:'Tunisia'}) RETURN a.name, a.iata ORDER BY a.name;

// Q5. CREATE, MERGE, SET, REMOVE, DELETE sur des nœuds de démonstration.
CREATE (:ARDemo {id:'tp_demo', name:'Tunis'});
MATCH (d:ARDemo {id:'tp_demo'}), (t:ARAirport {iata:'TUN'}) MERGE (d)-[r:AR_DEMO_LINK {note:'test'}]->(t) RETURN type(r), t.name;
MATCH (d:ARDemo {id:'tp_demo'}) SET d.name='Tunis-Carthage', d.hub=true REMOVE d.hub RETURN d;
MATCH (:ARDemo)-[r:AR_DEMO_LINK]->() DELETE r;
MATCH (d:ARDemo) DETACH DELETE d;

// Q6. Destinations directes depuis Tunis (à visualiser en graphe).
MATCH (a:ARAirport {iata:'TUN'})-[r:AR_DIRECT]->(b:ARAirport)
RETURN b.name AS destination, b.iata AS iata, r.route_count AS routes, r.distance_km AS km
ORDER BY routes DESC, destination LIMIT 10;
// Q7. Compagnies au départ de Tunis (DISTINCT).
MATCH (a:ARAirline)-[:AR_OPERATES_ROUTE]->(:ARRoute)-[:AR_ROUTE_FROM]->(:ARAirport {iata:'TUN'})
RETURN DISTINCT a.name AS compagnie, a.iata AS iata ORDER BY compagnie;
// Q8. Les dix hubs les plus connectés (agrégation implicite).
MATCH (a:ARAirport)-[:AR_DIRECT]->(b:ARAirport)
RETURN a.name AS aeroport, a.iata AS iata, count(DISTINCT b) AS destinations
ORDER BY destinations DESC, aeroport LIMIT 10;
// Q9. Pays accessibles depuis Tunis, avec la liste des villes (collect).
MATCH (:ARAirport {iata:'TUN'})-[:AR_DIRECT]->(a:ARAirport)-[:AR_IN_COUNTRY]->(c:ARCountry)
RETURN c.name AS pays, count(a) AS aeroports, collect(a.city)[0..5] AS villes ORDER BY aeroports DESC, pays;
// Q10. Recommandation de correspondance : même motif que « co-acteurs » dans le TP6.
MATCH (a:ARAirport {iata:'TUN'})-[:AR_DIRECT]->(b:ARAirport)-[:AR_DIRECT]->(c:ARAirport)
WHERE a<>c AND NOT (a)-[:AR_DIRECT]->(c)
RETURN c.name AS destination, c.iata AS iata, count(DISTINCT b) AS correspondances
ORDER BY correspondances DESC, destination LIMIT 10;
// Q11. OPTIONAL MATCH : aéroports tunisiens, y compris ceux sans aucune liaison.
MATCH (a:ARAirport {country:'Tunisia'}) OPTIONAL MATCH (a)-[r:AR_DIRECT]->()
RETURN a.name AS aeroport, count(r) AS destinations ORDER BY destinations DESC, aeroport;
// Q12. WITH : pays dont au moins 5 aéroports ont plus de 100 destinations.
MATCH (a:ARAirport)-[:AR_DIRECT]->(b) WITH a, count(b) AS n WHERE n > 100
MATCH (a)-[:AR_IN_COUNTRY]->(c:ARCountry) WITH c, count(a) AS grands_aeroports, collect(a.iata) AS codes
WHERE grands_aeroports >= 5 RETURN c.name AS pays, grands_aeroports, codes ORDER BY grands_aeroports DESC, pays;
// Q13. UNWIND et UNION.
UNWIND ['TUN','CDG'] AS code MATCH (:ARAirport {iata:code})-[:AR_DIRECT]->(b) RETURN code AS origine, count(b) AS total
UNION
MATCH (:ARAirport {iata:'JFK'})-[:AR_DIRECT]->(b) RETURN 'JFK' AS origine, count(b) AS total;
// Q14. Plus court chemin en nombre de vols, avec nodes() et length().
MATCH (a:ARAirport {iata:'TUN'}), (b:ARAirport {iata:'CPT'})
MATCH p=shortestPath((a)-[:AR_DIRECT*1..6]->(b))
RETURN [n IN nodes(p) | n.iata] AS itineraire, length(p) AS vols;
// Q15. Liaisons BTS avec le plus de vols observés (juin 2014).
MATCH (s:ARAirport)-[p:AR_BTS_PERFORMANCE]->(t:ARAirport)
RETURN s.iata AS origine, t.iata AS destination, sum(p.flight_records) AS vols, sum(p.cancelled_flights) AS annules
ORDER BY vols DESC, origine, destination LIMIT 10;
// Q16. Ponctualité par compagnie BTS : taux recalculés à partir des effectifs, jamais une moyenne de moyennes.
MATCH ()-[p:AR_BTS_PERFORMANCE]->()
WITH p.carrier_code AS compagnie, sum(p.flight_records) AS vols, sum(p.cancelled_flights) AS annules,
     sum(p.arrival_delay_observations) AS arrivees, sum(p.arrival_delayed_15) AS retards
RETURN compagnie, vols, round(toFloat(annules)/vols,4) AS taux_annulation, round(toFloat(retards)/arrivees,4) AS taux_retard
ORDER BY taux_retard DESC;
// Q17. Recoupement des deux sources : liaisons BTS retrouvées dans OpenFlights.
MATCH (s:ARAirport)-[:AR_BTS_PERFORMANCE]->(t:ARAirport) WITH DISTINCT s, t
RETURN count(*) AS liaisons_bts, sum(CASE WHEN EXISTS { (s)-[:AR_DIRECT]->(t) } THEN 1 ELSE 0 END) AS presentes_dans_openflights;
// Q18. PROFILE : l'index sur iata évite de parcourir tous les aéroports (NodeIndexSeek).
PROFILE MATCH (a:ARAirport {iata:'TUN'}) RETURN a.name;
