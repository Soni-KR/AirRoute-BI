"""Shared database configuration. Password is passed via environment variable."""
import os
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
DB_NAME="airroute_bi"
def mongo():
    from pymongo import MongoClient
    client=MongoClient(os.getenv("MONGO_URI","mongodb://127.0.0.1:27017"),serverSelectionTimeoutMS=5000)
    client.admin.command("ping")
    return client,client[DB_NAME]

def neo():
    from neo4j import GraphDatabase
    pwd=os.getenv("NEO4J_PASSWORD")
    if not pwd: raise RuntimeError("Définir NEO4J_PASSWORD avant de démarrer.")
    driver=GraphDatabase.driver(os.getenv("NEO4J_URI","bolt://localhost:7687"),
                                auth=(os.getenv("NEO4J_USER","neo4j"),pwd))
    driver.verify_connectivity()
    return driver,os.getenv("NEO4J_DATABASE","neo4j")
