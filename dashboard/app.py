"""Dashboard AirRoute BI : streamlit run dashboard/app.py"""
import json
import sys
from pathlib import Path

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "analysis"))
from connections import ensure_graph, mongo, neo  # noqa: E402
from cross_analysis import JOIN, MIN_FLIGHTS  # noqa: E402
from queries import CYPHER, DAILY, FEWEST_FLIGHTS, MONGO, NETWORK, SHORTEST_KM  # noqa: E402

BLUE, ORANGE, GREY = "#257de0", "#f47230", "#c2c2c2"
BLUES = ["#84b9f3", "#257de0", "#0e3d7e"]

st.set_page_config(page_title="AirRoute BI", layout="wide")


@st.cache_resource
def connections():
    return mongo()[1], neo()


@st.cache_data(ttl=600, show_spinner="Requête en cours…")
def aggregate(collection: str, pipeline_json: str) -> pd.DataFrame:
    return pd.DataFrame(connections()[0][collection].aggregate(json.loads(pipeline_json)))


def mongo_frame(collection: str, pipeline: list) -> pd.DataFrame:
    return aggregate(collection, json.dumps(pipeline))


@st.cache_data(ttl=600, show_spinner="Requête en cours…")
def cypher(query: str, **params) -> list[dict]:
    driver, database = connections()[1]
    with driver.session(database=database) as session:
        if "'ar_network'" in query:
            ensure_graph(session)
        return session.run(query, **params).data()


def require(frame, script: str) -> None:
    """Message utile plutôt qu'un graphique vide quand une étape de chargement manque."""
    if len(frame) == 0:
        st.warning(f"Données absentes. Exécuter d'abord : {script}")
        st.stop()


def world_map(figure: go.Figure, fit: bool = False, height: int = 560) -> None:
    """Carte sans réseau : les aéroports de MongoDB, en gris, dessinent eux-mêmes les continents."""
    background = mongo_frame("airports", [
        {"$project": {"_id": 0, "lon": {"$arrayElemAt": ["$location.coordinates", 0]},
                      "lat": {"$arrayElemAt": ["$location.coordinates", 1]}}}])
    dots = go.Scatter(x=background.lon, y=background.lat, mode="markers", hoverinfo="skip", showlegend=False,
                      marker=dict(size=3, color="#d5dbe3"))
    figure = go.Figure(data=[dots, *figure.data], layout=figure.layout)
    lon_range, lat_range = [-180, 180], [-58, 82]
    if fit:
        lons = [v for t in figure.data[1:] for v in t.x if v is not None]
        lats = [v for t in figure.data[1:] for v in t.y if v is not None]
        lon_range, lat_range = [min(lons) - 8, max(lons) + 8], [min(lats) - 6, max(lats) + 6]
    axis = dict(showgrid=False, zeroline=False, showticklabels=False, title=None)
    figure.update_xaxes(range=lon_range, **axis)
    figure.update_yaxes(range=lat_range, scaleanchor="x", scaleratio=1.2, **axis)
    figure.update_layout(height=height, margin=dict(l=0, r=0, t=0, b=0), showlegend=False)
    st.plotly_chart(figure, width="stretch")


def airport_input(column, label: str, default: str) -> str:
    return column.text_input(label, default, max_chars=3).strip().upper()


def overview() -> None:
    db = connections()[0]
    links = cypher("MATCH ()-[r:AR_DIRECT]->() RETURN count(r) AS n")[0]["n"]
    flights = mongo_frame("bts_flight_performance", [{"$group": {"_id": None, "n": {"$sum": "$flight_records"}}}])
    values = [("Aéroports", db.airports.estimated_document_count()), ("Compagnies", db.airlines.estimated_document_count()),
              ("Routes", db.routes.estimated_document_count()), ("Liaisons directes", links),
              ("Vols BTS analysés", int(flights.n[0]) if len(flights) else 0)]
    for column, (label, value) in zip(st.columns(5), values):
        column.metric(label, f"{value:,}".replace(",", " "))
    frame = mongo_frame("airport_network", [{"$sort": {"pagerank": -1}}, {"$project": {"_id": 0}}])
    require(frame, "python load_all.py")
    st.subheader("Les aéroports les plus importants du réseau mondial")
    st.caption("Taille et couleur : PageRank calculé par Neo4j GDS, puis stocké dans MongoDB.")
    top = st.slider("Nombre d'aéroports affichés", 50, 1000, 300, 50)
    world_map(px.scatter(frame.head(top), x="lon", y="lat", size="pagerank", color="pagerank", size_max=18,
                             color_continuous_scale=BLUES, hover_name="name",
                             hover_data={"iata": True, "country": True, "destinations": True, "pagerank": ":.2f",
                                         "lat": False, "lon": False}))
    table = frame.head(20)[["name", "iata", "country", "destinations", "pagerank", "betweenness_rank"]].round(2)
    table.columns = ["Aéroport", "IATA", "Pays", "Destinations", "PageRank", "Rang d'intermédiarité"]
    st.dataframe(table, hide_index=True)


