"""Connexions partagées. Les paramètres viennent de .env (voir .env.example)."""
import os
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
DB_NAME = "airroute_bi"
load_dotenv(ROOT / ".env")


def mongo():
    from pymongo import MongoClient

    client = MongoClient(os.getenv("MONGO_URI", "mongodb://127.0.0.1:27017"), serverSelectionTimeoutMS=5000)
    client.admin.command("ping")
    return client, client[DB_NAME]


def neo():
    from neo4j import GraphDatabase

    password = os.getenv("NEO4J_PASSWORD")
    if not password:
        raise RuntimeError("Copier .env.example vers .env et définir NEO4J_PASSWORD.")
    driver = GraphDatabase.driver(
        os.getenv("NEO4J_URI", "bolt://127.0.0.1:7687"),
        auth=(os.getenv("NEO4J_USER", "neo4j"), password),
    )
    driver.verify_connectivity()
    return driver, os.getenv("NEO4J_DATABASE", "neo4j")
