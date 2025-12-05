import os
import psycopg2
import psycopg2.extras
import asyncio
from dotenv import load_dotenv

load_dotenv()
DATABASE_URL = os.getenv("DATABASE_URL")

if not DATABASE_URL:
    raise RuntimeError("DATABASE_URL not set in environment (.env)")

def _get_conn():
    # psycopg2 will parse DATABASE_URL format
    return psycopg2.connect(DATABASE_URL)

def init_db():
    """
    Create the expenses table if it doesn't exist.
    Run this once at startup.
    """
    conn = _get_conn()
    cur = conn.cursor()
    cur.execute("""
    CREATE TABLE IF NOT EXISTS expenses (
        id SERIAL PRIMARY KEY,
        category TEXT NOT NULL,
        amount NUMERIC NOT NULL,
        expense_date DATE NOT NULL,
        created_at TIMESTAMP WITH TIME ZONE DEFAULT now()
    );
    """)
    conn.commit()
    cur.close()
    conn.close()

# --- synchronous helpers (run in executor) ---
def _add_expense_sync(category: str, amount: float, expense_date: str):
    conn = _get_conn()
    cur = conn.cursor()
    cur.execute(
        "INSERT INTO expenses (category, amount, expense_date) VALUES (%s, %s, %s)",
        (category, amount, expense_date)
    )
    conn.commit()
    cur.close()
    conn.close()

def _get_today_expenses_sync(expense_date: str):
    conn = _get_conn()
    cur = conn.cursor(cursor_factory=psycopg2.extras.DictCursor)
    cur.execute(
        "SELECT category, amount, created_at FROM expenses WHERE expense_date = %s ORDER BY created_at ASC",
        (expense_date,)
    )
    rows = cur.fetchall()
    cur.close()
    conn.close()
    return rows

def _get_summary_sync():
    conn = _get_conn()
    cur = conn.cursor()
    cur.execute("""
        SELECT category, SUM(amount) as total
        FROM expenses
        GROUP BY category
        ORDER BY total DESC
    """)
    rows = cur.fetchall()
    cur.close()
    conn.close()
    return rows

# --- async wrappers used by bot ---
async def add_expense(category: str, amount: float, expense_date: str):
    loop = asyncio.get_running_loop()
    await loop.run_in_executor(None, _add_expense_sync, category, amount, expense_date)

async def get_today_expenses(expense_date: str):
    loop = asyncio.get_running_loop()
    rows = await loop.run_in_executor(None, _get_today_expenses_sync, expense_date)
    return rows

async def get_summary():
    loop = asyncio.get_running_loop()
    rows = await loop.run_in_executor(None, _get_summary_sync)
    return rows
