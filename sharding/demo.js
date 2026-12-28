// Exécuté sur le routeur mongos par sharding/run_demo.py, après l'import des routes.
const routes = db.getSiblingDB("airroute_bi").routes;

print("\n=== Répartition des routes entre les shards");
routes.aggregate([{ $collStats: { storageStats: {} } }, { $project: { _id: 0, shard: 1, documents: "$storageStats.count" } }, { $sort: { shard: 1 } }])
  .forEach(d => print(`${d.shard} : ${d.documents} documents`));

function shardsUsed(filter) {
  const plan = routes.find(filter).explain("executionStats");
  const shards = plan.queryPlanner.winningPlan.shards.map(s => s.shardName);
  return `${plan.queryPlanner.winningPlan.stage}, shards interrogés : ${shards.join(", ")}, résultats : ${plan.executionStats.nReturned}`;
}
print("\n=== Filtre sur la clé de partitionnement (source_id = Tunis) : un seul shard");
print(shardsUsed({ source_id: 287 }));
print("\n=== Filtre sur un autre champ (airline_id = Air France) : tous les shards");
print(shardsUsed({ airline_id: 137 }));
