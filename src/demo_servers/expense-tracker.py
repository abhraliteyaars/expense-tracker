
#this code exists to migrate whatever data we have created in our local db to neon db
import os
from datetime import datetime

import psycopg
from fastmcp import FastMCP
from psycopg.rows import DictRow, dict_row

#setup the server
mcp = FastMCP(name="ExpenseTracker")


def get_connection() -> psycopg.Connection[DictRow]:
    """Open a connection to the hosted Postgres database.

    The table is created once by db/schema.sql, not by this server.
    Used as `with get_connection() as conn:`, it commits on success, rolls back on error, then closes.
    """
    # Read here rather than at import, so the file can be imported without a database configured.
    database_url = os.environ.get("DATABASE_URL")
    if not database_url:
        raise RuntimeError("DATABASE_URL is not set. Add it to the server's environment variables.")
    # dict_row turns each row into a dict
    return psycopg.Connection[DictRow].connect(database_url, row_factory=dict_row, connect_timeout=20)


def validate_date(date_str: str) -> str:
    """Make sure a date is in YYYY-MM-DD format; raise an error if not."""
    try:
        datetime.strptime(date_str, "%Y-%m-%d")
    except ValueError:
        raise ValueError(f"Invalid date '{date_str}'. Use YYYY-MM-DD, e.g. 2026-12-11.")
    return date_str


@mcp.tool
def add_expense(date: str, amount: float, category: str, description: str = "") -> dict:
    """Add a new expense.

    Args:
        date: Date of the expense in YYYY-MM-DD format.
        amount: Amount spent (must be greater than 0).
        category: Category such as Food, Travel, Rent, Shopping.
        description: Optional note about the expense.
    """
    validate_date(date)
    if amount <= 0:
        raise ValueError("Amount must be greater than 0.")

    category = category.strip().title()

    with get_connection() as conn:
        row = conn.execute(
            "INSERT INTO expenses (date, amount, category, description) VALUES (%s, %s, %s, %s) RETURNING id",
            (date, amount, category, description),
        ).fetchone()
        assert row is not None  # RETURNING always gives back the inserted row
        new_id = row["id"]

    return {
        "id": new_id,
        "message": f"Added {amount:.2f} for {category} on {date}.",
    }
@mcp.tool
def list_expenses(start_date: str, end_date: str) -> list[dict]:
    """List all expenses between two dates (inclusive), oldest first.

    Args:
        start_date: Start of the range in YYYY-MM-DD format.
        end_date: End of the range in YYYY-MM-DD format.
    """
    validate_date(start_date)
    validate_date(end_date)
    if start_date > end_date:
        raise ValueError("start_date must be on or before end_date.")

    with get_connection() as conn:
        rows = conn.execute(
            """
            SELECT id, date::text AS date, amount::float8 AS amount, category, description
            FROM expenses
            WHERE date BETWEEN %s AND %s
            ORDER BY expenses.date, id
            """,
            (start_date, end_date),
        ).fetchall()

    return [dict(row) for row in rows]

@mcp.tool
def summarize_by_category(start_date: str | None = None, end_date: str | None = None,category: str | None = None,) -> dict:
    """Summarize spending by category, highest total first.

    All filters are optional. Leave them all out to summarize every expense.

    Args:
        start_date: Optional start of the range in YYYY-MM-DD format.
        end_date: Optional end of the range in YYYY-MM-DD format.
        category: Optional category to summarize, e.g. Food. Leave out for all categories.
    """
    conditions = []
    params = []
    if start_date:
        validate_date(start_date)
        conditions.append("date >= %s")
        params.append(start_date)
    if end_date:
        validate_date(end_date)
        conditions.append("date <= %s")
        params.append(end_date)
    if category:
        conditions.append("category = %s")
        params.append(category.strip().title())

    where_clause = f"WHERE {' AND '.join(conditions)}" if conditions else ""


    with get_connection() as conn:
        rows = conn.execute(
            f"""
            SELECT category,
                   SUM(amount)::float8 AS total,
                   COUNT(*)            AS count
            FROM expenses
            {where_clause}
            GROUP BY category
            ORDER BY total DESC
            """,
            params,
        ).fetchall()

    categories = [dict(row) for row in rows]
    grand_total = round(sum(c["total"] for c in categories), 2)

    return {"categories": categories, "grand_total": grand_total}

if __name__ == "__main__":
    # Serve over Streamable HTTP so remote clients can connect at http://<host>:<port>/mcp
    # HOST=0.0.0.0 accepts connections from other machines; PORT is set by most hosting platforms.
    mcp.run(
        transport="http",
        host=os.environ.get("HOST", "0.0.0.0"),
        port=int(os.environ.get("PORT", "8000")),
        path="/mcp",
    )
