// AirRoute BI : notions MongoDB vues en cours.
// Exécution : mongosh airroute_bi mongodb/02_queries.js
// En interactif : coller d'abord la fonction show, puis n'importe quelle requête.
function show(title, result) {
  print("\n=== " + title);
  printjson(result && typeof result.toArray === "function" ? result.toArray() : result);
}

// ---------------------------------------------------------------- Chapitre 3 : lecture
show("Q1. Aéroports tunisiens (projection, tri)",
  db.airports.find({ country: "Tunisia" }, { _id: 0, name: 1, city: 1, iata: 1 }).sort({ name: 1 }));

show("Q2. Nombre d'aéroports tunisiens", db.airports.countDocuments({ country: "Tunisia" }));

show("Q3. Nombre de pays distincts", db.airports.distinct("country").length);

show("Q4. Aéroports dont le nom contient « Carthage » ($regex)",
  db.airports.find({ name: { $regex: "carthage", $options: "i" } }, { _id: 0, name: 1, iata: 1 }));

show("Q5. Aéroports situés entre 12 000 et 13 000 pieds ($gte, $lt)",
  db.airports.find({ altitude_ft: { $gte: 12000, $lt: 13000 } }, { _id: 0, name: 1, country: 1, altitude_ft: 1 })
    .sort({ altitude_ft: -1 }).limit(5));

show("Q6. Aéroports du Maghreb avec un code IATA ($in, $type)",
  db.airports.countDocuments({ country: { $in: ["Tunisia", "Algeria", "Morocco"] }, iata: { $type: "string" } }));

show("Q7. Routes internes à la Tunisie ou avec escale ($or)",
  db.routes.countDocuments({ $or: [
    { source_country: "Tunisia", destination_country: "Tunisia" },
    { stops: { $gt: 0 } }] }));

show("Q8. Routes exploitées à la fois en A320 et en B738 ($all sur un tableau)",
  db.routes.countDocuments({ equipment: { $all: ["320", "738"] } }));

show("Q9. Compagnies sans indicatif radio (null ou absent)",
  { null_ou_absent: db.airlines.countDocuments({ callsign: null }),
    champ_present: db.airlines.countDocuments({ callsign: { $exists: true } }) });

// Le filtre $not écarte une fiche « [Duplicate] » placée par erreur au pôle Nord dans OpenFlights.
show("Q10. Aéroports les plus au nord (sous-document GeoJSON, notation pointée)",
  db.airports.find({ "location.coordinates.1": { $gt: 78 }, name: { $not: /^\[Duplicate\]/ } }, { _id: 0, name: 1, "location.coordinates": 1 })
    .sort({ "location.coordinates.1": -1 }).limit(3));

// ---------------------------------------------------------------- Chapitre 3 : écriture
// Collection de démonstration : les données importées ne sont jamais modifiées.
const demo = db.demo_scenarios;
demo.drop();
demo.insertMany([
  { _id: "tun", name: "Tunis", tags: ["BI"], visites: 1 },
  { _id: "sfa", name: "Sfax", tags: ["BI", "test"], visites: 5 }]);
demo.updateOne({ _id: "tun" }, { $set: { name: "Tunis-Carthage" }, $inc: { visites: 2 }, $push: { tags: "hub" } });
show("Q11. insertMany puis updateOne ($set, $inc, $push)", demo.findOne({ _id: "tun" }));

demo.updateMany({}, { $set: { lesAvis: "" } });
demo.updateMany({}, { $unset: { lesAvis: 1 } });
demo.updateOne({ _id: "sfa" }, { $set: { "tags.0": "Advanced BI" }, $inc: { visites: -1 } });
demo.updateOne({ _id: "sfa" }, { $pull: { tags: "test" } });
demo.updateOne({ _id: "tun" }, { $pop: { tags: -1 } });
show("Q12. updateMany, $unset, élément de tableau par indice, $pull, $pop", demo.find());

demo.updateOne({ _id: "dje" }, { $set: { name: "Djerba" } }, { upsert: true });
demo.deleteOne({ _id: "sfa" });
show("Q13. upsert puis deleteOne", demo.find());
demo.drop();

// ---------------------------------------------------------------- Chapitre 4 : agrégation
show("Q14. Dix pays avec le plus d'aéroports ($match, $group, $sort, $limit)",
  db.airports.aggregate([
    { $match: { country: { $ne: null } } },
    { $group: { _id: "$country", airports: { $sum: 1 } } },
    { $sort: { airports: -1, _id: 1 } }, { $limit: 10 }]));

show("Q15. Altitude moyenne et maximale par pays ($avg, $max)",
  db.airports.aggregate([
    { $group: { _id: "$country", aeroports: { $sum: 1 }, moyenne_ft: { $avg: "$altitude_ft" }, max_ft: { $max: "$altitude_ft" } } },
    { $match: { aeroports: { $gte: 10 } } },
    { $project: { max_ft: 1, moyenne_ft: { $round: ["$moyenne_ft", 0] } } },
    { $sort: { moyenne_ft: -1 } }, { $limit: 5 }]));

