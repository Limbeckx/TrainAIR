"""SQLite persistence adapter for the single-rider local TrainAIR application.

This module lives outside ``src/trainair_engine`` so the pure deterministic core
remains I/O-free. It implements the narrow ``SavedPlanStore`` storage port using
Python's standard-library ``sqlite3`` module, numbered SQL migrations and
optimistic revision checks. Rider-only notes are not stored by this adapter.
"""

from __future__ import annotations

import argparse
from contextlib import contextmanager
from copy import deepcopy
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import re
import sqlite3
import threading
from typing import Any, Callable, Iterator
import uuid

from trainair_engine.ports import (
    PlanNotFound,
    SaveConflict,
    SavedPlanStore,
    StorageError,
    SubmissionNotFound,
)
from trainair_resources import list_files, read_text

DEFAULT_DB_PATH = Path("var") / "trainair.sqlite3"
MIGRATION_NAME_RE = re.compile(r"^(\d+)_[A-Za-z0-9_-]+\.sql$")
KAROO_EXPORT_STATUSES = frozenset({"sending", "staged", "failed", "unknown"})
KAROO_INTERRUPTED_MESSAGE = (
    "An export attempt was interrupted before an outcome was recorded. "
    "Check Hammerhead/Karoo before manual reconciliation. No automatic retry was attempted."
)


def utc_now() -> str:
    """Return an application-layer UTC timestamp in the contract convention."""
    return (
        datetime.now(timezone.utc)
        .isoformat(timespec="milliseconds")
        .replace("+00:00", "Z")
    )


def resolve_db_path(db_path: str | os.PathLike[str] | None = None) -> str:
    value = db_path if db_path is not None else os.environ.get("TRAINAIR_DB_PATH")
    if value is None or str(value).strip() == "":
        return str(Path(DEFAULT_DB_PATH).expanduser().resolve())
    if str(value) == ":memory:":
        return ":memory:"
    return str(Path(value).expanduser().resolve())


def _dump(value: Any) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def _load(value: str) -> Any:
    return json.loads(value)


def _migration_files(migrations_dir: Path) -> list[tuple[int, Path]]:
    files: list[tuple[int, Path]] = []
    for path in sorted(migrations_dir.glob("*.sql")):
        match = MIGRATION_NAME_RE.match(path.name)
        if not match:
            continue
        files.append((int(match.group(1)), path))
    if not files:
        raise StorageError(f"no numbered SQL migrations found in {migrations_dir}")
    numbers = [number for number, _ in files]
    if len(numbers) != len(set(numbers)):
        raise StorageError("duplicate migration numbers found")
    return sorted(files, key=lambda item: item[0])


def _bundled_migration_scripts() -> list[tuple[int, str]]:
    files: list[tuple[int, str]] = []
    for relative in list_files("migrations", ".sql"):
        name = relative.rsplit("/", 1)[-1]
        match = MIGRATION_NAME_RE.match(name)
        if not match:
            continue
        files.append((int(match.group(1)), relative))
    if not files:
        raise StorageError("no numbered SQL migrations found in bundled resources")
    numbers = [number for number, _ in files]
    if len(numbers) != len(set(numbers)):
        raise StorageError("duplicate migration numbers found")
    return [
        (number, read_text(relative))
        for number, relative in sorted(files, key=lambda item: item[0])
    ]


def _migration_scripts(migrations_dir: Path | None) -> list[tuple[int, str]]:
    if migrations_dir is None:
        return _bundled_migration_scripts()
    return [
        (number, path.read_text(encoding="utf-8"))
        for number, path in _migration_files(migrations_dir)
    ]


def _connect(db_path: str) -> sqlite3.Connection:
    if db_path != ":memory:":
        Path(db_path).parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(
        db_path,
        timeout=5.0,
        check_same_thread=False,
        isolation_level=None,
    )
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    connection.execute("PRAGMA busy_timeout = 5000")
    return connection


def _sql_statements(sql: str) -> list[str]:
    """Split a migration script into individual statements outside quoted text.

    Supports ordinary DDL/DML statement files with quoted strings and ``--`` line
    comments. Migration scripts must not contain trigger bodies or block comments
    with semicolons; keep future migrations simple or extend this parser first.
    """
    statements: list[str] = []
    buffer: list[str] = []
    quote: str | None = None
    index = 0
    length = len(sql)
    while index < length:
        char = sql[index]
        if quote is not None:
            buffer.append(char)
            if char == quote:
                if index + 1 < length and sql[index + 1] == quote:
                    buffer.append(sql[index + 1])
                    index += 2
                    continue
                quote = None
            index += 1
            continue
        if char in ("'", '"'):
            quote = char
            buffer.append(char)
            index += 1
            continue
        if char == "-" and index + 1 < length and sql[index + 1] == "-":
            newline = sql.find("\n", index + 2)
            if newline == -1:
                break
            buffer.append("\n")
            index = newline + 1
            continue
        if char == ";":
            statement = "".join(buffer).strip()
            if statement:
                statements.append(statement)
            buffer = []
            index += 1
            continue
        buffer.append(char)
        index += 1
    trailing = "".join(buffer).strip()
    if trailing:
        statements.append(trailing)
    return statements


