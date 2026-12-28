# Questions possibles

Chacun doit pouvoir répondre sur les **deux** bases.

**Pourquoi deux bases ?**
MongoDB regroupe et filtre des documents ; Neo4j suit des relations. Les questions de quantité vont à la première, les questions de chemin à la seconde. Le coût est réel : les données sont dupliquées et il faut garder les deux bases cohérentes. Nos tests vérifient que les totaux sont égaux.

**Pourquoi ne pas tout imbriquer dans un seul document MongoDB ?**
Un aéroport est partagé par des centaines de routes. L'imbriquer dupliquerait ses données et compliquerait les mises à jour. On imbrique ce qu'on lit toujours ensemble (équipements, position).

**`$lookup`, c'est une jointure ? NoSQL n'en a pas, non ?**
C'est l'équivalent d'une jointure externe gauche. Elle existe, mais on la garde pour des petits ensembles, après `$match`, `$group` et `$limit`.

**Pourquoi l'ordre des étapes d'un pipeline compte-t-il ?**
Filtrer tôt réduit les documents traités ensuite, et un `$match` en tête peut utiliser un index.

**MERGE ou CREATE ?**
`CREATE` crée toujours. `MERGE` crée seulement si le motif n'existe pas : l'import peut être relancé. Il faut une contrainte d'unicité, sinon il parcourt tous les nœuds du label.

**PageRank et intermédiarité, quelle différence ?**
PageRank : être relié à des aéroports importants. Intermédiarité : être sur beaucoup de plus courts chemins. Un aéroport moyen mais seul accès à une région peut avoir une forte intermédiarité.

**shortestPath et Dijkstra, quelle différence ?**
`shortestPath` compte les relations (les vols). Dijkstra additionne un poids (les kilomètres). L'itinéraire le plus court en kilomètres peut demander plus de vols.

**Pourquoi des données de 2014 ?**
Les routes OpenFlights ne sont plus mises à jour depuis juin 2014. Nous avons donc pris BTS au même mois. Mélanger 2014 et 2025 aurait donné des conclusions fausses.

**Centralité et retards : la centralité cause-t-elle les retards ?**
Nous ne pouvons pas le dire. C'est une corrélation, sur un seul mois et un seul pays. La météo, la congestion et la compagnie dominante jouent aussi.

**ACID, BASE, CAP ?**
Neo4j est transactionnel et respecte ACID. MongoDB garantit l'atomicité sur un document, et propose des transactions multi-documents sur un replica set. En cas de coupure réseau, un replica set MongoDB privilégie par défaut la cohérence : le côté minoritaire n'accepte plus d'écritures.

**Votre sharding est-il hautement disponible ?**
Non. Chaque shard n'a qu'un membre et tout tourne sur une machine. La démonstration montre la répartition et le routage. En production, il faudrait au moins trois membres par shard.

**Pourquoi une clé hachée ?**
Elle répartit bien les données même si les identifiants se suivent. En contrepartie, une recherche par intervalle sur `source_id` interroge tous les shards.

## Montrer une requête en direct

Le graphe de Tunis, dans Neo4j Browser (http://localhost:7474, ou le port `NEO4J_HTTP_PORT` de `.env`) :

```cypher
MATCH p=(:ARAirport {iata:'TUN'})-[:AR_DIRECT]->(:ARAirport) RETURN p
```

L'effet d'un index, dans `docker exec -it airroute-mongo mongosh airroute_bi` :

```javascript
db.routes.find({ source_id: 287 }).hint({ $natural: 1 }).explain("executionStats").executionStats.totalDocsExamined
db.routes.find({ source_id: 287 }).explain("executionStats").executionStats.totalDocsExamined
```
