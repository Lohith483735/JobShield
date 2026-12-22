
import sqlite3
import json
from pathlib import Path
from contextlib import closing


DB_PATH = (
    Path(__file__).resolve().parent /
    "jobshield.db"
)


def initialize_database(db_path=DB_PATH):

    with closing(sqlite3.connect(db_path)) as conn:

        conn.execute("""

        CREATE TABLE IF NOT EXISTS analysis_history (

            id INTEGER PRIMARY KEY AUTOINCREMENT,

            scan_type TEXT NOT NULL,

            ml_score REAL,

            hybrid_score REAL NOT NULL,

            risk_level TEXT NOT NULL,

            warnings TEXT NOT NULL,

            created_at TEXT DEFAULT CURRENT_TIMESTAMP

        )

        """)

        conn.commit()


def save_analysis(scan_type, result, db_path=DB_PATH):

    initialize_database(db_path)

    with closing(sqlite3.connect(db_path)) as conn:

        cursor = conn.execute("""

        INSERT INTO analysis_history (

            scan_type,
            ml_score,
            hybrid_score,
            risk_level,
            warnings

        )

        VALUES (?, ?, ?, ?, ?)

        """, (

            scan_type,

            result["ml_score"],

            result["hybrid_score"],

            result["risk_level"],

            json.dumps([
                item["message"]
                for item in result["warnings"]
            ])

        ))

        conn.commit()

        return cursor.lastrowid


def get_history(db_path=DB_PATH):

    initialize_database(db_path)

    with closing(sqlite3.connect(db_path)) as conn:

        cursor = conn.execute("""

        SELECT *

        FROM analysis_history

        ORDER BY id DESC

        """)

        return cursor.fetchall()


def clear_history(db_path=DB_PATH):

    initialize_database(db_path)

    with closing(sqlite3.connect(db_path)) as conn:

        conn.execute(
            "DELETE FROM analysis_history"
        )

        conn.commit()
