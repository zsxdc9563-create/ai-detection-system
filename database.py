import sqlite3
import os
from datetime import datetime

DB_PATH = os.path.join(os.path.dirname(__file__), "detections.db")


def get_conn():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    conn = get_conn()
    c = conn.cursor()
    c.execute("""
        CREATE TABLE IF NOT EXISTS detections (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            timestamp   TEXT    NOT NULL,
            label       TEXT    NOT NULL,
            confidence  REAL    NOT NULL,
            x1          REAL,
            y1          REAL,
            x2          REAL,
            y2          REAL,
            snapshot    TEXT
        )
    """)
    c.execute("""
        CREATE TABLE IF NOT EXISTS alert_config (
            id              INTEGER PRIMARY KEY AUTOINCREMENT,
            recipient       TEXT    NOT NULL,
            smtp_host       TEXT    NOT NULL DEFAULT 'smtp.gmail.com',
            smtp_port       INTEGER NOT NULL DEFAULT 587,
            smtp_user       TEXT    NOT NULL,
            smtp_password   TEXT    NOT NULL,
            watch_labels    TEXT    NOT NULL DEFAULT 'person',
            cooldown_sec    INTEGER NOT NULL DEFAULT 60,
            enabled         INTEGER NOT NULL DEFAULT 1
        )
    """)
    conn.commit()
    conn.close()


# ── detections ────────────────────────────────────────────────────────────────

def insert_detection(label: str, confidence: float,
                     x1: float, y1: float, x2: float, y2: float,
                     snapshot: str | None = None) -> int:
    ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    conn = get_conn()
    c = conn.cursor()
    c.execute(
        "INSERT INTO detections (timestamp, label, confidence, x1, y1, x2, y2, snapshot) "
        "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
        (ts, label, confidence, x1, y1, x2, y2, snapshot)
    )
    conn.commit()
    row_id = c.lastrowid
    conn.close()
    return row_id


def get_detections(limit: int = 100, label: str | None = None) -> list[dict]:
    conn = get_conn()
    c = conn.cursor()
    if label:
        c.execute(
            "SELECT * FROM detections WHERE label = ? ORDER BY id DESC LIMIT ?",
            (label, limit)
        )
    else:
        c.execute("SELECT * FROM detections ORDER BY id DESC LIMIT ?", (limit,))
    rows = [dict(r) for r in c.fetchall()]
    conn.close()
    return rows


def get_stats() -> dict:
    conn = get_conn()
    c = conn.cursor()
    c.execute("SELECT label, COUNT(*) as cnt FROM detections GROUP BY label ORDER BY cnt DESC")
    stats = {row["label"]: row["cnt"] for row in c.fetchall()}
    c.execute("SELECT COUNT(*) as total FROM detections")
    total = c.fetchone()["total"]
    conn.close()
    return {"total": total, "by_label": stats}


def clear_detections():
    conn = get_conn()
    conn.execute("DELETE FROM detections")
    conn.commit()
    conn.close()


# ── alert_config ──────────────────────────────────────────────────────────────

def get_alert_config() -> dict | None:
    conn = get_conn()
    c = conn.cursor()
    c.execute("SELECT * FROM alert_config ORDER BY id DESC LIMIT 1")
    row = c.fetchone()
    conn.close()
    return dict(row) if row else None


def upsert_alert_config(recipient: str, smtp_host: str, smtp_port: int,
                        smtp_user: str, smtp_password: str,
                        watch_labels: str, cooldown_sec: int,
                        enabled: int = 1):
    conn = get_conn()
    c = conn.cursor()
    c.execute("SELECT id FROM alert_config LIMIT 1")
    row = c.fetchone()
    if row:
        c.execute(
            "UPDATE alert_config SET recipient=?, smtp_host=?, smtp_port=?, "
            "smtp_user=?, smtp_password=?, watch_labels=?, cooldown_sec=?, enabled=? "
            "WHERE id=?",
            (recipient, smtp_host, smtp_port, smtp_user, smtp_password,
             watch_labels, cooldown_sec, enabled, row["id"])
        )
    else:
        c.execute(
            "INSERT INTO alert_config "
            "(recipient, smtp_host, smtp_port, smtp_user, smtp_password, watch_labels, cooldown_sec, enabled) "
            "VALUES (?,?,?,?,?,?,?,?)",
            (recipient, smtp_host, smtp_port, smtp_user, smtp_password,
             watch_labels, cooldown_sec, enabled)
        )
    conn.commit()
    conn.close()