def _apply_migrations(connection: sqlite3.Connection, migrations_dir: Path | None, *, now: Callable[[], str]) -> list[int]:
    connection.execute(
        "CREATE TABLE IF NOT EXISTS schema_version (version INTEGER PRIMARY KEY, applied_at TEXT NOT NULL)"
    )
    applied = {row["version"] for row in connection.execute("SELECT version FROM schema_version")}
    newly_applied: list[int] = []
    for number, sql in _migration_scripts(migrations_dir):
        if number in applied:
            continue
        applied_at = now()
        connection.execute("BEGIN IMMEDIATE")
        try:
            for statement in _sql_statements(sql):
                connection.execute(statement)
            connection.execute(
                "INSERT INTO schema_version (version, applied_at) VALUES (?, ?)",
                (number, applied_at),
            )
            connection.execute("COMMIT")
        except Exception:
            if connection.in_transaction:
                connection.execute("ROLLBACK")
            raise
        newly_applied.append(number)
    return newly_applied


def migrate_database(
    db_path: str | os.PathLike[str] | None = None,
    *,
    migrations_dir: str | os.PathLike[str] | None = None,
    clock: Callable[[], str] | None = None,
) -> list[int]:
    """Apply pending numbered migrations and return the versions applied now."""
    resolved = resolve_db_path(db_path)
    directory = Path(migrations_dir) if migrations_dir is not None else None
    now = clock or utc_now
    connection = _connect(resolved)
    try:
        return _apply_migrations(connection, directory, now=now)
    finally:
        connection.close()


def applied_migrations(
    db_path: str | os.PathLike[str] | None = None,
    *,
    migrations_dir: str | os.PathLike[str] | None = None,
) -> list[int]:
    resolved = resolve_db_path(db_path)
    if resolved != ":memory:" and not Path(resolved).exists():
        return []
    connection = _connect(resolved)
    try:
        row = connection.execute(
            "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'schema_version'"
        ).fetchone()
        if row is None:
            return []
        return [row["version"] for row in connection.execute("SELECT version FROM schema_version ORDER BY version")]
    finally:
        connection.close()


