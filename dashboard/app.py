import json
import pandas as pd
import streamlit as st
from db import mongo, neo
from queries import MONGO, CYPHER, PATH, mongo_results, neo_results

st.set_page_config(page_title="AirRoute BI", layout="wide")
st.title("AirRoute BI")
st.caption("OpenFlights · réseau historique de 2014")
client = driver = None
try:
    client, db = mongo()
    driver, database = neo()
    def cypher(query, **params):
        return neo_results(driver, database, query, **params)

    cols = st.columns(5)
    for col, name, label in zip(cols, ["airports","airlines","routes"], ["Aéroports","Compagnies","Routes"]):
        col.metric(label, db[name].count_documents({}))
    count = cypher("MATCH ()-[r:AR_DIRECT]->() RETURN count(r) AS n")[0]["n"]
    cols[3].metric("Liaisons directes", count)
    performance_count = db["bts_flight_performance"].count_documents({})
    cols[4].metric("Groupes de vols BTS", performance_count)
    if not count:
        st.warning("Vérifiez les imports avant de lancer les analyses.")

    view = st.radio("Vue", ["MongoDB","Neo4j","Graphe","Itinéraire"], horizontal=True)
    if view == "MongoDB":
        title = st.selectbox("Analyse", list(MONGO))
        collection, stages = MONGO[title]
        if collection not in db.list_collection_names():
            frame = pd.DataFrame()
            st.warning("Importez d'abord le dataset correspondant pour afficher cette analyse.")
        else:
            frame = pd.DataFrame(mongo_results(db, title))
            if frame.empty:
                st.info("Aucun résultat pour cette analyse.")
            else:
                st.dataframe(frame, hide_index=True)
        if len(frame.columns) == 2:
            numbers = frame.select_dtypes(include="number").columns
            if len(numbers) == 1:
                st.bar_chart(frame.set_index(frame.columns.drop(numbers)[0]))
        pipeline = ",\n  ".join(json.dumps(s, ensure_ascii=False) for s in stages)
        st.code(f"db.{collection}.aggregate([\n  {pipeline}\n])", language="javascript")
    elif view == "Neo4j":
        title = st.selectbox("Analyse", list(CYPHER))
        query = CYPHER[title]
        rows = cypher(query)
        if title.startswith(("Vols BTS", "Retards et annulations BTS")) and not rows:
            st.warning("Importez d'abord le CSV BTS dans Neo4j pour afficher cette analyse.")
        elif rows:
            st.dataframe(rows, hide_index=True)
        else:
            st.info("Aucun résultat pour cette analyse.")
        st.code(query, language="cypher")
    elif view == "Graphe":
        query = """MATCH (:ARAirport {iata:'TUN'})-[r:AR_DIRECT]->(b:ARAirport)
RETURN coalesce(b.iata,b.name) AS destination,r.route_count AS routes
ORDER BY routes DESC,b.name LIMIT 16"""
        rows = cypher(query)
        st.caption("Destinations depuis Tunis · nombre de routes par liaison")
        edges = [f'TUN -> {json.dumps(r["destination"], ensure_ascii=False)} [label="{r["routes"]}"];' for r in rows]
        st.graphviz_chart("digraph {rankdir=LR; " + " ".join(edges) + "}")
        st.dataframe(rows, hide_index=True)
        st.code(query, language="cypher")
    else:
        a, b = st.columns(2)
        start = a.text_input("Départ", "TUN", max_chars=3).strip().upper()
        end = b.text_input("Arrivée", "JFK", max_chars=3).strip().upper()
        if start == end:
            st.info("Choisissez deux aéroports différents.")
        elif start and end:
            rows = cypher(PATH, source=start, destination=end)
            if rows:
                st.success(" → ".join(rows[0]["itinerary"]))
                st.write("Correspondances", rows[0]["connections"])
            else:
                st.info("Aucun chemin trouvé en six segments ou moins.")
        st.code(PATH, language="cypher")
except Exception as error:
    st.error(str(error))
finally:
    if client is not None:
        client.close()
    if driver is not None:
        driver.close()
