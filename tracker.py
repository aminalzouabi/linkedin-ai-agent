"""
Application Tracker Module
Stores applied and evaluated jobs in a local SQLite database to prevent duplicate applications.
"""

import sqlite3
from datetime import datetime
from pathlib import Path
from typing import Optional, Dict, Any, List

class ApplicationTracker:
    def __init__(self, db_path: Optional[str] = None):
        if db_path is None:
            db_path = str(Path(__file__).parent / "jobs_tracker.db")
        self.db_path = db_path
        self._init_db()

    def _get_connection(self):
        return sqlite3.connect(self.db_path)

    def _init_db(self):
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS jobs (
                    job_id TEXT PRIMARY KEY,
                    title TEXT NOT NULL,
                    company TEXT NOT NULL,
                    location TEXT,
                    url TEXT,
                    match_score INTEGER,
                    status TEXT NOT NULL,
                    notes TEXT,
                    applied_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """)
            conn.commit()

    def is_processed(self, job_id: str) -> bool:
        """Returns True if the job has already been evaluated or applied to."""
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT 1 FROM jobs WHERE job_id = ?", (str(job_id),))
            return cursor.fetchone() is not None

    def record_job(
        self,
        job_id: str,
        title: str,
        company: str,
        location: str = "",
        url: str = "",
        match_score: int = 0,
        status: str = "APPLIED",
        notes: str = ""
    ):
        """Records or updates a job application status."""
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                INSERT INTO jobs (job_id, title, company, location, url, match_score, status, notes, applied_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(job_id) DO UPDATE SET
                    status=excluded.status,
                    match_score=excluded.match_score,
                    notes=excluded.notes,
                    applied_at=excluded.applied_at
            """, (str(job_id), title, company, location, url, int(match_score), status, notes, datetime.now().isoformat()))
            conn.commit()

    def get_stats(self) -> Dict[str, int]:
        """Returns statistics of all processed jobs."""
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT status, COUNT(*) FROM jobs GROUP BY status")
            stats = dict(cursor.fetchall())
            cursor.execute("SELECT COUNT(*) FROM jobs")
            stats["TOTAL"] = cursor.fetchone()[0]
            return stats

    def get_recent(self, limit: int = 15) -> List[Dict[str, Any]]:
        """Returns recent jobs processed."""
        with self._get_connection() as conn:
            conn.row_factory = sqlite3.Row
            cursor = conn.cursor()
            cursor.execute("""
                SELECT job_id, title, company, match_score, status, notes, applied_at
                FROM jobs ORDER BY applied_at DESC LIMIT ?
            """, (limit,))
            return [dict(row) for row in cursor.fetchall()]

if __name__ == "__main__":
    tracker = ApplicationTracker()
    tracker.record_job("test-101", "AI Intern", "Example Corp", "Abu Dhabi", "https://linkedin.com", 85, "APPLIED", "Strong CV match")
    print("Database initialized successfully.")
    print("Stats:", tracker.get_stats())