def mongo_view() -> None:
    title = st.selectbox("Analyse", list(MONGO))
    collection, pipeline = MONGO[title]
    frame = mongo_frame(collection, pipeline)
    require(frame, "python load_all.py")
    st.dataframe(frame, hide_index=True)
    numbers = frame.select_dtypes(include="number").columns
    if len(frame.columns) == 2 and len(numbers) == 1:
        label = frame.columns.drop(numbers)[0]
        figure = px.bar(frame, x=numbers[0], y=label, orientation="h", color_discrete_sequence=[BLUE])
        figure.update_yaxes(autorange="reversed", title=None, type="category")
        st.plotly_chart(figure, width="stretch")
    stages = ",\n  ".join(json.dumps(stage, ensure_ascii=False) for stage in pipeline)
    st.code(f"db.{collection}.aggregate([\n  {stages}\n])", language="javascript")


def neo_view() -> None:
    query = CYPHER[st.selectbox("Analyse", list(CYPHER))]
    rows = cypher(query)
    require(rows, "python load_all.py")
    st.dataframe(rows, hide_index=True)
    st.code(query, language="cypher")


def network_view() -> None:
    code = airport_input(st.columns(4)[0], "Aéroport (code IATA)", "TUN")
    rows = cypher(NETWORK, iata=code)
    if not rows:
        st.info(f"Aucune liaison directe au départ de {code or '…'}.")
        return
    st.subheader(f"{len(rows)} destinations directes depuis {code}")
    figure = go.Figure()
    lats, lons = [], []
    for r in rows:
        lats += [r["lat0"], r["lat"], None]
        lons += [r["lon0"], r["lon"], None]
    figure.add_scatter(x=lons, y=lats, mode="lines", line=dict(width=1, color=BLUE), opacity=0.5, hoverinfo="skip")
    figure.add_scatter(x=[r["lon"] for r in rows], y=[r["lat"] for r in rows], mode="markers",
                          marker=dict(size=8, color=BLUE, line=dict(width=1, color="white")),
                          text=[f"{r['destination']} ({r['iata']})<br>{r['km']:.0f} km, {r['compagnies']} compagnie(s)" for r in rows],
                          hoverinfo="text")
    world_map(figure, fit=True)
    st.dataframe(pd.DataFrame(rows)[["destination", "iata", "pays", "km", "compagnies"]], hide_index=True)
    st.code(NETWORK, language="cypher")


def itinerary_view() -> None:
    columns = st.columns(4)
    start, end = airport_input(columns[0], "Départ", "TUN"), airport_input(columns[1], "Arrivée", "CPT")
    if not start or not end or start == end:
        st.info("Choisissez deux aéroports différents.")
        return
    figure, found = go.Figure(), False
    options = [("Moins de vols", FEWEST_FLIGHTS, ORANGE), ("Moins de kilomètres", SHORTEST_KM, BLUE)]
    for column, (title, query, color) in zip(st.columns(2), options):
        rows = cypher(query, source=start, destination=end)
        column.markdown(f"**{title}**")
        if not rows:
            column.info("Aucun itinéraire trouvé.")
            continue
        found, row = True, rows[0]
        column.markdown(f"### {' → '.join(row['codes'])}")
        column.write(f"{len(row['codes']) - 1} vol(s), {row['km']:,.0f} km".replace(",", " "))
        figure.add_scatter(x=row["lons"], y=row["lats"], text=row["codes"], mode="lines+markers+text", name=title,
                              textposition="top center", line=dict(width=2, color=color), marker=dict(size=8, color=color))
    if found:
        world_map(figure, fit=True)
        st.caption("Orange : moins de vols (shortestPath). Bleu : moins de kilomètres (Dijkstra, GDS). "
                   "Réseau de 2014 : ce ne sont pas des itinéraires réservables.")
    st.code(SHORTEST_KM, language="cypher")


