"""One-time copy of expenses from the old SQLite file into Postgres.

Run from the project root:
    uv run --env-file .env python scripts/migrate_sqlite.py

Uses the owner login (DATABASE_ADMIN_URL). SQLite is opened read-only. Everything happens in
one transaction, so either every expense is copied or none are.
"""

import os
import sqlite3
from decimal import Decimal
from pathlib import Path

import psycopg

SQLITE_PATH = Path(__file__).resolve().parent.parent / "src" / "demo_servers" / "expenses.db"


def main() -> None:
    source = sqlite3.connect(f"{SQLITE_PATH.as_uri()}?mode=ro", uri=True)
    try:
        rows = source.execute(
            "SELECT id, date, amount, category, description FROM expenses ORDER BY id"
        ).fetchall()
    finally:
        source.close()
    if not rows:
        raise SystemExit("No expenses found in SQLite. Nothing to copy.")

    # str() first, so 12.34 becomes exactly 12.34 rather than its float approximation.
    rows = [(id_, date, Decimal(str(amount)), category, desc) for id_, date, amount, category, desc in rows]
    expected = (len(rows), sum(row[2] for row in rows))

    with psycopg.connect(os.environ["DATABASE_ADMIN_URL"], connect_timeout=20) as conn:
        # Block other writers until we finish, so the empty check stays true.
        conn.execute("LOCK TABLE expenses IN SHARE ROW EXCLUSIVE MODE")
        if conn.execute("SELECT EXISTS (SELECT 1 FROM expenses)").fetchone() == (True,):
            raise SystemExit("The Postgres table already has expenses. Nothing was copied.")

        with conn.cursor() as cur:
            cur.executemany(
                "INSERT INTO expenses (id, date, amount, category, description) VALUES (%s, %s, %s, %s, %s)",
                rows,
            )

        # Continue numbering after the highest copied ID, so new expenses don't reuse one.
        conn.execute(
            "SELECT setval(pg_get_serial_sequence('expenses', 'id'), (SELECT MAX(id) FROM expenses))"
        )

        copied = conn.execute("SELECT COUNT(*), SUM(amount) FROM expenses").fetchone()
        if copied != expected:
            raise SystemExit(f"Mismatch: expected {expected}, got {copied}. Nothing was copied.")

    print(f"Copied {expected[0]} expenses totalling {expected[1]}.")


if __name__ == "__main__":
    main()
