import os
import sqlite3
from datetime import datetime
from pathlib import Path

from fastmcp import FastMCP

#setup the server
mcp = FastMCP(name="ExpenseTracker")

# Database file lives next to this script by default. 
# On a remote host, point EXPENSES_DB_PATH at a persistent disk so data survives restarts/redeploys.
DB_PATH = Path(os.environ.get("EXPENSES_DB_PATH", Path(__file__).parent / "expenses.db"))
DB_PATH.parent.mkdir(parents=True, exist_ok=True)


def get_connection() -> sqlite3.Connection:
    """Open a connection to the SQLite database."""
    conn = sqlite3.connect(DB_PATH)
    # turns rows into dict like
    conn.row_factory = sqlite3.Row
    return conn


def init_db() -> None:
    """Create the expenses table if it doesn't exist yet."""
    with get_connection() as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS expenses (
                id          INTEGER PRIMARY KEY AUTOINCREMENT,
                date        TEXT NOT NULL,
                amount      REAL NOT NULL,
                category    TEXT NOT NULL,
                description TEXT
            )
            """
        )


init_db()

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
        cursor = conn.execute(
            "INSERT INTO expenses (date, amount, category, description) VALUES (?, ?, ?, ?)",
            (date, amount, category, description),
        )
        new_id = cursor.lastrowid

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
            SELECT id, date, amount, category, description
            FROM expenses
            WHERE date BETWEEN ? AND ?
            ORDER BY date, id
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
        conditions.append("date >= ?")
        params.append(start_date)
    if end_date:
        validate_date(end_date)
        conditions.append("date <= ?")
        params.append(end_date)
    if category:
        conditions.append("category = ?")
        params.append(category.strip().title())

    where_clause = f"WHERE {' AND '.join(conditions)}" if conditions else ""


    with get_connection() as conn:
        rows = conn.execute(
            f"""
            SELECT category,
                   ROUND(SUM(amount), 2) AS total,
                   COUNT(*)              AS count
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
