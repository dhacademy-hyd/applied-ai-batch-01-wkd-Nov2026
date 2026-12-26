"""SQLite persistence for the Stage 9 multi-agent demo.

Two databases are kept separate on purpose:
  * business.db    - orders, returns, pickups, approvals, refunds, fraud flags
  * checkpoints.db - LangGraph state and execution progress
"""

import os
import sqlite3

BASE_DIR = os.path.dirname(__file__)
BUSINESS_DB_PATH = os.getenv("STAGE9_BUSINESS_DB", os.path.join(BASE_DIR, "business.db"))
CHECKPOINT_DB_PATH = os.getenv("STAGE9_CHECKPOINT_DB", os.path.join(BASE_DIR, "checkpoints.db"))


def connect_business():
    conn = sqlite3.connect(BUSINESS_DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_business_db():
    with connect_business() as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS orders (
                order_id TEXT PRIMARY KEY,
                customer_id TEXT NOT NULL,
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
            CREATE TABLE IF NOT EXISTS refunds (
                idempotency_key TEXT PRIMARY KEY,
                return_id TEXT NOT NULL,
                amount REAL NOT NULL,
                status TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS fraud_flags (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                order_id TEXT NOT NULL,
                risk_level TEXT NOT NULL,
                reason TEXT
            );
            CREATE TABLE IF NOT EXISTS notifications (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                customer_id TEXT,
                message TEXT
            );
            """
        )
        conn.execute(
            "INSERT OR IGNORE INTO orders VALUES (?, ?, ?, ?, ?, ?)",
            ("ORD-101", "CUST-1001", "Lenovo Laptop", 75000, 1, "DELIVERED"),
        )
        conn.execute(
            "INSERT OR IGNORE INTO orders VALUES (?, ?, ?, ?, ?, ?)",
            ("ORD-102", "CUST-1002", "Wireless Mouse", 1500, 3, "DELIVERED"),
        )


def get_order(order_id):
    with connect_business() as conn:
        row = conn.execute("SELECT * FROM orders WHERE order_id = ?", (order_id,)).fetchone()
        return dict(row) if row else None


def create_return(order_id, reason="Damaged product"):
    with connect_business() as conn:
        existing = conn.execute(
            "SELECT * FROM return_requests WHERE order_id = ?", (order_id,)
        ).fetchone()
        if existing:
            return dict(existing)
        row = conn.execute("SELECT COUNT(*) AS n FROM return_requests").fetchone()
        return_id = f"RET-{501 + row['n']}"
        conn.execute(
            "INSERT INTO return_requests VALUES (?, ?, ?, ?)",
            (return_id, order_id, reason, "CREATED"),
        )
        return {"return_id": return_id, "order_id": order_id, "reason": reason, "status": "CREATED"}


def create_pickup(return_id):
    with connect_business() as conn:
        existing = conn.execute(
            "SELECT * FROM pickups WHERE return_id = ?", (return_id,)
        ).fetchone()
        if existing:
            return dict(existing)
        row = conn.execute("SELECT COUNT(*) AS n FROM pickups").fetchone()
        pickup_id = f"PICK-{901 + row['n']}"
        conn.execute(
            "INSERT INTO pickups VALUES (?, ?, ?)", (pickup_id, return_id, "SCHEDULED")
        )
        return {"pickup_id": pickup_id, "return_id": return_id, "status": "SCHEDULED"}


def create_approval(return_id, amount):
    with connect_business() as conn:
        existing = conn.execute(
            "SELECT * FROM approvals WHERE return_id = ?", (return_id,)
        ).fetchone()
        if existing:
            return dict(existing)
        approval_id = f"APR-{return_id}"
        conn.execute(
            "INSERT INTO approvals VALUES (?, ?, ?, ?)",
            (approval_id, return_id, amount, "PENDING"),
        )
        return {"approval_id": approval_id, "return_id": return_id, "amount": amount, "status": "PENDING"}


def process_refund(return_id, amount):
    """Idempotent refund: the same idempotency key never refunds twice."""
    key = f"refund-{return_id}"
    with connect_business() as conn:
        existing = conn.execute(
            "SELECT * FROM refunds WHERE idempotency_key = ?", (key,)
        ).fetchone()
        if existing:
            return dict(existing)
        conn.execute(
            "INSERT INTO refunds VALUES (?, ?, ?, ?)",
            (key, return_id, amount, "REFUNDED"),
        )
        return {"idempotency_key": key, "return_id": return_id, "amount": amount, "status": "REFUNDED"}


def add_fraud_flag(order_id, risk_level, reason):
    with connect_business() as conn:
        conn.execute(
            "INSERT INTO fraud_flags (order_id, risk_level, reason) VALUES (?, ?, ?)",
            (order_id, risk_level, reason),
        )
    return {"order_id": order_id, "risk_level": risk_level, "reason": reason}


def add_notification(customer_id, message):
    with connect_business() as conn:
        conn.execute(
            "INSERT INTO notifications (customer_id, message) VALUES (?, ?)",
            (customer_id, message),
        )
    return {"status": "SENT"}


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


def dump_business():
    with connect_business() as conn:
        return {
            table: [dict(r) for r in conn.execute(f"SELECT * FROM {table}").fetchall()]
            for table in (
                "orders",
                "return_requests",
                "pickups",
                "approvals",
                "refunds",
                "fraud_flags",
                "notifications",
            )
        }


def reset_db():
    """Wipe business.db and re-seed the demo orders."""
    with connect_business() as conn:
        conn.executescript(
            """
            DELETE FROM return_requests;
            DELETE FROM pickups;
            DELETE FROM approvals;
            DELETE FROM refunds;
            DELETE FROM fraud_flags;
            DELETE FROM notifications;
            DELETE FROM orders;
            """
        )
    init_business_db()
    return {"status": "reset"}
