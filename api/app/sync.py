"""Offline-first synchronization with authentication and region authorization."""
import os
from datetime import datetime
from typing import Any
from uuid import UUID
import psycopg
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool, PoolTimeout
from .auth import current_user
from .stations import STATIONS_BY_ID, station_ids_in_region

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
    officer_id: str | None = None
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
        raise HTTPException(503, detail="Database is not configured")
    return pool

@router.post("/push")
def push(batch: PushBatch, user: dict = Depends(current_user)) -> dict[str, Any]:
    db = _db_pool()
    results = []
    try:
        with db.connection() as conn:
            with conn.transaction():
                conn.execute("SELECT pg_advisory_xact_lock(42)")
                for item in batch.changes:
                    station = STATIONS_BY_ID.get(item.station_id)
                    if station is None:
                        results.append({"id": str(item.id), "status": "invalid_station"})
                        continue
                    if user.get("role") != "admin" and station["region"] != user.get("region"):
                        results.append({"id": str(item.id), "status": "forbidden"})
                        continue
                    current = conn.execute("SELECT version, station_id FROM measurements WHERE id = %s FOR UPDATE", (item.id,)).fetchone()
                    if current is None:
                        row = conn.execute(
                            """INSERT INTO measurements
                            (id, station_id, officer_id, ph, turbidity_ntu, temp_c, note, measured_at, version, deleted, change_seq)
                            VALUES (%s,%s,%s,%s,%s,%s,%s,%s,1,%s,nextval('change_seq_gen'))
                            RETURNING version, change_seq""",
                            (item.id, item.station_id, user["sub"], item.ph, item.turbidity_ntu,
                             item.temp_c, item.note, item.measured_at, item.deleted),
                        ).fetchone()
                        results.append({"id": str(item.id), "status": "created", "version": row["version"], "change_seq": row["change_seq"]})
                    elif user.get("role") != "admin" and (
                        STATIONS_BY_ID.get(current["station_id"]) is None
                        or STATIONS_BY_ID[current["station_id"]]["region"] != user.get("region")
                        or current["station_id"] != item.station_id
                    ):
                        # Check the stored object too; a foreign UUID must not be taken over
                        # by submitting an in-region station_id in the request body.
                        results.append({"id": str(item.id), "status": "forbidden"})
                    elif current["station_id"] != item.station_id:
                        results.append({"id": str(item.id), "status": "forbidden"})
                    elif item.base_version is None:
                        results.append({"id": str(item.id), "status": "duplicate", "version": current["version"]})
                    elif item.base_version == current["version"]:
                        row = conn.execute(
                            """UPDATE measurements SET station_id=%s, officer_id=%s, ph=%s, turbidity_ntu=%s,
                            temp_c=%s, note=%s, measured_at=%s, deleted=%s, version=version+1,
                            change_seq=nextval('change_seq_gen') WHERE id=%s RETURNING version, change_seq""",
                            (item.station_id, user["sub"], item.ph, item.turbidity_ntu, item.temp_c,
                             item.note, item.measured_at, item.deleted, item.id),
                        ).fetchone()
                        results.append({"id": str(item.id), "status": "updated", "version": row["version"], "change_seq": row["change_seq"]})
                    else:
                        results.append({"id": str(item.id), "status": "conflict", "server_version": current["version"]})
    except (psycopg.Error, PoolTimeout) as exc:
        raise HTTPException(503, detail="Database operation failed") from exc
    return {"results": results}

@router.get("/pull")
def pull(since: int = Query(default=0, ge=0), limit: int = Query(default=200, ge=1, le=500),
         user: dict = Depends(current_user)) -> dict[str, Any]:
    db = _db_pool()
    try:
        with db.connection() as conn:
            if user.get("role") == "admin":
                rows = conn.execute("SELECT * FROM measurements WHERE change_seq > %s ORDER BY change_seq LIMIT %s", (since, limit)).fetchall()
            else:
                rows = conn.execute(
                    """SELECT * FROM measurements WHERE change_seq > %s AND station_id = ANY(%s)
                    ORDER BY change_seq LIMIT %s""",
                    (since, station_ids_in_region(user["region"]), limit),
                ).fetchall()
    except psycopg.Error as exc:
        raise HTTPException(503, detail="Database operation failed") from exc
    cursor = rows[-1]["change_seq"] if rows else since
    return {"changes": rows, "next_cursor": cursor, "has_more": len(rows) == limit}