class SQLiteSingleRiderStore(SavedPlanStore):
    """Single-rider SQLite adapter with explicit transactions and optimistic locking."""

    def __init__(
        self,
        db_path: str | os.PathLike[str] | None = None,
        *,
        migrations_dir: str | os.PathLike[str] | None = None,
        clock: Callable[[], str] | None = None,
        migrate: bool = True,
    ) -> None:
        self.db_path = resolve_db_path(db_path)
        self.migrations_dir = Path(migrations_dir) if migrations_dir is not None else None
        self._now = clock or utc_now
        self._lock = threading.RLock()
        self._connection = _connect(self.db_path)
        if migrate:
            self.migrate()
            self.recover_interrupted_karoo_workout_exports()

    def close(self) -> None:
        with self._lock:
            self._connection.close()

    def migrate(self) -> list[int]:
        with self._lock:
            return _apply_migrations(self._connection, self.migrations_dir, now=self._now)

    def schema_versions(self) -> list[int]:
        with self._lock:
            return [
                row["version"]
                for row in self._connection.execute(
                    "SELECT version FROM schema_version ORDER BY version"
                )
            ]

    @contextmanager
    def _transaction(self) -> Iterator[sqlite3.Connection]:
        with self._lock:
            self._connection.execute("BEGIN IMMEDIATE")
            try:
                yield self._connection
            except Exception:
                if self._connection.in_transaction:
                    self._connection.execute("ROLLBACK")
                raise
            else:
                self._connection.execute("COMMIT")

    def save_onboarding_submission(self, submission: dict[str, Any]) -> dict[str, Any]:
        record = deepcopy(submission)
        with self._transaction() as connection:
            connection.execute(
                "INSERT INTO onboarding_submissions (submission_id, rider_id, confirmed_at, payload, created_at) "
                "VALUES (?, ?, ?, ?, ?)",
                (
                    record["submission_id"],
                    record["rider_id"],
                    record["confirmed_at"],
                    _dump(record),
                    self._now(),
                ),
            )
        return record

    def get_onboarding_submission(self, submission_id: str) -> dict[str, Any]:
        with self._lock:
            row = self._connection.execute(
                "SELECT payload FROM onboarding_submissions WHERE submission_id = ?",
                (submission_id,),
            ).fetchone()
        if row is None:
            raise SubmissionNotFound(submission_id)
        return deepcopy(_load(row["payload"]))

    def _insert_submission(self, connection: sqlite3.Connection, submission: dict[str, Any]) -> None:
        existing = connection.execute(
            "SELECT 1 FROM onboarding_submissions WHERE submission_id = ?",
            (submission["submission_id"],),
        ).fetchone()
        if existing is None:
            connection.execute(
                "INSERT INTO onboarding_submissions (submission_id, rider_id, confirmed_at, payload, created_at) "
                "VALUES (?, ?, ?, ?, ?)",
                (
                    submission["submission_id"],
                    submission["rider_id"],
                    submission["confirmed_at"],
                    _dump(submission),
                    self._now(),
                ),
            )

    @staticmethod
    def _insert_planning_request(
        connection: sqlite3.Connection,
        request: dict[str, Any],
        created_at: str,
    ) -> None:
        connection.execute(
            "INSERT INTO planning_requests (request_id, rider_id, source_submission_id, payload, created_at) "
            "VALUES (?, ?, ?, ?, ?)",
            (
                request["request_id"],
                request["rider_id"],
                request["source_submission_id"],
                _dump(request),
                created_at,
            ),
        )

    @staticmethod
    def _insert_scheduling_result(
        connection: sqlite3.Connection,
        result: dict[str, Any],
        created_at: str,
    ) -> None:
        connection.execute(
            "INSERT OR REPLACE INTO scheduling_results "
            "(result_id, rider_id, source_submission_id, status, result_version, payload, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?)",
            (
                result["result_id"],
                result["rider_id"],
                result["source_submission_id"],
                result["status"],
                result["result_version"],
                _dump(result),
                created_at,
            ),
        )

    @staticmethod
    def _insert_decisions(
        connection: sqlite3.Connection,
        decisions: dict[str, Any],
        rider_id: str,
        created_at: str,
    ) -> str:
        decision_set_id = str(uuid.uuid4())
        connection.execute(
            "INSERT INTO rider_decisions (decision_set_id, rider_id, payload, created_at, updated_at) "
            "VALUES (?, ?, ?, ?, ?)",
            (decision_set_id, rider_id, _dump(decisions), created_at, created_at),
        )
        return decision_set_id

    def _insert_version(
        self,
        connection: sqlite3.Connection,
        version: dict[str, Any],
        *,
        submission_id: str,
        request_id: str,
        result_id: str,
        decision_set_id: str,
    ) -> None:
        reference = version["rule_set_reference"]
        connection.execute(
            "INSERT INTO plan_versions ("
            "version_id, plan_id, rider_id, version_number, created_at, change_reason, source, "
            "submission_id, planning_request_id, scheduling_result_id, rider_decisions_id, "
            "rule_set_id, rule_set_version, rule_set_content_hash, assessment_placeholders"
            ") VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                version["version_id"],
                version["plan_id"],
                version["rider_id"],
                version["version_number"],
                version["created_at"],
                version["change_reason"],
                version["source"],
                submission_id,
                request_id,
                result_id,
                decision_set_id,
                reference["rule_set_id"],
                reference["rule_set_version"],
                reference["content_hash"],
                _dump(version["assessment_placeholders"]),
            ),
        )

    @staticmethod
    def _feedback_identity_key(feedback: dict[str, Any]) -> str:
        identity = feedback["session_identity"]
        alternative_id = identity.get("alternative_id")
        slot_id = identity.get("slot_id")
        if alternative_id is not None and slot_id is None:
            return f"alternative:{alternative_id}"
        if slot_id is not None and alternative_id is None:
            return f"slot:{slot_id}"
        raise StorageError("session feedback identity requires exactly one of alternative_id or slot_id")

    @classmethod
    def _insert_feedback(cls, connection: sqlite3.Connection, feedback: dict[str, Any]) -> None:
        identity = feedback["session_identity"]
        connection.execute(
            "INSERT INTO session_feedback ("
            "feedback_id, plan_id, version_id, version_number, rider_id, session_key, "
            "alternative_id, slot_id, identity_key, status, rpe, source, "
            "source_version_id, source_version_number, created_at, updated_at"
            ") VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                feedback["feedback_id"],
                feedback["plan_id"],
                feedback["version_id"],
                feedback["version_number"],
                feedback["rider_id"],
                identity["session_key"],
                identity.get("alternative_id"),
                identity.get("slot_id"),
                cls._feedback_identity_key(feedback),
                feedback["status"],
                feedback.get("rpe"),
                feedback["source"],
                feedback["source_version_id"],
                feedback["source_version_number"],
                feedback["created_at"],
                feedback["updated_at"],
            ),
        )

    @staticmethod
    def _feedback_from_row(row: sqlite3.Row) -> dict[str, Any]:
        identity: dict[str, Any] = {"session_key": row["session_key"]}
        if row["alternative_id"] is not None:
            identity["alternative_id"] = row["alternative_id"]
        else:
            identity["slot_id"] = row["slot_id"]
        feedback: dict[str, Any] = {
            "contract_version": "0.1.0",
            "feedback_id": row["feedback_id"],
            "plan_id": row["plan_id"],
            "version_id": row["version_id"],
            "version_number": row["version_number"],
            "rider_id": row["rider_id"],
            "session_identity": identity,
            "status": row["status"],
            "source": row["source"],
            "source_version_id": row["source_version_id"],
            "source_version_number": row["source_version_number"],
            "created_at": row["created_at"],
            "updated_at": row["updated_at"],
        }
        if row["rpe"] is not None:
            feedback["rpe"] = row["rpe"]
        return feedback

    def _version_row(self, plan_id: str, version_number: int) -> sqlite3.Row | None:
        return self._connection.execute(
            "SELECT * FROM plan_versions WHERE plan_id = ? AND version_number = ?",
            (plan_id, version_number),
        ).fetchone()

    def _plan_row(self, plan_id: str) -> sqlite3.Row | None:
        return self._connection.execute(
            "SELECT * FROM saved_plans WHERE plan_id = ?",
            (plan_id,),
        ).fetchone()

    def _version_from_row(self, row: sqlite3.Row) -> dict[str, Any]:
        submission = _load(
            self._connection.execute(
                "SELECT payload FROM onboarding_submissions WHERE submission_id = ?",
                (row["submission_id"],),
            ).fetchone()["payload"]
        )
        request = _load(
            self._connection.execute(
                "SELECT payload FROM planning_requests WHERE request_id = ?",
                (row["planning_request_id"],),
            ).fetchone()["payload"]
        )
        result = _load(
            self._connection.execute(
                "SELECT payload FROM scheduling_results WHERE result_id = ?",
                (row["scheduling_result_id"],),
            ).fetchone()["payload"]
        )
        decisions = _load(
            self._connection.execute(
                "SELECT payload FROM rider_decisions WHERE decision_set_id = ?",
                (row["rider_decisions_id"],),
            ).fetchone()["payload"]
        )
        reference = deepcopy(result["rule_set_reference"])
        return {
            "contract_version": "0.1.0",
            "version_id": row["version_id"],
            "plan_id": row["plan_id"],
            "rider_id": row["rider_id"],
            "version_number": row["version_number"],
            "created_at": row["created_at"],
            "change_reason": row["change_reason"],
            "source": row["source"],
            "onboarding_submission": deepcopy(submission),
            "planning_request": deepcopy(request),
            "scheduling_result": deepcopy(result),
            "rider_decisions": deepcopy(decisions),
            "rule_set_reference": reference,
            "assessment_placeholders": deepcopy(_load(row["assessment_placeholders"])),
        }

    def _plan_summary_from_row(self, row: sqlite3.Row) -> dict[str, Any]:
        versions = self._connection.execute(
            "SELECT version_id, version_number, created_at, change_reason, source "
            "FROM plan_versions WHERE plan_id = ? ORDER BY version_number ASC",
            (row["plan_id"],),
        ).fetchall()
        current_version_row = self._version_row(row["plan_id"], row["current_version_number"])
        if current_version_row is None:
            raise StorageError("saved plan references a missing current version")
        reference = deepcopy(
            _load(
                self._connection.execute(
                    "SELECT payload FROM scheduling_results WHERE result_id = ?",
                    (current_version_row["scheduling_result_id"],),
                ).fetchone()["payload"]
            )["rule_set_reference"]
        )
        return {
            "contract_version": "0.1.0",
            "plan_id": row["plan_id"],
            "rider_id": row["rider_id"],
            "created_at": row["created_at"],
            "updated_at": row["updated_at"],
            "current_version_number": row["current_version_number"],
            "current_version_id": row["current_version_id"],
            "status": row["status"],
            "revision": row["revision"],
            "rule_set_reference": reference,
            "versions": [
                {
                    "version_number": version["version_number"],
                    "version_id": version["version_id"],
                    "created_at": version["created_at"],
                    "change_reason": version["change_reason"],
                    "source": version["source"],
                }
                for version in versions
            ],
        }

    def create_saved_plan(
        self,
        plan: dict[str, Any],
        version: dict[str, Any],
        *,
        submission: dict[str, Any],
        planning_request: dict[str, Any],
        result: dict[str, Any],
        decisions: dict[str, Any],
    ) -> dict[str, Any]:
        with self._transaction() as connection:
            self._insert_submission(connection, submission)
            self._insert_planning_request(connection, planning_request, version["created_at"])
            self._insert_scheduling_result(connection, result, version["created_at"])
            decision_set_id = self._insert_decisions(
                connection, decisions, version["rider_id"], version["created_at"]
            )
            connection.execute(
                "INSERT INTO saved_plans "
                "(plan_id, rider_id, created_at, updated_at, current_version_number, current_version_id, status, revision) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    plan["plan_id"],
                    plan["rider_id"],
                    plan["created_at"],
                    plan["updated_at"],
                    version["version_number"],
                    version["version_id"],
                    result["status"],
                    plan["revision"],
                ),
            )
            self._insert_version(
                connection,
                version,
                submission_id=submission["submission_id"],
                request_id=planning_request["request_id"],
                result_id=result["result_id"],
                decision_set_id=decision_set_id,
            )
        return self.get_saved_plan(plan["plan_id"])

    def update_saved_plan_decisions(
        self,
        plan_id: str,
        expected_revision: int,
        *,
        version: dict[str, Any],
        result: dict[str, Any],
        decisions: dict[str, Any],
    ) -> dict[str, Any]:
        now = self._now()
        with self._transaction() as connection:
            plan_row = connection.execute(
                "SELECT * FROM saved_plans WHERE plan_id = ?", (plan_id,)
            ).fetchone()
            if plan_row is None:
                raise PlanNotFound(plan_id)
            if plan_row["revision"] != expected_revision:
                raise SaveConflict("saved plan revision does not match expected revision")
            version_row = connection.execute(
                "SELECT * FROM plan_versions WHERE plan_id = ? AND version_number = ?",
                (plan_id, plan_row["current_version_number"]),
            ).fetchone()
            if version_row is None:
                raise StorageError("saved plan is missing its current version")
            if version["version_number"] != plan_row["current_version_number"]:
                raise SaveConflict("decision update must target the current version")
            self._insert_scheduling_result(connection, result, now)
            connection.execute(
                "UPDATE rider_decisions SET payload = ?, updated_at = ? WHERE decision_set_id = ?",
                (_dump(decisions), now, version_row["rider_decisions_id"]),
            )
            connection.execute(
                "UPDATE plan_versions SET scheduling_result_id = ? WHERE version_id = ?",
                (result["result_id"], version_row["version_id"]),
            )
            updated = connection.execute(
                "UPDATE saved_plans SET revision = revision + 1, updated_at = ?, status = ? "
                "WHERE plan_id = ? AND revision = ?",
                (now, result["status"], plan_id, expected_revision),
            )
            if updated.rowcount != 1:
                raise SaveConflict("saved plan changed concurrently")
        return self.get_saved_plan(plan_id)

    def create_plan_version(
        self,
        plan_id: str,
        *,
        expected_revision: int,
        expected_version_number: int,
        plan: dict[str, Any],
        version: dict[str, Any],
        submission: dict[str, Any],
        planning_request: dict[str, Any],
        result: dict[str, Any],
        decisions: dict[str, Any],
        carried_feedback: list[dict[str, Any]] | None = None,
    ) -> dict[str, Any]:
        with self._transaction() as connection:
            plan_row = connection.execute(
                "SELECT * FROM saved_plans WHERE plan_id = ?", (plan_id,)
            ).fetchone()
            if plan_row is None:
                raise PlanNotFound(plan_id)
            if plan_row["revision"] != expected_revision:
                raise SaveConflict("saved plan revision does not match expected revision")
            if plan_row["current_version_number"] != expected_version_number:
                raise SaveConflict("saved plan version does not match expected version")
            if version["version_number"] != expected_version_number + 1:
                raise StorageError("new version number must follow the current version")
            self._insert_submission(connection, submission)
            self._insert_planning_request(connection, planning_request, version["created_at"])
            self._insert_scheduling_result(connection, result, version["created_at"])
            decision_set_id = self._insert_decisions(
                connection, decisions, version["rider_id"], version["created_at"]
            )
            self._insert_version(
                connection,
                version,
                submission_id=submission["submission_id"],
                request_id=planning_request["request_id"],
                result_id=result["result_id"],
                decision_set_id=decision_set_id,
            )
            for feedback in carried_feedback or []:
                if feedback["plan_id"] != plan_id or feedback["version_id"] != version["version_id"]:
                    raise StorageError("carried feedback must target the new plan version")
                self._insert_feedback(connection, feedback)
            updated = connection.execute(
                "UPDATE saved_plans SET current_version_number = ?, current_version_id = ?, "
                "status = ?, revision = revision + 1, updated_at = ? "
                "WHERE plan_id = ? AND revision = ? AND current_version_number = ?",
                (
                    version["version_number"],
                    version["version_id"],
                    result["status"],
                    version["created_at"],
                    plan_id,
                    expected_revision,
                    expected_version_number,
                ),
            )
            if updated.rowcount != 1:
                raise SaveConflict("saved plan changed concurrently")
        return self.get_saved_plan(plan_id)

    def list_session_feedback(self, plan_id: str, version_id: str) -> list[dict[str, Any]]:
        with self._lock:
            if self._plan_row(plan_id) is None:
                raise PlanNotFound(plan_id)
            version_row = self._connection.execute(
                "SELECT 1 FROM plan_versions WHERE plan_id = ? AND version_id = ?",
                (plan_id, version_id),
            ).fetchone()
            if version_row is None:
                raise PlanNotFound(f"{plan_id} version {version_id}")
            rows = self._connection.execute(
                "SELECT * FROM session_feedback WHERE plan_id = ? AND version_id = ? "
                "ORDER BY session_key ASC, identity_key ASC",
                (plan_id, version_id),
            ).fetchall()
            return [deepcopy(self._feedback_from_row(row)) for row in rows]

    def save_session_feedback(
        self,
        plan_id: str,
        expected_revision: int,
        *,
        feedback: dict[str, Any],
    ) -> dict[str, Any]:
        with self._transaction() as connection:
            plan_row = connection.execute(
                "SELECT * FROM saved_plans WHERE plan_id = ?", (plan_id,)
            ).fetchone()
            if plan_row is None:
                raise PlanNotFound(plan_id)
            if plan_row["revision"] != expected_revision:
                raise SaveConflict("saved plan revision does not match expected revision")
            if (
                feedback["plan_id"] != plan_id
                or feedback["version_id"] != plan_row["current_version_id"]
                or feedback["version_number"] != plan_row["current_version_number"]
                or feedback["rider_id"] != plan_row["rider_id"]
            ):
                raise SaveConflict("session feedback must target the current plan version")
            existing = connection.execute(
                "SELECT feedback_id, version_id FROM session_feedback WHERE feedback_id = ?",
                (feedback["feedback_id"],),
            ).fetchone()
            if existing is not None:
                if existing["version_id"] != plan_row["current_version_id"]:
                    raise SaveConflict("session feedback must target the current plan version")
                connection.execute(
                    "UPDATE session_feedback SET status = ?, rpe = ?, updated_at = ?, "
                    "source_version_id = ?, source_version_number = ? "
                    "WHERE feedback_id = ?",
                    (
                        feedback["status"],
                        feedback.get("rpe"),
                        feedback["updated_at"],
                        feedback["source_version_id"],
                        feedback["source_version_number"],
                        feedback["feedback_id"],
                    ),
                )
            else:
                self._insert_feedback(connection, feedback)
            updated = connection.execute(
                "UPDATE saved_plans SET revision = revision + 1, updated_at = ? "
                "WHERE plan_id = ? AND revision = ?",
                (feedback["updated_at"], plan_id, expected_revision),
            )
            if updated.rowcount != 1:
                raise SaveConflict("saved plan changed concurrently")
        return self.get_saved_plan(plan_id)

    def get_latest_plan_generation(self, plan_id: str, version_id: str) -> dict[str, Any] | None:
        with self._lock:
            if self._plan_row(plan_id) is None:
                raise PlanNotFound(plan_id)
            version_row = self._connection.execute(
                "SELECT 1 FROM plan_versions WHERE plan_id = ? AND version_id = ?",
                (plan_id, version_id),
            ).fetchone()
            if version_row is None:
                raise PlanNotFound(f"{plan_id} version {version_id}")
            row = self._connection.execute(
                "SELECT * FROM plan_generations WHERE plan_id = ? AND version_id = ? "
                "ORDER BY created_at DESC, rowid DESC LIMIT 1",
                (plan_id, version_id),
            ).fetchone()
            return None if row is None else deepcopy(self._generation_from_row(row))

    @staticmethod
    def _generation_from_row(row: sqlite3.Row) -> dict[str, Any]:
        return {
            "generation_id": row["generation_id"],
            "plan_id": row["plan_id"],
            "version_id": row["version_id"],
            "version_number": row["version_number"],
            "rider_id": row["rider_id"],
            "engine_input": _load(row["engine_input"]),
            "engine_output": _load(row["engine_output"]),
            "input_hash": row["input_hash"],
            "scheduling_input_hash": row["scheduling_input_hash"],
            "actionability_assessment": _load(row["actionability_assessment"]),
            "created_at": row["created_at"],
        }

    def save_plan_generation(
        self,
        plan_id: str,
        expected_revision: int,
        *,
        generation: dict[str, Any],
    ) -> dict[str, Any]:
        with self._transaction() as connection:
            plan_row = connection.execute(
                "SELECT * FROM saved_plans WHERE plan_id = ?", (plan_id,)
            ).fetchone()
            if plan_row is None:
                raise PlanNotFound(plan_id)
            if plan_row["revision"] != expected_revision:
                raise SaveConflict("saved plan revision does not match expected revision")
            if (
                generation["plan_id"] != plan_id
                or generation["version_id"] != plan_row["current_version_id"]
                or generation["version_number"] != plan_row["current_version_number"]
                or generation["rider_id"] != plan_row["rider_id"]
            ):
                raise SaveConflict("plan generation must target the current plan version")
            connection.execute(
                "INSERT INTO plan_generations ("
                "generation_id, plan_id, version_id, version_number, rider_id, "
                "engine_input, engine_output, input_hash, scheduling_input_hash, "
                "actionability_assessment, created_at"
                ") VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    generation["generation_id"],
                    plan_id,
                    generation["version_id"],
                    generation["version_number"],
                    generation["rider_id"],
                    _dump(generation["engine_input"]),
                    _dump(generation["engine_output"]),
                    generation["input_hash"],
                    generation["scheduling_input_hash"],
                    _dump(generation["actionability_assessment"]),
                    generation["created_at"],
                ),
            )
            updated = connection.execute(
                "UPDATE saved_plans SET revision = revision + 1, updated_at = ? "
                "WHERE plan_id = ? AND revision = ?",
                (generation["created_at"], plan_id, expected_revision),
            )
            if updated.rowcount != 1:
                raise SaveConflict("saved plan changed concurrently")
        return self.get_saved_plan(plan_id)

    @staticmethod
    def _karoo_export_from_row(row: sqlite3.Row) -> dict[str, Any]:
        return {
            "export_id": row["export_id"],
            "plan_id": row["plan_id"],
            "version_id": row["version_id"],
            "version_number": row["version_number"],
            "generation_id": row["generation_id"],
            "rider_id": row["rider_id"],
            "session_key": row["session_key"],
            "session_id": row["session_id"],
            "workout_id": row["workout_id"],
            "source_hash": row["source_hash"],
            "reviewed_payload": _load(row["reviewed_payload"]),
            "planned_date": row["planned_date"],
            "provenance": _load(row["provenance"]),
            "status": row["status"],
            "confirmed_at": row["confirmed_at"],
            "confirmed_revision": row["confirmed_revision"],
            "hammerhead_workout_id": row["hammerhead_workout_id"],
            "receipt": None if row["receipt"] is None else _load(row["receipt"]),
            "error_code": row["error_code"],
            "error_message": row["error_message"],
            "created_at": row["created_at"],
            "updated_at": row["updated_at"],
            "attempt_number": row["attempt_number"] if "attempt_number" in row.keys() else 1,
            "retry_of_export_id": (
                row["retry_of_export_id"] if "retry_of_export_id" in row.keys() else None
            ),
        }

    def recover_interrupted_karoo_workout_exports(self, *, now: str | None = None) -> int:
        """Mark in-flight exports unknown after a restart instead of retrying them."""
        updated_at = now or self._now()
        with self._transaction() as connection:
            table = connection.execute(
                "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'karoo_workout_exports'"
            ).fetchone()
            if table is None:
                return 0
            result = connection.execute(
                "UPDATE karoo_workout_exports SET status = 'unknown', error_code = ?, "
                "error_message = ?, updated_at = ? WHERE status = 'sending'",
                ("KAROO_EXPORT_INTERRUPTED", KAROO_INTERRUPTED_MESSAGE, updated_at),
            )
            return result.rowcount

    def get_karoo_workout_export(self, export_id: str) -> dict[str, Any] | None:
        with self._lock:
            row = self._connection.execute(
                "SELECT * FROM karoo_workout_exports WHERE export_id = ?", (export_id,)
            ).fetchone()
            return None if row is None else deepcopy(self._karoo_export_from_row(row))

    def get_karoo_workout_export_for_source(
        self,
        plan_id: str,
        version_id: str,
        generation_id: str,
        session_key: str,
        session_id: str,
        workout_id: str,
        source_hash: str,
    ) -> dict[str, Any] | None:
        with self._lock:
            row = self._connection.execute(
                "SELECT * FROM karoo_workout_exports WHERE plan_id = ? AND version_id = ? "
                "AND generation_id = ? AND session_key = ? AND session_id = ? AND workout_id = ? "
                "AND source_hash = ? ORDER BY attempt_number DESC, created_at DESC, rowid DESC LIMIT 1",
                (plan_id, version_id, generation_id, session_key, session_id, workout_id, source_hash),
            ).fetchone()
            return None if row is None else deepcopy(self._karoo_export_from_row(row))

    def get_karoo_workout_export_retry(self, failed_export_id: str) -> dict[str, Any] | None:
        with self._lock:
            row = self._connection.execute(
                "SELECT * FROM karoo_workout_exports WHERE retry_of_export_id = ? LIMIT 1",
                (failed_export_id,),
            ).fetchone()
            return None if row is None else deepcopy(self._karoo_export_from_row(row))

    def list_karoo_workout_exports(self, plan_id: str, version_id: str) -> list[dict[str, Any]]:
        with self._lock:
            rows = self._connection.execute(
                "SELECT * FROM karoo_workout_exports WHERE plan_id = ? AND version_id = ? "
                "ORDER BY created_at DESC, rowid DESC",
                (plan_id, version_id),
            ).fetchall()
            return [deepcopy(self._karoo_export_from_row(row)) for row in rows]

    @staticmethod
    def _validate_karoo_export_target(
        connection: sqlite3.Connection,
        plan_id: str,
        expected_revision: int,
        export: dict[str, Any],
    ) -> sqlite3.Row:
        plan_row = connection.execute(
            "SELECT * FROM saved_plans WHERE plan_id = ?", (plan_id,)
        ).fetchone()
        if plan_row is None:
            raise PlanNotFound(plan_id)
        if plan_row["revision"] != expected_revision:
            raise SaveConflict("saved plan revision does not match expected revision")
        if (
            export["plan_id"] != plan_id
            or export["version_id"] != plan_row["current_version_id"]
            or export["version_number"] != plan_row["current_version_number"]
            or export["rider_id"] != plan_row["rider_id"]
        ):
            raise SaveConflict("karoo export must target the current plan version")
        generation_row = connection.execute(
            "SELECT generation_id, plan_id, version_id, rider_id FROM plan_generations "
            "WHERE generation_id = ?",
            (export["generation_id"],),
        ).fetchone()
        if (
            generation_row is None
            or generation_row["plan_id"] != plan_id
            or generation_row["version_id"] != plan_row["current_version_id"]
            or generation_row["rider_id"] != plan_row["rider_id"]
        ):
            raise SaveConflict("karoo export must target a generation of the current plan version")
        return plan_row

    @staticmethod
    def _insert_karoo_workout_export(
        connection: sqlite3.Connection,
        export: dict[str, Any],
        *,
        plan_id: str,
        attempt_number: int,
        retry_of_export_id: str | None,
    ) -> None:
        connection.execute(
            "INSERT INTO karoo_workout_exports ("
            "export_id, plan_id, version_id, version_number, generation_id, rider_id, "
            "session_key, session_id, workout_id, source_hash, reviewed_payload, planned_date, "
            "provenance, status, confirmed_at, confirmed_revision, hammerhead_workout_id, receipt, "
            "error_code, error_message, created_at, updated_at, attempt_number, retry_of_export_id"
            ") VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                export["export_id"],
                plan_id,
                export["version_id"],
                export["version_number"],
                export["generation_id"],
                export["rider_id"],
                export["session_key"],
                export["session_id"],
                export["workout_id"],
                export["source_hash"],
                _dump(export["reviewed_payload"]),
                export["planned_date"],
                _dump(export["provenance"]),
                export["status"],
                export["confirmed_at"],
                export["confirmed_revision"],
                export["hammerhead_workout_id"],
                None if export["receipt"] is None else _dump(export["receipt"]),
                export["error_code"],
                export["error_message"],
                export["created_at"],
                export["updated_at"],
                attempt_number,
                retry_of_export_id,
            ),
        )

    def begin_karoo_workout_export(
        self,
        plan_id: str,
        expected_revision: int,
        *,
        export: dict[str, Any],
    ) -> dict[str, Any]:
        """Persist an initial sending export attempt and increment revision atomically."""
        with self._transaction() as connection:
            self._validate_karoo_export_target(connection, plan_id, expected_revision, export)
            try:
                self._insert_karoo_workout_export(
                    connection,
                    export,
                    plan_id=plan_id,
                    attempt_number=1,
                    retry_of_export_id=None,
                )
            except sqlite3.IntegrityError as error:
                raise SaveConflict("karoo export for this reviewed workout already exists") from error
            updated = connection.execute(
                "UPDATE saved_plans SET revision = revision + 1, updated_at = ? "
                "WHERE plan_id = ? AND revision = ?",
                (export["created_at"], plan_id, expected_revision),
            )
            if updated.rowcount != 1:
                raise SaveConflict("saved plan changed concurrently")
        return self.get_saved_plan(plan_id)

    def begin_karoo_workout_export_retry(
        self,
        plan_id: str,
        expected_revision: int,
        *,
        failed_export_id: str,
        export: dict[str, Any],
    ) -> dict[str, Any]:
        """Persist one explicit retry attempt for the latest definitively failed export."""
        with self._transaction() as connection:
            self._validate_karoo_export_target(connection, plan_id, expected_revision, export)
            failed = connection.execute(
                "SELECT * FROM karoo_workout_exports WHERE export_id = ? AND plan_id = ? "
                "AND version_id = ? AND generation_id = ? AND rider_id = ? AND session_key = ? "
                "AND session_id = ? AND workout_id = ? AND source_hash = ?",
                (
                    failed_export_id,
                    plan_id,
                    export["version_id"],
                    export["generation_id"],
                    export["rider_id"],
                    export["session_key"],
                    export["session_id"],
                    export["workout_id"],
                    export["source_hash"],
                ),
            ).fetchone()
            if failed is None:
                raise SaveConflict("failed karoo export attempt not found for this reviewed source")
            if failed["status"] != "failed":
                raise SaveConflict("only a definitively failed karoo export attempt can be retried")
            latest = connection.execute(
                "SELECT export_id FROM karoo_workout_exports WHERE plan_id = ? AND version_id = ? "
                "AND generation_id = ? AND session_key = ? AND session_id = ? AND workout_id = ? "
                "AND source_hash = ? ORDER BY attempt_number DESC, created_at DESC, rowid DESC LIMIT 1",
                (
                    plan_id,
                    export["version_id"],
                    export["generation_id"],
                    export["session_key"],
                    export["session_id"],
                    export["workout_id"],
                    export["source_hash"],
                ),
            ).fetchone()
            if latest is None or latest["export_id"] != failed_export_id:
                raise SaveConflict("only the latest failed karoo export attempt can be retried")
            existing_retry = connection.execute(
                "SELECT export_id FROM karoo_workout_exports WHERE retry_of_export_id = ?",
                (failed_export_id,),
            ).fetchone()
            if existing_retry is not None:
                raise SaveConflict("a retry for this failed karoo export attempt already exists")
            next_attempt = connection.execute(
                "SELECT COALESCE(MAX(attempt_number), 0) + 1 AS next_attempt FROM karoo_workout_exports "
                "WHERE plan_id = ? AND version_id = ? AND generation_id = ? AND session_key = ? "
                "AND session_id = ? AND workout_id = ? AND source_hash = ?",
                (
                    plan_id,
                    export["version_id"],
                    export["generation_id"],
                    export["session_key"],
                    export["session_id"],
                    export["workout_id"],
                    export["source_hash"],
                ),
            ).fetchone()
            attempt_number = int(next_attempt["next_attempt"]) if next_attempt is not None else 2
            if attempt_number < 2:
                attempt_number = 2
            try:
                self._insert_karoo_workout_export(
                    connection,
                    export,
                    plan_id=plan_id,
                    attempt_number=attempt_number,
                    retry_of_export_id=failed_export_id,
                )
            except sqlite3.IntegrityError as error:
                raise SaveConflict("a retry for this failed karoo export attempt already exists") from error
            updated = connection.execute(
                "UPDATE saved_plans SET revision = revision + 1, updated_at = ? "
                "WHERE plan_id = ? AND revision = ?",
                (export["created_at"], plan_id, expected_revision),
            )
            if updated.rowcount != 1:
                raise SaveConflict("saved plan changed concurrently")
        return self.get_saved_plan(plan_id)

    def update_karoo_workout_export(
        self,
        export_id: str,
        *,
        status: str,
        hammerhead_workout_id: str | None = None,
        receipt: dict[str, Any] | None = None,
        error_code: str | None = None,
        error_message: str | None = None,
        updated_at: str,
    ) -> dict[str, Any]:
        if status not in KAROO_EXPORT_STATUSES:
            raise StorageError("invalid karoo export status")
        with self._transaction() as connection:
            existing = connection.execute(
                "SELECT export_id FROM karoo_workout_exports WHERE export_id = ?", (export_id,)
            ).fetchone()
            if existing is None:
                raise StorageError("karoo export record not found")
            connection.execute(
                "UPDATE karoo_workout_exports SET status = ?, hammerhead_workout_id = ?, receipt = ?, "
                "error_code = ?, error_message = ?, updated_at = ? WHERE export_id = ?",
                (
                    status,
                    hammerhead_workout_id,
                    None if receipt is None else _dump(receipt),
                    error_code,
                    error_message,
                    updated_at,
                    export_id,
                ),
            )
            row = connection.execute(
                "SELECT * FROM karoo_workout_exports WHERE export_id = ?", (export_id,)
            ).fetchone()
        return deepcopy(self._karoo_export_from_row(row))

    def list_saved_plans(self) -> list[dict[str, Any]]:
        with self._lock:
            rows = self._connection.execute(
                "SELECT * FROM saved_plans ORDER BY updated_at DESC, plan_id ASC"
            ).fetchall()
            return [self._plan_summary_from_row(row) for row in rows]

    def get_saved_plan(self, plan_id: str) -> dict[str, Any]:
        with self._lock:
            row = self._plan_row(plan_id)
            if row is None:
                raise PlanNotFound(plan_id)
            return self._plan_summary_from_row(row)

    def get_plan_version(self, plan_id: str, version_number: int) -> dict[str, Any]:
        with self._lock:
            if self._plan_row(plan_id) is None:
                raise PlanNotFound(plan_id)
            row = self._version_row(plan_id, version_number)
            if row is None:
                raise PlanNotFound(f"{plan_id} version {version_number}")
            return self._version_from_row(row)


def dump_database_summary(db_path: str | os.PathLike[str] | None = None) -> dict[str, Any]:
    """Return non-sensitive table/version metadata for health/verification."""
    resolved = resolve_db_path(db_path)
    connection = _connect(resolved)
    try:
        versions = [row["version"] for row in connection.execute("SELECT version FROM schema_version ORDER BY version")]
        tables = [
            row["name"]
            for row in connection.execute(
                "SELECT name FROM sqlite_master WHERE type = 'table' AND name NOT LIKE 'sqlite_%' ORDER BY name"
            )
        ]
        return {"db_path": resolved, "schema_versions": versions, "tables": tables}
    finally:
        connection.close()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="TrainAIR SQLite storage utilities")
    parser.add_argument("--db", default=None, help="SQLite database path (defaults to TRAINAIR_DB_PATH)")
    parser.add_argument("--migrate", action="store_true", help="Apply pending numbered migrations")
    parser.add_argument("--status", action="store_true", help="Print schema versions and tables")
    args = parser.parse_args(argv)
    if args.migrate or (not args.status):
        applied = migrate_database(args.db)
        print(f"Applied migrations: {applied if applied else 'none (already up to date)'}")
    if args.status:
        print(json.dumps(dump_database_summary(args.db), sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
