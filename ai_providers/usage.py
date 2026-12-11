"""SQLite-backed request and spend controls for UzPaC AI calls.

This module stores only pseudonymous user keys and usage metadata. Prompts,
generated text, API keys, and raw user identifiers are never written to the log.
Call reserve_request() before contacting a provider, then finalize_usage() with
the provider-reported token counts and actual estimated charge.
"""

from __future__ import annotations

import hashlib
import os
import sqlite3
import uuid
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Mapping, Optional


@dataclass(frozen=True)
class UsagePolicy:
    daily_request_limit: int = 100
    user_daily_request_limit: int = 20
    daily_spend_limit_usd: float = 5.0
    user_daily_spend_limit_usd: float = 1.0


def load_usage_policy(environ: Optional[Mapping[str, str]] = None) -> UsagePolicy:
    """Load conservative daily caps; values can be overridden in server env."""
    env = os.environ if environ is None else environ

    def read_int(name: str, default: int) -> int:
        try:
            value = int(str(env.get(name, default)).strip())
        except (TypeError, ValueError):
            raise ValueError("{} must be an integer.".format(name)) from None
        if value < 1:
            raise ValueError("{} must be at least 1.".format(name))
        return value

    def read_money(name: str, default: float) -> float:
        try:
            value = float(env.get(name, default))
        except (TypeError, ValueError):
            raise ValueError("{} must be a non-negative number.".format(name)) from None
        if value < 0:
            raise ValueError("{} must be a non-negative number.".format(name))
        return value

    return UsagePolicy(
        daily_request_limit=read_int("AI_DAILY_REQUEST_LIMIT", 100),
        user_daily_request_limit=read_int("AI_USER_DAILY_REQUEST_LIMIT", 20),
        daily_spend_limit_usd=read_money("AI_DAILY_SPEND_LIMIT_USD", 5.0),
        user_daily_spend_limit_usd=read_money("AI_USER_DAILY_SPEND_LIMIT_USD", 1.0),
    )


def _database_path(environ: Optional[Mapping[str, str]] = None) -> Path:
    env = os.environ if environ is None else environ
    return Path(env.get("AI_USAGE_DB_PATH", "data/ai_usage.sqlite3")).expanduser()


def _connect(path: Path) -> sqlite3.Connection:
    path.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(str(path), timeout=15.0)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA busy_timeout = 15000")
    connection.execute(
        """
        CREATE TABLE IF NOT EXISTS ai_usage (
            reservation_id TEXT PRIMARY KEY,
            utc_day TEXT NOT NULL,
            user_hash TEXT NOT NULL,
            provider TEXT NOT NULL,
            model TEXT NOT NULL,
            status TEXT NOT NULL,
            estimated_cost_usd REAL NOT NULL,
            actual_cost_usd REAL NOT NULL DEFAULT 0,
            input_tokens INTEGER,
            output_tokens INTEGER,
            created_at TEXT NOT NULL,
            completed_at TEXT
        )
        """
    )
    connection.execute(
        "CREATE INDEX IF NOT EXISTS idx_ai_usage_day ON ai_usage(utc_day)"
    )
    connection.execute(
        "CREATE INDEX IF NOT EXISTS idx_ai_usage_user_day ON ai_usage(user_hash, utc_day)"
    )
    return connection


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _user_hash(user_key: str) -> str:
    if not isinstance(user_key, str) or not user_key.strip():
        raise ValueError("A trusted, non-empty user_key is required.")
    return hashlib.sha256(user_key.strip().encode("utf-8")).hexdigest()


def _day_total(
    connection: sqlite3.Connection,
    day: str,
    *,
    user_hash: Optional[str] = None,
) -> tuple[int, float]:
    if user_hash is None:
        row = connection.execute(
            """
            SELECT COUNT(*) AS requests,
                   COALESCE(SUM(estimated_cost_usd), 0) AS reserved_cost,
                   COALESCE(SUM(actual_cost_usd), 0) AS actual_cost
            FROM ai_usage
            WHERE utc_day = ?
            """,
            (day,),
        ).fetchone()
    else:
        row = connection.execute(
            """
            SELECT COUNT(*) AS requests,
                   COALESCE(SUM(estimated_cost_usd), 0) AS reserved_cost,
                   COALESCE(SUM(actual_cost_usd), 0) AS actual_cost
            FROM ai_usage
            WHERE utc_day = ? AND user_hash = ?
            """,
            (day, user_hash),
        ).fetchone()
    return int(row["requests"]), float(row["reserved_cost"]) + float(row["actual_cost"])


