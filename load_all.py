"""Charge tout le projet dans les conteneurs Docker : python load_all.py

Étapes : BTS (téléchargement, préparation) -> MongoDB -> Neo4j -> analyses avancées -> analyse croisée.
Le script est rejouable.
"""
from __future__ import annotations

import io
import subprocess
import sys
import time
import urllib.request
import zipfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "analysis"))
RAW_BTS = ROOT / "data/raw/bts_on_time_2014_06.csv"
CLEAN_BTS = ROOT / "data/clean/bts_flight_performance.csv"
BTS_URL = ("https://transtats.bts.gov/PREZIP/"
           "On_Time_Reporting_Carrier_On_Time_Performance_1987_present_2014_6.zip")
GDS_URL = "https://graphdatascience.ninja/neo4j-graph-data-science-2.13.16.jar"  # pour Neo4j 5.26
GDS_JAR = ROOT / "plugins/graph-data-science.jar"
MONGO, NEO4J = "airroute-mongo", "airroute-neo4j"


def step(title: str) -> None:
    print(f"\n### {title}", flush=True)


def run(*command: str) -> None:
    if subprocess.run(command, cwd=ROOT).returncode:
        raise SystemExit(f"Échec de : {' '.join(command[:4])} ...")


def download(url: str) -> bytes:
    """Télécharge par morceaux de 1 Mo, en parallèle et avec reprise (le serveur BTS est lent)."""
    def request(method="GET", **headers):
        headers["User-Agent"] = "Mozilla/5.0"
        return urllib.request.urlopen(urllib.request.Request(url, method=method, headers=headers), timeout=60)

    with request("HEAD") as head:
        size = int(head.headers["Content-Length"])
    chunk = 1 << 20
    done = []

    def fetch(first: int) -> bytes:
        last = min(first + chunk, size) - 1
        for attempt in range(8):
            try:
                with request(Range=f"bytes={first}-{last}") as response:
                    data = response.read()
                if len(data) == last - first + 1:
                    done.append(first)
                    print(f"\r  {len(done)}/{-(-size // chunk)} Mo", end="", flush=True)
                    return data
            except OSError:
                pass
            time.sleep(2 + attempt)
        raise SystemExit(f"\nTéléchargement impossible : {url}\nVoir l'option manuelle dans le README.")

    with ThreadPoolExecutor(6) as pool:
        content = b"".join(pool.map(fetch, range(0, size, chunk)))
    print()
    return content


def download_bts() -> None:
    with zipfile.ZipFile(io.BytesIO(download(BTS_URL))) as archive:
        name = next(n for n in archive.namelist() if n.lower().endswith(".csv"))
        RAW_BTS.write_bytes(archive.read(name))


def wait_for_databases(minutes: int = 5) -> None:
    from connections import mongo, neo

    deadline = time.time() + minutes * 60
    for name, container, connect in (("MongoDB", MONGO, mongo), ("Neo4j", NEO4J, neo)):
        print(f"  {name} : attente", end="", flush=True)
        while True:
            try:
                connect()[0].close()
                print(" prêt")
                break
            except Exception as error:  # la base démarre encore
                state = subprocess.run(["docker", "inspect", "-f", "{{.State.Running}}", container],
                                       capture_output=True, text=True).stdout.strip()
                if state != "true" or time.time() > deadline or "Unauthorized" in str(error):
                    raise SystemExit(f"\n{name} ne répond pas : {error}\nVoir : docker logs {container}")
                print(".", end="", flush=True)
                time.sleep(5)


def cypher(filename: str) -> None:
    import os

    run("docker", "exec", NEO4J, "cypher-shell", "-u", os.getenv("NEO4J_USER", "neo4j"),
        "-p", os.environ["NEO4J_PASSWORD"], "--format", "plain", "--fail-fast", "-f", f"/scripts/{filename}")


def main() -> None:
    if not (ROOT / ".env").is_file():
        raise SystemExit("Copier d'abord .env.example vers .env")
    if not CLEAN_BTS.is_file():
        if not RAW_BTS.is_file():
            step("Téléchargement BTS, juin 2014")
            download_bts()
        step("Préparation BTS")
        run(sys.executable, "analysis/prepare_bts_performance.py")

    if not GDS_JAR.is_file():
        step("Téléchargement du plugin Neo4j GDS")
        GDS_JAR.parent.mkdir(exist_ok=True)
        GDS_JAR.write_bytes(download(GDS_URL))

    step("Démarrage de MongoDB et Neo4j")
    run("docker", "compose", "up", "-d")
    wait_for_databases()

    step("MongoDB : import, index, analyses avancées")
    for name in ("airports", "airlines", "routes", "bts_flight_performance"):
        run("docker", "exec", MONGO, "mongoimport", "--quiet", "--db", "airroute_bi", "--collection", name,
            "--file", f"/import/{name}.jsonl", "--mode", "upsert")
    for script in ("01_indexes.js", "03_advanced.js"):
        run("docker", "exec", MONGO, "mongosh", "airroute_bi", "--quiet", "--file", f"/scripts/{script}")

    step("Neo4j : import")
    cypher("01_import.cypher")
    step("Neo4j : Graph Data Science")
    cypher("03_advanced.cypher")

    step("Analyse croisée")
    run(sys.executable, "analysis/cross_analysis.py")
    print("\nTerminé. Lancer le dashboard : streamlit run dashboard/app.py")


if __name__ == "__main__":
    main()
