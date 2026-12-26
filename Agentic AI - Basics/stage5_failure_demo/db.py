"""SQLite persistence for the Stage 5 failure demo.

Two databases are kept separate on purpose:
  * business.db    - orders, returns, pickups, approvals, notifications
  * checkpoints.db - conversation/session state and demo counters
"""

import os
import sqlite3

BASE_DIR = os.path.dirname(__file__)
BUSINESS_DB_PATH = os.getenv("STAGE5_BUSINESS_DB", os.path.join(BASE_DIR, "business.db"))
CHECKPOINT_DB_PATH = os.getenv("STAGE5_CHECKPOINT_DB", os.path.join(BASE_DIR, "checkpoints.db"))


def connect_business():
    conn = sqlite3.connect(BUSINESS_DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def connect_checkpoints():
    conn = sqlite3.connect(CHECKPOINT_DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    with connect_business() as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS orders (
                order_id TEXT PRIMARY KEY,
                product TEXT NOT NULL,
                amount REAL NOT NULL,
                delivered_days_ago INTEGER NOT NULL,
                status TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS return_requests (
                return_id TEXT PRIMARY KEY,
                order_id TEXT NOT NULL UNIQUE,
                reason TEXT,
                status TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS pickups (
                pickup_id TEXT PRIMARY KEY,
                return_id TEXT NOT NULL UNIQUE,
                status TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS approvals (
                approval_id TEXT PRIMARY KEY,
                return_id TEXT NOT NULL UNIQUE,
                amount REAL NOT NULL,
                status TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS notifications (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                customer_id TEXT,
                message TEXT
            );
            """
        )
        conn.execute(
            "INSERT OR IGNORE INTO orders VALUES (?, ?, ?, ?, ?)",
            ("ORD-101", "Lenovo Laptop", 75000, 1, "DELIVERED"),
        )
    with connect_checkpoints() as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS sessions (
                session_id TEXT PRIMARY KEY,
                messages TEXT NOT NULL,
                status TEXT NOT NULL,
                updated_at TEXT DEFAULT CURRENT_TIMESTAMP
            );
            CREATE TABLE IF NOT EXISTS counters (
                name TEXT PRIMARY KEY,
                value INTEGER NOT NULL
            );
            """
        )


# --- business records -------------------------------------------------------

def get_order(order_id):
    with connect_business() as conn:
        row = conn.execute("SELECT * FROM orders WHERE order_id = ?", (order_id,)).fetchone()
        return dict(row) if row else None


def get_return_by_order(order_id):
    with connect_business() as conn:
        row = conn.execute(
            "SELECT * FROM return_requests WHERE order_id = ?", (order_id,)
        ).fetchone()
        return dict(row) if row else None


def create_return(order_id, reason):
    """Idempotent: returns the existing return request if one already exists."""
    existing = get_return_by_order(order_id)
    if existing:
        return existing
    with connect_business() as conn:
        row = conn.execute("SELECT COUNT(*) AS n FROM return_requests").fetchone()
        return_id = f"RET-{501 + row['n']}"
        conn.execute(
            "INSERT INTO return_requests VALUES (?, ?, ?, ?)",
            (return_id, order_id, reason, "CREATED"),
        )
    return {"return_id": return_id, "order_id": order_id, "reason": reason, "status": "CREATED"}


def get_pickup_by_return(return_id):
    with connect_business() as conn:
        row = conn.execute("SELECT * FROM pickups WHERE return_id = ?", (return_id,)).fetchone()
        return dict(row) if row else None


def create_pickup(return_id):
    """Idempotent: returns the existing pickup if one is already scheduled."""
    existing = get_pickup_by_return(return_id)
    if existing:
        return existing
    with connect_business() as conn:
        row = conn.execute("SELECT COUNT(*) AS n FROM pickups").fetchone()
        pickup_id = f"PICK-{901 + row['n']}"
        conn.execute(
            "INSERT INTO pickups VALUES (?, ?, ?)", (pickup_id, return_id, "SCHEDULED")
        )
    return {"pickup_id": pickup_id, "return_id": return_id, "status": "SCHEDULED"}


def get_approval_by_return(return_id):
    with connect_business() as conn:
        row = conn.execute(
            "SELECT * FROM approvals WHERE return_id = ?", (return_id,)
        ).fetchone()
        return dict(row) if row else None


def create_approval(return_id, amount):
    """Idempotent: returns the existing approval request if one already exists."""
    existing = get_approval_by_return(return_id)
    if existing:
        return existing
    approval_id = f"APR-{return_id}"
    with connect_business() as conn:
        conn.execute(
            "INSERT INTO approvals VALUES (?, ?, ?, ?)",
            (approval_id, return_id, amount, "PENDING"),
        )
    return {"approval_id": approval_id, "return_id": return_id, "amount": amount, "status": "PENDING"}


def approve(approval_id):
    with connect_business() as conn:
        cur = conn.execute(
            "UPDATE approvals SET status = 'APPROVED' WHERE approval_id = ?", (approval_id,)
        )
        if cur.rowcount == 0:
            return None
        row = conn.execute(
            "SELECT * FROM approvals WHERE approval_id = ?", (approval_id,)
        ).fetchone()
        return dict(row)


def reject(approval_id):
    with connect_business() as conn:
        cur = conn.execute(
            "UPDATE approvals SET status = 'REJECTED' WHERE approval_id = ?", (approval_id,)
        )
        if cur.rowcount == 0:
            return None
        row = conn.execute(
            "SELECT * FROM approvals WHERE approval_id = ?", (approval_id,)
        ).fetchone()
        return dict(row)


def list_all_approvals():
    with connect_business() as conn:
        rows = conn.execute(
            """
            SELECT a.approval_id, a.return_id, a.amount, a.status, r.order_id
            FROM approvals a
            JOIN return_requests r ON r.return_id = a.return_id
            ORDER BY a.approval_id
            """
        ).fetchall()
        return [dict(r) for r in rows]


def list_pending_approvals():
    with connect_business() as conn:
        rows = conn.execute(
            """
            SELECT a.approval_id, a.return_id, a.amount, a.status, r.order_id
            FROM approvals a
            JOIN return_requests r ON r.return_id = a.return_id
            WHERE a.status = 'PENDING'
            """
        ).fetchall()
        return [dict(r) for r in rows]


def add_notification(customer_id, message):
    with connect_business() as conn:
        conn.execute(
            "INSERT INTO notifications (customer_id, message) VALUES (?, ?)",
            (customer_id, message),
        )
    return {"status": "SENT"}


# --- session / workflow state ----------------------------------------------

def get_session(session_id):
    with connect_checkpoints() as conn:
        row = conn.execute(
            "SELECT * FROM sessions WHERE session_id = ?", (session_id,)
        ).fetchone()
        return dict(row) if row else None


def create_session(session_id, messages_json):
    with connect_checkpoints() as conn:
        conn.execute(
            "INSERT OR IGNORE INTO sessions (session_id, messages, status) VALUES (?, ?, ?)",
            (session_id, messages_json, "RUNNING"),
        )


def save_session(session_id, messages_json, status):
    with connect_checkpoints() as conn:
        conn.execute(
            "UPDATE sessions SET messages = ?, status = ?, updated_at = CURRENT_TIMESTAMP "
            "WHERE session_id = ?",
            (messages_json, status, session_id),
        )


# --- demo helpers -----------------------------------------------------------

def bump_counter(name):
    """Increment a counter and return the new value (used to simulate one-off failures)."""
    with connect_checkpoints() as conn:
        conn.execute(
            "INSERT INTO counters (name, value) VALUES (?, 1) "
            "ON CONFLICT(name) DO UPDATE SET value = value + 1",
            (name,),
        )
        row = conn.execute("SELECT value FROM counters WHERE name = ?", (name,)).fetchone()
        return row["value"]


def dump_state():
    with connect_business() as conn:
        business = {
            table: [dict(r) for r in conn.execute(f"SELECT * FROM {table}").fetchall()]
            for table in ("orders", "return_requests", "pickups", "approvals", "notifications")
        }
    with connect_checkpoints() as conn:
        checkpoints = {
            table: [dict(r) for r in conn.execute(f"SELECT * FROM {table}").fetchall()]
            for table in ("sessions", "counters")
        }
    return {"business": business, "checkpoints": checkpoints}


def reset_db():
    """Wipe both databases and re-seed the demo order."""
    with connect_business() as conn:
        conn.executescript(
            """
            DELETE FROM return_requests;
            DELETE FROM pickups;
            DELETE FROM approvals;
            DELETE FROM notifications;
            DELETE FROM orders;
            """
        )
    with connect_checkpoints() as conn:
        conn.executescript(
            """
            DELETE FROM sessions;
            DELETE FROM counters;
            """
        )
    init_db()
    return {"status": "reset"}