def reserve_request(
    *,
    user_key: str,
    provider: str,
    model: str,
    estimated_cost_usd: float,
    policy: Optional[UsagePolicy] = None,
    database_path: Optional[str] = None,
    environ: Optional[Mapping[str, str]] = None,
) -> str:
    """Atomically reserve one request and its estimated cost before API use.

    The caller must provide a stable, server-trusted pseudonymous user key and
    a conservative maximum-cost estimate for the proposed generation.
    """
    if not isinstance(provider, str) or not provider.strip():
        raise ValueError("provider must be a non-empty string.")
    if not isinstance(model, str) or not model.strip():
        raise ValueError("model must be a non-empty string.")
    try:
        estimate = float(estimated_cost_usd)
    except (TypeError, ValueError):
        raise ValueError("estimated_cost_usd must be non-negative.") from None
    if estimate < 0:
        raise ValueError("estimated_cost_usd must be non-negative.")

    active_policy = policy or load_usage_policy(environ)
    user_digest = _user_hash(user_key)
    now = _utc_now()
    day = now.date().isoformat()
    path = Path(database_path).expanduser() if database_path else _database_path(environ)
    reservation_id = uuid.uuid4().hex

    with _connect(path) as connection:
        connection.execute("BEGIN IMMEDIATE")
        global_requests, global_spend = _day_total(connection, day)
        user_requests, user_spend = _day_total(
            connection, day, user_hash=user_digest
        )

        if global_requests >= active_policy.daily_request_limit:
            raise RuntimeError("Daily AI request limit reached.")
        if user_requests >= active_policy.user_daily_request_limit:
            raise RuntimeError("Your daily AI request limit has been reached.")
        if global_spend + estimate > active_policy.daily_spend_limit_usd:
            raise RuntimeError("Daily AI spending limit would be exceeded.")
        if user_spend + estimate > active_policy.user_daily_spend_limit_usd:
            raise RuntimeError("Your daily AI spending limit would be exceeded.")

        connection.execute(
            """
            INSERT INTO ai_usage (
                reservation_id, utc_day, user_hash, provider, model, status,
                estimated_cost_usd, created_at
            ) VALUES (?, ?, ?, ?, ?, 'reserved', ?, ?)
            """,
            (
                reservation_id,
                day,
                user_digest,
                provider.strip(),
                model.strip(),
                estimate,
                now.isoformat(),
            ),
        )
    return reservation_id


def finalize_usage(
    reservation_id: str,
    *,
    input_tokens: int,
    output_tokens: int,
    actual_cost_usd: float,
    database_path: Optional[str] = None,
    environ: Optional[Mapping[str, str]] = None,
) -> None:
    """Record provider-reported usage and actual charge for a reservation."""
    if not isinstance(reservation_id, str) or not reservation_id.strip():
        raise ValueError("reservation_id is required.")
    for name, value in (("input_tokens", input_tokens), ("output_tokens", output_tokens)):
        if isinstance(value, bool) or not isinstance(value, int) or value < 0:
            raise ValueError("{} must be a non-negative integer.".format(name))
    try:
        cost = float(actual_cost_usd)
    except (TypeError, ValueError):
        raise ValueError("actual_cost_usd must be non-negative.") from None
    if cost < 0:
        raise ValueError("actual_cost_usd must be non-negative.")

    path = Path(database_path).expanduser() if database_path else _database_path(environ)
    now = _utc_now().isoformat()
    with _connect(path) as connection:
        cursor = connection.execute(
            """
            UPDATE ai_usage
            SET status = 'completed', input_tokens = ?, output_tokens = ?,
                actual_cost_usd = ?, completed_at = ?
            WHERE reservation_id = ? AND status = 'reserved'
            """,
            (input_tokens, output_tokens, cost, now, reservation_id),
        )
        if cursor.rowcount != 1:
            raise ValueError("Active usage reservation was not found.")


def cancel_reservation(
    reservation_id: str,
    *,
    database_path: Optional[str] = None,
    environ: Optional[Mapping[str, str]] = None,
) -> None:
    """Mark a failed API attempt; its request slot remains counted for the day."""
    path = Path(database_path).expanduser() if database_path else _database_path(environ)
    with _connect(path) as connection:
        cursor = connection.execute(
            """
            UPDATE ai_usage
            SET status = 'failed', completed_at = ?
            WHERE reservation_id = ? AND status = 'reserved'
            """,
            (_utc_now().isoformat(), reservation_id),
        )
        if cursor.rowcount != 1:
            raise ValueError("Active usage reservation was not found.")


def get_usage_summary(
    *,
    user_key: Optional[str] = None,
    database_path: Optional[str] = None,
    environ: Optional[Mapping[str, str]] = None,
) -> dict:
    """Return today's UTC request and spend totals without exposing user keys."""
    now = _utc_now()
    day = now.date().isoformat()
    path = Path(database_path).expanduser() if database_path else _database_path(environ)
    digest = _user_hash(user_key) if user_key is not None else None
    with _connect(path) as connection:
        requests, spend = _day_total(connection, day, user_hash=digest)
    return {
        "utc_day": day,
        "requests": requests,
        "reserved_and_actual_spend_usd": round(spend, 8),
    }