def punctuality_view() -> None:
    daily = mongo_frame("bts_flight_performance", DAILY)
    require(daily, "python load_all.py")
    st.caption("Vols intérieurs américains, juin 2014. Retard : au moins 15 minutes à l'arrivée.")
    st.subheader("Taux de retard par jour")
    figure = go.Figure()
    figure.add_scatter(x=daily.jour, y=daily.taux, name="Jour", mode="lines+markers", line=dict(color=GREY, width=2))
    figure.add_scatter(x=daily.jour, y=daily.taux_7j, name="Moyenne mobile 7 jours", line=dict(color=BLUE, width=2))
    figure.update_layout(yaxis=dict(tickformat=".0%", rangemode="tozero"), hovermode="x unified",
                         legend=dict(orientation="h", y=1.1), height=360)
    st.plotly_chart(figure, width="stretch")
    left, right = st.columns(2)
    _, pipeline = MONGO["Retards et annulations BTS par compagnie"]
    carriers = mongo_frame("bts_flight_performance", pipeline)
    left.subheader("Par compagnie")
    figure = px.bar(carriers, x="arrival_delay_rate", y="carrier", orientation="h", color_discrete_sequence=[BLUE],
                    text_auto=".0%", hover_data=["flight_records", "cancellation_rate"],
                    labels={"arrival_delay_rate": "Taux de retard", "carrier": ""})
    figure.update_yaxes(autorange="reversed")
    figure.update_xaxes(tickformat=".0%")
    left.plotly_chart(figure, width="stretch")
    right.subheader("Aéroports d'au moins 5 000 départs")
    airports = mongo_frame("mv_airport_performance", [
        {"$match": {"vols": {"$gte": 5000}}}, {"$sort": {"taux_retard": -1}},
        {"$project": {"_id": 0, "iata": 1, "vols": 1, "taux_retard": 1, "taux_annulation": 1}}])
    right.dataframe(airports.style.format({"taux_retard": "{:.1%}", "taux_annulation": "{:.1%}"}), hide_index=True, height=450)


def cross_view() -> None:
    frame = mongo_frame("mv_airport_performance", JOIN)
    require(frame, "python analysis/cross_analysis.py")
    rho = frame[["pagerank", "taux_retard"]].rank().corr().iloc[0, 1]
    st.subheader("Les aéroports centraux sont-ils plus souvent en retard ?")
    st.caption(f"{len(frame)} aéroports américains d'au moins {MIN_FLIGHTS} vols. Corrélation de Spearman : {rho:.2f}. "
               "Une corrélation ne prouve pas une cause, et un seul mois est observé.")
    figure = px.scatter(frame, x="pagerank", y="taux_retard", size="vols", log_x=True, hover_name="name", size_max=30,
                        color_discrete_sequence=[BLUE], hover_data=["iata", "vols"],
                        labels={"pagerank": "PageRank (Neo4j, échelle log)", "taux_retard": "Taux de retard au départ (MongoDB)"})
    figure.update_yaxes(tickformat=".0%")
    st.plotly_chart(figure, width="stretch")

    robust = mongo_frame("network_robustness", [{"$sort": {"fermes": 1}}])
    require(robust, "python analysis/cross_analysis.py")
    st.subheader("Que devient le réseau mondial si des aéroports ferment ?")
    figure = go.Figure()
    for key, name, color in (("aleatoire", "Fermetures au hasard (moyenne de 5 tirages)", BLUE),
                             ("cible", "Fermeture des plus centraux", ORANGE)):
        figure.add_scatter(x=robust.fermes, y=robust[key], name=name, mode="lines+markers", line=dict(color=color, width=2))
    figure.update_layout(xaxis_title="Aéroports fermés", hovermode="x unified", legend=dict(orientation="h", y=1.1),
                         yaxis=dict(title="Part des aéroports encore reliés", tickformat=".0%", range=[0, 1.05]))
    st.plotly_chart(figure, width="stretch")


VIEWS = {"Vue d'ensemble": overview, "MongoDB": mongo_view, "Neo4j": neo_view, "Réseau d'un aéroport": network_view,
         "Itinéraire": itinerary_view, "Ponctualité": punctuality_view, "Analyse croisée": cross_view}

st.title("AirRoute BI")
st.caption("Réseau mondial OpenFlights (juin 2014) et ponctualité BTS (États-Unis, juin 2014) · MongoDB et Neo4j")
choice = st.radio("Vue", list(VIEWS), horizontal=True, label_visibility="collapsed")
try:
    connections()
except Exception as error:
    st.error(f"Connexion impossible : {error}")
    st.info("Vérifier que les conteneurs tournent (docker compose up -d) et que .env est renseigné.")
    st.stop()
VIEWS[choice]()