show("Q16. Villes par pays du Maghreb ($addToSet, $size)",
  db.airports.aggregate([
    { $match: { country: { $in: ["Tunisia", "Algeria", "Morocco"] }, city: { $ne: null } } },
    { $group: { _id: "$country", villes: { $addToSet: "$city" } } },
    { $project: { nb_villes: { $size: "$villes" } } }, { $sort: { _id: 1 } }]));

show("Q17. Équipements les plus fréquents ($unwind)",
  db.routes.aggregate([
    { $unwind: "$equipment" },
    { $group: { _id: "$equipment", routes: { $sum: 1 } } },
    { $sort: { routes: -1, _id: 1 } }, { $limit: 5 }]));

show("Q18. Compagnies avec le plus de routes ($lookup, $arrayElemAt)",
  db.routes.aggregate([
    { $group: { _id: "$airline_id", routes: { $sum: 1 } } },
    { $sort: { routes: -1, _id: 1 } }, { $limit: 5 },
    { $lookup: { from: "airlines", localField: "_id", foreignField: "_id", as: "airline" } },
    { $project: { _id: 0, routes: 1, compagnie: { $arrayElemAt: ["$airline.name", 0] } } }]));

show("Q19. Fonctions de chaînes ($toUpper, $concat, $strLenCP, $substrCP)",
  db.airports.aggregate([
    { $match: { country: "Tunisia", iata: { $ne: null } } }, { $sort: { name: 1 } }, { $limit: 3 },
    { $project: { _id: 0, libelle: { $concat: [{ $toUpper: "$city" }, " - ", "$iata"] },
                  longueur: { $strLenCP: "$name" }, debut: { $substrCP: ["$name", 0, 4] } } }]));

show("Q20. Vols et retards par jour de la semaine (dates, $isoDayOfWeek)",
  db.bts_flight_performance.aggregate([
    { $group: { _id: { $isoDayOfWeek: { $toDate: "$flight_date" } },
                vols: { $sum: "$flight_records" }, arrivees: { $sum: "$arrival_delay_observations" },
                retards: { $sum: "$arrival_delayed_15" } } },
    { $project: { vols: 1, taux_retard: { $round: [{ $divide: ["$retards", "$arrivees"] }, 3] } } },
    { $sort: { _id: 1 } }]));

show("Q21. Liaison la plus fréquentée au départ de chaque aéroport ($first après $sort)",
  db.bts_flight_performance.aggregate([
    { $group: { _id: { o: "$origin_iata", d: "$destination_iata" }, vols: { $sum: "$flight_records" } } },
    { $sort: { vols: -1, "_id.o": 1, "_id.d": 1 } },
    { $group: { _id: "$_id.o", destination: { $first: "$_id.d" }, vols: { $first: "$vols" } } },
    { $sort: { vols: -1, _id: 1 } }, { $skip: 0 }, { $limit: 5 }]));

show("Q22. Ponctualité par compagnie (retard = au moins 15 min à l'arrivée)",
  db.bts_flight_performance.aggregate([
    { $group: { _id: "$carrier_code", vols: { $sum: "$flight_records" }, annules: { $sum: "$cancelled_flights" },
                arrivees: { $sum: "$arrival_delay_observations" }, retards: { $sum: "$arrival_delayed_15" } } },
    { $project: { vols: 1, taux_annulation: { $round: [{ $divide: ["$annules", "$vols"] }, 4] },
                  taux_retard: { $round: [{ $divide: ["$retards", "$arrivees"] }, 4] } } },
    { $sort: { taux_retard: -1, _id: 1 } }]));

db.routes.aggregate([
  { $group: { _id: "$source_country", routes: { $sum: 1 } } },
  { $out: "demo_routes_par_pays" }]);
show("Q23. Résultat stocké dans une collection ($out)",
  db.demo_routes_par_pays.find().sort({ routes: -1 }).limit(3));
db.demo_routes_par_pays.drop();

// ---------------------------------------------------------------- Indexation
function plan(cursor) {
  const s = cursor.explain("executionStats");
  const stages = [];
  (function walk(p) { if (!p) return; stages.push(p.stage); walk(p.inputStage); })(s.queryPlanner.winningPlan.queryPlan || s.queryPlanner.winningPlan);
  return { stages: stages.join(" <- "), documents_lus: s.executionStats.totalDocsExamined,
           resultats: s.executionStats.nReturned, ms: s.executionStats.executionTimeMillis };
}
show("Q24. Même recherche sans index puis avec index (explain)", {
  sans_index: plan(db.routes.find({ source_id: 287 }).hint({ $natural: 1 })),
  avec_index: plan(db.routes.find({ source_id: 287 })) });
show("Q25. Requête couverte : l'index suffit, aucun document lu",
  plan(db.routes.find({ source_id: 287 }, { _id: 0, source_id: 1, stops: 1 })));
