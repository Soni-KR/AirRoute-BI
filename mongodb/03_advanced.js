// AirRoute BI : notions MongoDB au-delà du cours.
// Exécution : mongosh airroute_bi mongodb/03_advanced.js  (après 01_indexes.js)
function show(title, result) {
  print("\n=== " + title);
  printjson(result && typeof result.toArray === "function" ? result.toArray() : result);
}
const rate = (n, d) => ({ $cond: [{ $gt: [d, 0] }, { $divide: [n, d] }, null] });

// A1. Schéma flexible ne veut pas dire sans contrôle : validation $jsonSchema.
const schema = {
  bsonType: "object",
  required: ["flight_date", "carrier_code", "source_id", "destination_id", "flight_records", "cancelled_flights"],
  properties: {
    flight_date: { bsonType: "string", pattern: "^2014-06-[0-3][0-9]$" },
    carrier_code: { bsonType: "string", minLength: 2, maxLength: 3 },
    flight_records: { bsonType: "int", minimum: 1 },
    cancelled_flights: { bsonType: "int", minimum: 0 },
    arrival_delay_rate: { bsonType: ["double", "int", "null"], minimum: 0, maximum: 1 },
  },
};
db.runCommand({ collMod: "bts_flight_performance", validator: { $jsonSchema: schema }, validationLevel: "strict" });
let rejected = false;
try {
  db.bts_flight_performance.insertOne({ _id: "invalide", flight_date: "2014-06-01", carrier_code: "AA", flight_records: -3 });
  db.bts_flight_performance.deleteOne({ _id: "invalide" });
} catch (e) { rejected = e.code === 121; }
show("A1. Validation $jsonSchema", {
  documents_non_conformes: db.bts_flight_performance.countDocuments({ $nor: [{ $jsonSchema: schema }] }),
  insertion_invalide_rejetee: rejected });

// A2. Plusieurs agrégations en une seule lecture.
show("A2. Tableau de bord en une requête ($facet)",
  db.bts_flight_performance.aggregate([{ $facet: {
    global: [
      { $group: { _id: null, vols: { $sum: "$flight_records" }, annules: { $sum: "$cancelled_flights" },
                  deroutes: { $sum: "$diverted_flights" }, arrivees: { $sum: "$arrival_delay_observations" },
                  retards: { $sum: "$arrival_delayed_15" } } },
      { $project: { _id: 0, vols: 1, annules: 1, deroutes: 1, taux_retard: { $round: [rate("$retards", "$arrivees"), 4] } } }],
    pires_jours: [
      { $group: { _id: "$flight_date", annules: { $sum: "$cancelled_flights" } } },
      { $sort: { annules: -1, _id: 1 } }, { $limit: 3 }],
    compagnies: [{ $group: { _id: "$carrier_code" } }, { $count: "n" }],
  } }]));

// A3. Fonctions de fenêtre : moyenne mobile et rang, sans auto-jointure.
show("A3. Moyenne mobile sur 7 jours et rang du jour ($setWindowFields)",
  db.bts_flight_performance.aggregate([
    { $group: { _id: { $toDate: "$flight_date" }, retards: { $sum: "$arrival_delayed_15" }, arrivees: { $sum: "$arrival_delay_observations" } } },
    { $set: { taux: rate("$retards", "$arrivees") } },
    { $setWindowFields: { sortBy: { _id: 1 }, output: {
        retards_7j: { $sum: "$retards", window: { documents: [-6, 0] } },
        arrivees_7j: { $sum: "$arrivees", window: { documents: [-6, 0] } } } } },
    { $setWindowFields: { sortBy: { taux: -1 }, output: { rang: { $rank: {} } } } },
    { $project: { _id: 0, jour: { $dateToString: { date: "$_id", format: "%Y-%m-%d" } }, rang: 1,
                  taux: { $round: ["$taux", 3] }, taux_7j: { $round: [rate("$retards_7j", "$arrivees_7j"), 3] } } },
    { $sort: { rang: 1 } }, { $limit: 5 }]));

// A4. Histogramme : comment se répartissent les liaisons selon leur retard ?
show("A4. Liaisons d'au moins 30 vols par tranche de taux de retard ($bucket)",
  db.bts_flight_performance.aggregate([
    { $group: { _id: { o: "$source_id", d: "$destination_id" }, retards: { $sum: "$arrival_delayed_15" }, arrivees: { $sum: "$arrival_delay_observations" } } },
    { $match: { arrivees: { $gte: 30 } } },
    { $bucket: { groupBy: { $divide: ["$retards", "$arrivees"] }, boundaries: [0, 0.1, 0.2, 0.3, 0.4, 0.5, 1.01], output: { liaisons: { $sum: 1 } } } }]));

// A5. Géospatial : la distance est calculée par le moteur grâce à l'index 2dsphere.
show("A5. Cinq aéroports les plus proches de Tunis-Carthage ($geoNear)",
  db.airports.aggregate([
    { $geoNear: { near: { type: "Point", coordinates: [10.2272, 36.851] }, distanceField: "m", spherical: true, query: { iata: { $nin: [null, "TUN"] } } } },
    { $limit: 5 }, { $project: { _id: 0, name: 1, iata: 1, country: 1, km: { $round: [{ $divide: ["$m", 1000] }, 0] } } }]));

// A6. Vue matérialisée par aéroport de départ, réutilisée par le dashboard et l'analyse croisée.
db.bts_flight_performance.aggregate([
  { $group: { _id: "$source_id", iata: { $first: "$origin_iata" }, vols: { $sum: "$flight_records" },
              annules: { $sum: "$cancelled_flights" }, departs: { $sum: "$departure_delay_observations" },
              retards: { $sum: "$departure_delayed_15" }, destinations: { $addToSet: "$destination_id" } } },
  { $set: { destinations: { $size: "$destinations" }, taux_retard: rate("$retards", "$departs"), taux_annulation: rate("$annules", "$vols") } },
  { $merge: { into: "mv_airport_performance", whenMatched: "replace" } }]);
show("A6. Vue matérialisée ($merge) : aéroports d'au moins 5 000 départs les plus en retard",
  db.mv_airport_performance.find({ vols: { $gte: 5000 } }, { _id: 0, iata: 1, vols: 1, taux_retard: 1 }).sort({ taux_retard: -1 }).limit(5));

// A7. MongoDB sait suivre des liens, mais ce n'est pas son point fort (voir analysis/benchmark.py).
show("A7. Aéroports atteignables depuis Tunis en deux vols au plus ($graphLookup)",
  db.airports.aggregate([
    { $match: { iata: "TUN" } },
    { $graphLookup: { from: "routes", startWith: "$_id", connectFromField: "destination_id", connectToField: "source_id",
                      as: "r", maxDepth: 1, restrictSearchWithMatch: { stops: 0 } } },
    { $unwind: "$r" }, { $match: { $expr: { $ne: ["$r.destination_id", "$_id"] } } },
    { $group: { _id: "$r.destination_id" } }, { $count: "aeroports" }]));
