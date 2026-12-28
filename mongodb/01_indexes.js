// Exécution : mongosh airroute_bi mongodb/01_indexes.js
// createIndex est idempotent : le script peut être relancé.
db.airports.createIndex({ iata: 1 });
db.airports.createIndex({ country: 1 });
db.airports.createIndex({ location: "2dsphere" });
db.routes.createIndex({ source_id: 1, stops: 1 });
db.routes.createIndex({ destination_id: 1 });
db.routes.createIndex({ airline_id: 1 });
db.routes.createIndex({ source_country: 1, destination_country: 1 });
db.bts_flight_performance.createIndex({ flight_date: 1, carrier_code: 1 });
db.bts_flight_performance.createIndex({ source_id: 1, destination_id: 1, flight_date: 1 });

for (const c of ["airports", "airlines", "routes", "bts_flight_performance"])
  print(c.padEnd(24), db[c].countDocuments(), "documents,", db[c].getIndexes().length, "index");
