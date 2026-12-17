"""PostgreSQL connection helper.

Connection settings are read from the environment (or the ".env" file in the
project root). No password is stored in the code.
"""

import os
from pathlib import Path

import psycopg
from dotenv import load_dotenv
from psycopg.rows import dict_row

PROJECT_ROOT = Path(__file__).resolve().parents[2]
load_dotenv(PROJECT_ROOT / ".env")


def get_connection():
    """Open a new connection. Rows are returned as dictionaries."""
    password = os.getenv("DB_PASSWORD")
    if not password:
        raise RuntimeError(
            "DB_PASSWORD is not set. Copy .env.example to .env and fill in "
            "the database settings."
        )

    return psycopg.connect(
        host=os.getenv("DB_HOST", "localhost"),
        port=int(os.getenv("DB_PORT", "5434")),
        dbname=os.getenv("DB_NAME", "iam_audit_db"),
        user=os.getenv("DB_USER", "audit_user"),
        password=password,
        row_factory=dict_row,
    )
