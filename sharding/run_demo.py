"""Démarre le cluster, partitionne les routes et montre le routage : python sharding/run_demo.py

Pour tout supprimer ensuite : docker compose -f sharding/docker-compose.yml down -v
"""
import subprocess
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent


def docker(*args: str, check: bool = True) -> subprocess.CompletedProcess:
    result = subprocess.run(["docker", *args], capture_output=True, text=True, encoding="utf-8")
    if check and result.returncode:
        raise SystemExit(result.stderr or result.stdout)
    return result


def evaluate(container: str, script: str) -> str:
    """Réessaie tant que le serveur démarre."""
    for _ in range(40):
        result = docker("exec", container, "mongosh", "--quiet", "--eval", script, check=False)
        if result.returncode == 0:
            return result.stdout.strip()
        time.sleep(1.5)
    raise SystemExit(result.stderr or result.stdout)


def main() -> None:
    docker("compose", "-f", str(HERE / "docker-compose.yml"), "up", "-d")
    for container, name, extra in (("config", "cfg", "configsvr: true,"), ("shard1", "s1", ""), ("shard2", "s2", "")):
        evaluate(f"airroute-{container}", f"""
            try {{ rs.status() }} catch (e) {{
              if (e.codeName !== 'NotYetInitialized') throw e;
              rs.initiate({{ _id: '{name}', {extra} members: [{{ _id: 0, host: '{container}:27017' }}] }}) }}
            if (!db.hello().isWritablePrimary) throw new Error('élection en cours')""")
    evaluate("airroute-router", """
        const known = db.adminCommand({ listShards: 1 }).shards.map(s => s._id);
        if (!known.includes('s1')) sh.addShard('s1/shard1:27017');
        if (!known.includes('s2')) sh.addShard('s2/shard2:27017');
        const target = db.getSiblingDB('airroute_bi');
        if (!db.getSiblingDB('config').collections.findOne({ _id: 'airroute_bi.routes' }))
          sh.shardCollection('airroute_bi.routes', { source_id: 'hashed' });
        // La clé primaire _id n'est pas la clé de partitionnement : on repart d'une collection vide.
        target.routes.deleteMany({});""")
    print("Cluster prêt, import des routes…", flush=True)
    docker("exec", "airroute-router", "mongoimport", "--quiet", "--db", "airroute_bi", "--collection", "routes",
           "--file", "/import/routes.jsonl")
    print(docker("exec", "airroute-router", "mongosh", "--quiet", "--file", "/scripts/demo.js").stdout)


if __name__ == "__main__":
    main()
