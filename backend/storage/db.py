"""SQLite persistence layer for YatraIQ 5.0 (local mode)."""
from __future__ import annotations

import json
import secrets
import sqlite3
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Optional

from backend.config import settings
from backend.fixtures.demos import get_all_demos
from backend.schemas.models import Journey, Observation


class LocalDatabase:
    def __init__(self, db_path: str | None = None) -> None:
        self.db_path = db_path or settings.database_path
        Path(self.db_path).parent.mkdir(parents=True, exist_ok=True)
        self._init_schema()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_schema(self) -> None:
        with self._connect() as conn:
            conn.executescript("""
                CREATE TABLE IF NOT EXISTS journeys (
                    id TEXT PRIMARY KEY,
                    demo_key TEXT,
                    payload TEXT NOT NULL,
                    revision INTEGER NOT NULL DEFAULT 1,
                    updated_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS observations (
                    id TEXT PRIMARY KEY,
                    journey_id TEXT NOT NULL,
                    payload TEXT NOT NULL,
                    observed_at TEXT NOT NULL,
                    FOREIGN KEY (journey_id) REFERENCES journeys(id) ON DELETE CASCADE
                );
                CREATE TABLE IF NOT EXISTS decisions (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    journey_id TEXT NOT NULL,
                    revision INTEGER NOT NULL,
                    summary TEXT NOT NULL,
                    payload TEXT NOT NULL,
                    created_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS alerts (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    dedup_key TEXT UNIQUE NOT NULL,
                    journey_id TEXT NOT NULL,
                    revision INTEGER NOT NULL,
                    severity TEXT NOT NULL,
                    kind TEXT NOT NULL,
                    title TEXT NOT NULL,
                    message TEXT NOT NULL,
                    acknowledged INTEGER NOT NULL DEFAULT 0,
                    created_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS approvals (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    journey_id TEXT NOT NULL,
                    candidate_id TEXT NOT NULL,
                    revision INTEGER NOT NULL,
                    notes TEXT,
                    created_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS itineraries (
                    id TEXT PRIMARY KEY,
                    title TEXT NOT NULL,
                    destination TEXT NOT NULL,
                    payload TEXT NOT NULL,
                    created_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS saved_destinations (
                    id TEXT PRIMARY KEY,
                    name TEXT NOT NULL,
                    country TEXT NOT NULL,
                    payload TEXT NOT NULL,
                    saved_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS profile (
                    id INTEGER PRIMARY KEY CHECK (id = 1),
                    payload TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS share_links (
                    token TEXT PRIMARY KEY,
                    journey_id TEXT NOT NULL,
                    expires_at TEXT NOT NULL,
                    revoked INTEGER NOT NULL DEFAULT 0,
                    created_at TEXT NOT NULL
                );
            """)
            # Ensure default profile exists
            row = conn.execute("SELECT id FROM profile WHERE id = 1").fetchone()
            if row is None:
                default_profile = {
                    "display_name": "Demo Traveler",
                    "preferred_language": "en",
                    "preferred_currency": "INR",
                    "default_budget": 15000,
                    "step_free_required": False,
                    "limited_mobility": False,
                    "heavy_luggage": True,
                    "traveling_with_children": False,
                }
                conn.execute(
                    "INSERT INTO profile (id, payload, updated_at) VALUES (1, ?, ?)",
                    (json.dumps(default_profile), datetime.now(timezone.utc).isoformat()),
                )

    def seed_demos_if_empty(self) -> None:
        with self._connect() as conn:
            count = conn.execute("SELECT COUNT(*) AS c FROM journeys").fetchone()["c"]
        if count == 0:
            self.reset_demos()

    def reset_demos(self) -> list[str]:
        now = datetime.now(timezone.utc).isoformat()
        ids: list[str] = []
        with self._connect() as conn:
            for journey, obs_list in get_all_demos():
                conn.execute("DELETE FROM observations WHERE journey_id = ?", (journey.id,))
                conn.execute("DELETE FROM decisions WHERE journey_id = ?", (journey.id,))
                conn.execute("DELETE FROM alerts WHERE journey_id = ?", (journey.id,))
                conn.execute("DELETE FROM approvals WHERE journey_id = ?", (journey.id,))
                journey.created_at = datetime.now(timezone.utc)
                journey.updated_at = datetime.now(timezone.utc)
                conn.execute(
                    "INSERT OR REPLACE INTO journeys (id, demo_key, payload, revision, updated_at) VALUES (?, ?, ?, ?, ?)",
                    (journey.id, journey.demo_key, journey.model_dump_json(), journey.revision, now),
                )
                for obs in obs_list:
                    conn.execute(
                        "INSERT OR REPLACE INTO observations (id, journey_id, payload, observed_at) VALUES (?, ?, ?, ?)",
                        (obs.id, journey.id, obs.model_dump_json(), obs.observed_at.isoformat()),
                    )
                ids.append(journey.id)
        return ids

    def list_journeys(self) -> list[Journey]:
        with self._connect() as conn:
            rows = conn.execute("SELECT payload FROM journeys ORDER BY updated_at DESC").fetchall()
        return [Journey.model_validate_json(r["payload"]) for r in rows]

    def get_journey(self, journey_id: str) -> Optional[Journey]:
        with self._connect() as conn:
            row = conn.execute("SELECT payload FROM journeys WHERE id = ?", (journey_id,)).fetchone()
        return Journey.model_validate_json(row["payload"]) if row else None

    def save_journey(self, journey: Journey) -> Journey:
        now = datetime.now(timezone.utc)
        journey.updated_at = now
        if journey.created_at is None:
            journey.created_at = now
        with self._connect() as conn:
            conn.execute(
                "INSERT OR REPLACE INTO journeys (id, demo_key, payload, revision, updated_at) VALUES (?, ?, ?, ?, ?)",
                (journey.id, journey.demo_key, journey.model_dump_json(), journey.revision, now.isoformat()),
            )
        return journey

    def add_observation(self, obs: Observation) -> None:
        with self._connect() as conn:
            conn.execute(
                "INSERT OR REPLACE INTO observations (id, journey_id, payload, observed_at) VALUES (?, ?, ?, ?)",
                (obs.id, obs.journey_id, obs.model_dump_json(), obs.observed_at.isoformat()),
            )

    def get_observations(self, journey_id: str) -> list[Observation]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT payload FROM observations WHERE journey_id = ? ORDER BY observed_at ASC",
                (journey_id,),
            ).fetchall()
        return [Observation.model_validate_json(r["payload"]) for r in rows]

    def record_decision(self, journey_id: str, revision: int, assessment: dict[str, Any]) -> None:
        summary = assessment["waitwise"]["headline"]
        with self._connect() as conn:
            conn.execute(
                "INSERT INTO decisions (journey_id, revision, summary, payload, created_at) VALUES (?, ?, ?, ?, ?)",
                (journey_id, revision, summary, json.dumps(assessment), datetime.now(timezone.utc).isoformat()),
            )

    def get_decision_history(self, journey_id: str, limit: int = 20) -> list[dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT id, journey_id, revision, summary, payload, created_at FROM decisions "
                "WHERE journey_id = ? ORDER BY id DESC LIMIT ?",
                (journey_id, limit),
            ).fetchall()
        out = []
        for r in rows:
            payload = json.loads(r["payload"])
            out.append({
                "id": r["id"],
                "journey_id": r["journey_id"],
                "revision": r["revision"],
                "summary": r["summary"],
                "connection_status": payload.get("connection", {}).get("status"),
                "action": payload.get("waitwise", {}).get("action"),
                "what_changed": payload.get("what_changed"),
                "created_at": r["created_at"],
            })
        return out

    def get_latest_decision_payload(self, journey_id: str) -> Optional[dict[str, Any]]:
        """Return the most recent stored full assessment payload for change comparison."""
        with self._connect() as conn:
            row = conn.execute(
                "SELECT payload FROM decisions WHERE journey_id = ? ORDER BY id DESC LIMIT 1",
                (journey_id,),
            ).fetchone()
        if not row:
            return None
        try:
            return json.loads(row["payload"])
        except Exception:
            return None

    def save_alerts(self, alerts: list[dict[str, Any]]) -> int:
        inserted = 0
        now = datetime.now(timezone.utc).isoformat()
        with self._connect() as conn:
            for a in alerts:
                try:
                    conn.execute(
                        "INSERT INTO alerts (dedup_key, journey_id, revision, severity, kind, title, message, created_at) "
                        "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                        (
                            a["dedup_key"], a["journey_id"], a["revision"],
                            a["severity"], a["kind"], a["title"], a["message"], now,
                        ),
                    )
                    inserted += 1
                except sqlite3.IntegrityError:
                    # Deduplicated — already persisted
                    pass
        return inserted

    def list_alerts(self, journey_id: Optional[str] = None, limit: int = 50) -> list[dict[str, Any]]:
        with self._connect() as conn:
            if journey_id:
                rows = conn.execute(
                    "SELECT * FROM alerts WHERE journey_id = ? ORDER BY id DESC LIMIT ?",
                    (journey_id, limit),
                ).fetchall()
            else:
                rows = conn.execute("SELECT * FROM alerts ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
        return [dict(r) for r in rows]

    def record_approval(self, journey_id: str, candidate_id: str, revision: int, notes: str = "") -> None:
        with self._connect() as conn:
            conn.execute(
                "INSERT INTO approvals (journey_id, candidate_id, revision, notes, created_at) VALUES (?, ?, ?, ?, ?)",
                (journey_id, candidate_id, revision, notes, datetime.now(timezone.utc).isoformat()),
            )

    def list_approvals(self, journey_id: Optional[str] = None) -> list[dict[str, Any]]:
        with self._connect() as conn:
            if journey_id:
                rows = conn.execute(
                    "SELECT * FROM approvals WHERE journey_id = ? ORDER BY id DESC", (journey_id,)
                ).fetchall()
            else:
                rows = conn.execute("SELECT * FROM approvals ORDER BY id DESC LIMIT 50").fetchall()
        return [dict(r) for r in rows]

    def save_itinerary(self, itinerary: dict[str, Any]) -> None:
        with self._connect() as conn:
            conn.execute(
                "INSERT OR REPLACE INTO itineraries (id, title, destination, payload, created_at) VALUES (?, ?, ?, ?, ?)",
                (
                    itinerary["id"], itinerary["title"], itinerary["destination"],
                    json.dumps(itinerary), datetime.now(timezone.utc).isoformat(),
                ),
            )

    def list_itineraries(self) -> list[dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute("SELECT payload FROM itineraries ORDER BY created_at DESC").fetchall()
        return [json.loads(r["payload"]) for r in rows]

    def delete_itinerary(self, itinerary_id: str) -> bool:
        with self._connect() as conn:
            cur = conn.execute("DELETE FROM itineraries WHERE id = ?", (itinerary_id,))
        return cur.rowcount > 0

    def save_destination(self, dest: dict[str, Any]) -> None:
        with self._connect() as conn:
            conn.execute(
                "INSERT OR REPLACE INTO saved_destinations (id, name, country, payload, saved_at) VALUES (?, ?, ?, ?, ?)",
                (dest["id"], dest["name"], dest["country"], json.dumps(dest), datetime.now(timezone.utc).isoformat()),
            )

    def list_saved_destinations(self) -> list[dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute("SELECT payload FROM saved_destinations ORDER BY saved_at DESC").fetchall()
        return [json.loads(r["payload"]) for r in rows]

    def remove_saved_destination(self, dest_id: str) -> bool:
        with self._connect() as conn:
            cur = conn.execute("DELETE FROM saved_destinations WHERE id = ?", (dest_id,))
        return cur.rowcount > 0

    def get_profile(self) -> dict[str, Any]:
        with self._connect() as conn:
            row = conn.execute("SELECT payload FROM profile WHERE id = 1").fetchone()
        return json.loads(row["payload"]) if row else {}

    def update_profile(self, updates: dict[str, Any]) -> dict[str, Any]:
        current = self.get_profile()
        for k, v in updates.items():
            if v is not None:
                current[k] = v
        with self._connect() as conn:
            conn.execute(
                "UPDATE profile SET payload = ?, updated_at = ? WHERE id = 1",
                (json.dumps(current), datetime.now(timezone.utc).isoformat()),
            )
        return current

    def create_share_link(self, journey_id: str, expires_hours: int = 12) -> dict[str, Any]:
        token = secrets.token_urlsafe(16)
        now = datetime.now(timezone.utc)
        expires = now + timedelta(hours=expires_hours)
        with self._connect() as conn:
            conn.execute(
                "INSERT INTO share_links (token, journey_id, expires_at, revoked, created_at) VALUES (?, ?, ?, 0, ?)",
                (token, journey_id, expires.isoformat(), now.isoformat()),
            )
        return {"token": token, "journey_id": journey_id, "expires_at": expires.isoformat(), "revoked": False}

    def get_share_link(self, token: str) -> Optional[dict[str, Any]]:
        with self._connect() as conn:
            row = conn.execute("SELECT * FROM share_links WHERE token = ?", (token,)).fetchone()
        if not row:
            return None
        d = dict(row)
        d["revoked"] = bool(d["revoked"])
        d["expired"] = datetime.fromisoformat(d["expires_at"]) < datetime.now(timezone.utc)
        return d

    def revoke_share_link(self, token: str) -> bool:
        with self._connect() as conn:
            cur = conn.execute("UPDATE share_links SET revoked = 1 WHERE token = ?", (token,))
        return cur.rowcount > 0


db = LocalDatabase()
