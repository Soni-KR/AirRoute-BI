// AirRoute BI : Graph Data Science (GDS), au-delà du cours.
// Avec Docker le plugin est installé automatiquement. Avec Neo4j Desktop : onglet Plugins > Graph Data Science.

// G0. Ne garder que les aéroports ayant au moins une liaison, puis charger le graphe en mémoire.
// Ce graphe disparaît quand Neo4j redémarre : relancer G0 avant d'exécuter G4 ou G5 à la main.
MATCH (a:ARAirport) WHERE EXISTS { (a)-[:AR_DIRECT]-() } SET a:ARConnected;
CALL gds.graph.drop('ar_network', false) YIELD graphName RETURN graphName;
CALL gds.graph.drop('ar_undirected', false) YIELD graphName RETURN graphName;
CALL gds.graph.project('ar_network', 'ARConnected', {AR_DIRECT:{properties:['distance_km','route_count']}})
YIELD nodeCount, relationshipCount RETURN nodeCount, relationshipCount;
CALL gds.graph.project('ar_undirected', 'ARConnected', {AR_DIRECT:{orientation:'UNDIRECTED', properties:'route_count'}})
YIELD nodeCount, relationshipCount RETURN nodeCount, relationshipCount;

// G1. PageRank : un aéroport est important s'il est relié à des aéroports importants.
CALL gds.pageRank.write('ar_network', {writeProperty:'pagerank', maxIterations:100}) YIELD nodePropertiesWritten, didConverge RETURN nodePropertiesWritten, didConverge;
MATCH (a:ARConnected) RETURN a.name AS aeroport, a.iata AS iata, round(a.pagerank,2) AS pagerank ORDER BY pagerank DESC, iata LIMIT 10;

// G2. Intermédiarité : par combien de plus courts chemins passe-t-on ici ? Révèle les points de passage obligés.
CALL gds.betweenness.write('ar_network', {writeProperty:'betweenness'}) YIELD nodePropertiesWritten RETURN nodePropertiesWritten;
MATCH (a:ARConnected) WITH a ORDER BY a.betweenness DESC, a.id
WITH collect(a) AS l UNWIND range(0,size(l)-1) AS i WITH l[i] AS a, i+1 AS rang SET a.betweenness_rank=rang;
MATCH (a:ARConnected) WHERE a.betweenness_rank<=10
RETURN a.betweenness_rank AS rang, a.name AS aeroport, a.iata AS iata, COUNT { (a)-[:AR_DIRECT]->() } AS destinations ORDER BY rang;

// G3. Louvain : communautés d'aéroports densément reliés, sans donner la géographie à l'algorithme.
// concurrency 1 : le résultat est le même à chaque exécution.
CALL gds.louvain.write('ar_undirected', {writeProperty:'community', relationshipWeightProperty:'route_count', concurrency:1})
YIELD communityCount, modularity RETURN communityCount, round(modularity,3) AS modularite;
MATCH (a:ARConnected) WITH a.community AS communaute, a.country AS pays, count(*) AS n ORDER BY n DESC, pays
WITH communaute, sum(n) AS aeroports, collect(pays)[0..4] AS pays_principaux
RETURN communaute, aeroports, pays_principaux ORDER BY aeroports DESC LIMIT 10;

// G4. Dijkstra : le plus court chemin en kilomètres, pas en nombre de vols.
MATCH (a:ARAirport {iata:'TUN'}), (b:ARAirport {iata:'CPT'})
CALL gds.shortestPath.dijkstra.stream('ar_network', {sourceNode:a, targetNode:b, relationshipWeightProperty:'distance_km'})
YIELD totalCost, nodeIds
RETURN [n IN nodeIds | gds.util.asNode(n).iata] AS itineraire, totalCost AS km;

// G5. Robustesse : taille de la plus grande composante quand on ferme les N aéroports les plus centraux.
// Le script analysis/cross_analysis.py répète ce calcul et le compare à des fermetures aléatoires.
CALL gds.wcc.stats('ar_network') YIELD componentCount, componentDistribution
RETURN componentCount AS composantes, componentDistribution.max AS plus_grande;
