"""Connexion PostgreSQL du pipeline."""

import os

import psycopg
from psycopg.rows import dict_row


def connexion():
    return psycopg.connect(
        host=os.getenv("POSTGRES_HOST", "db"),
        port=os.getenv("POSTGRES_PORT", "5432"),
        dbname=os.environ["POSTGRES_DB"],
        user=os.environ["POSTGRES_USER"],
        password=os.environ["POSTGRES_PASSWORD"],
        connect_timeout=10,
        row_factory=dict_row,
    )
