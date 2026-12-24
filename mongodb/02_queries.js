// Dans mongosh : use airroute_bi
// Q1. Afficher les aéroports tunisiens (projection et tri).
db.airports.find({country:"Tunisia"},{_id:0,name:1,city:1}).sort({name:1})
// Q2. Compter les aéroports tunisiens.
db.airports.countDocuments({country:"Tunisia"})
// Q3. Afficher les pays distincts.
db.airports.distinct("country")
// Q4. Ajouter, consulter, modifier et supprimer un document de démonstration.
db.demo_scenarios.insertOne({_id:"tp_demo",name:"Tunis",tags:["BI"]})
db.demo_scenarios.find({_id:"tp_demo"})
db.demo_scenarios.updateOne({_id:"tp_demo"},{$set:{name:"Tunis-Carthage"},$push:{tags:"Neo4j"}})
db.demo_scenarios.updateOne({_id:"tp_demo"},{$pull:{tags:"BI"}})
db.demo_scenarios.deleteOne({_id:"tp_demo"})
// Q5. Les dix pays avec le plus d'aéroports.
db.airports.aggregate([{$match:{country:{$ne:null}}},{$group:{_id:"$country",airports:{$sum:1}}},{$sort:{airports:-1,_id:1}},{$limit:10}])
// Q6. Altitude moyenne et maximale par pays.
db.airports.aggregate([{$group:{_id:"$country",moyenne:{$avg:"$altitude_ft"},max:{$max:"$altitude_ft"}}},{$limit:10}])
// Q7. Équipements les plus fréquents.
db.routes.aggregate([{$unwind:"$equipment"},{$group:{_id:"$equipment",routes:{$sum:1}}},{$sort:{routes:-1,_id:1}},{$limit:10}])
// Q8. Associer chaque route à sa compagnie.
db.routes.aggregate([{$limit:5},{$lookup:{from:"airlines",localField:"airline_id",foreignField:"_id",as:"compagnie"}},{$project:{source_id:1,destination_id:1,"compagnie.name":1}}])
// Bonus : index et plan d'exécution.
db.routes.createIndex({source_id:1,stops:1})
db.airports.createIndex({iata:1})
db.airports.find({iata:"TUN"}).explain("executionStats")
db.airports.createIndex({location:"2dsphere"})
db.airports.aggregate([{$geoNear:{near:{type:"Point",coordinates:[10.2272,36.851]},distanceField:"distance_m",spherical:true}},{$limit:5}])
// BTS. Dix liaisons aeroport avec le plus de vols observes en juin 2014.
db.bts_flight_performance.aggregate([
  {$group:{_id:{origin:"$origin_iata",destination:"$destination_iata"},flights:{$sum:"$flight_records"},cancelled:{$sum:"$cancelled_flights"}}},
  {$sort:{flights:-1,_id.origin:1,_id.destination:1}},{$limit:10}
])
// BTS. Taux de retard d'arrivee par compagnie (retard >= 15 min / arrivees observees).
db.bts_flight_performance.aggregate([
  {$group:{_id:{carrier:"$carrier_code",dot_airline_id:"$dot_airline_id"},flights:{$sum:"$flight_records"},arrival_observations:{$sum:"$arrival_delay_observations"},arrival_delayed_15:{$sum:"$arrival_delayed_15"},weighted_arrival_delay:{$sum:{$multiply:["$average_arrival_delay_min","$arrival_delay_observations"]}},cancelled:{$sum:"$cancelled_flights"}}},
  {$project:{_id:0,carrier:"$_id.carrier",dot_airline_id:"$_id.dot_airline_id",flights:1,cancelled:1,cancellation_rate:{$divide:["$cancelled","$flights"]},average_arrival_delay_min:{$cond:[{$gt:["$arrival_observations",0]},{$divide:["$weighted_arrival_delay","$arrival_observations"]},null]},arrival_delay_rate:{$cond:[{$gt:["$arrival_observations",0]},{$divide:["$arrival_delayed_15","$arrival_observations"]},null]}}},
  {$sort:{arrival_delay_rate:-1,carrier:1}},{$limit:10}
])
