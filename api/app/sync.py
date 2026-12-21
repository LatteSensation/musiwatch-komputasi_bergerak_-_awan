"""Offline-first synchronization endpoints for MusiWatch (Praktikum 3)."""
import os
from datetime import datetime
from typing import Any
from uuid import UUID

import psycopg
from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, Field
from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool

DATABASE_URL = os.environ.get("DATABASE_URL", "")
pool: ConnectionPool | None = (
    ConnectionPool(DATABASE_URL, min_size=1, max_size=10, kwargs={"row_factory": dict_row}, open=True)
    if DATABASE_URL else None
)

router = APIRouter(prefix="/v1/sync", tags=["sync"])


class Change(BaseModel):
    id: UUID
    base_version: int | None = None
    station_id: str = Field(min_length=1, max_length=100)
    officer_id: str = Field(min_length=1, max_length=100)
    ph: float | None = Field(default=None, ge=0, le=14)
    turbidity_ntu: float | None = Field(default=None, ge=0)
    temp_c: float | None = None
    note: str | None = None
    measured_at: datetime
    deleted: bool = False


class PushBatch(BaseModel):
    changes: list[Change] = Field(max_length=500)


def _db_pool() -> ConnectionPool:
    if pool is None:
        raise HTTPException(status_code=503, detail="Database is not configured")
    return pool


@router.post("/push")
def push(batch: PushBatch) -> dict[str, Any]:
    """Apply a batch atomically; UUID + base_version make retries safe."""
    db = _db_pool()
    results: list[dict[str, Any]] = []
    try:
        with db.connection() as conn:
            with conn.transaction():
                # Serialize writers so change_seq is safe as a committed pull cursor.
                conn.execute("SELECT pg_advisory_xact_lock(42)")
                for item in batch.changes:
                    current = conn.execute(
                        "SELECT version FROM measurements WHERE id = %s FOR UPDATE",
                        (item.id,),
                    ).fetchone()
                    if current is None:
                        row = conn.execute(
                            """
                            INSERT INTO measurements
                              (id, station_id, officer_id, ph, turbidity_ntu, temp_c,
                               note, measured_at, version, deleted, change_seq)
                            VALUES (%s,%s,%s,%s,%s,%s,%s,%s,1,%s,nextval('change_seq_gen'))
                            RETURNING version, change_seq
                            """,
                            (item.id, item.station_id, item.officer_id, item.ph,
                             item.turbidity_ntu, item.temp_c, item.note,
                             item.measured_at, item.deleted),
                        ).fetchone()
                        results.append({"id": str(item.id), "status": "created",
                                        "version": row["version"], "change_seq": row["change_seq"]})
                    elif item.base_version is None:
                        results.append({"id": str(item.id), "status": "duplicate",
                                        "version": current["version"]})
                    elif item.base_version == current["version"]:
                        row = conn.execute(
                            """
                            UPDATE measurements SET
                              station_id=%s, officer_id=%s, ph=%s, turbidity_ntu=%s,
                              temp_c=%s, note=%s, measured_at=%s, deleted=%s,
                              version=version+1, change_seq=nextval('change_seq_gen')
                            WHERE id=%s
                            RETURNING version, change_seq
                            """,
                            (item.station_id, item.officer_id, item.ph, item.turbidity_ntu,
                             item.temp_c, item.note, item.measured_at, item.deleted, item.id),
                        ).fetchone()
                        results.append({"id": str(item.id), "status": "updated",
                                        "version": row["version"], "change_seq": row["change_seq"]})
                    else:
                        results.append({"id": str(item.id), "status": "conflict",
                                        "server_version": current["version"]})
    except psycopg.Error as exc:
        raise HTTPException(status_code=503, detail="Database operation failed") from exc
    return {"results": results}


@router.get("/pull")
def pull(
    since: int = Query(default=0, ge=0),
    limit: int = Query(default=200, ge=1, le=500),
) -> dict[str, Any]:
    """Return all committed changes after a monotonically increasing cursor."""
    db = _db_pool()
    try:
        with db.connection() as conn:
            rows = conn.execute(
                """
                SELECT id, station_id, officer_id, ph, turbidity_ntu, temp_c,
                       note, measured_at, version, deleted, change_seq
                FROM measurements
                WHERE change_seq > %s
                ORDER BY change_seq
                LIMIT %s
                """,
                (since, limit),
            ).fetchall()
    except psycopg.Error as exc:
        raise HTTPException(status_code=503, detail="Database operation failed") from exc
    next_cursor = rows[-1]["change_seq"] if rows else since
    return {"changes": rows, "next_cursor": next_cursor, "has_more": len(rows) == limit}
