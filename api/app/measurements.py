"""Protected measurement reads and the P4b summary endpoint."""
import os
from fastapi import APIRouter, Depends, HTTPException, Query
from psycopg.rows import dict_row

from .auth import current_user, require_station_access
from .stations import STATIONS_BY_ID
from .sync import pool

router = APIRouter(prefix="/v1/stations", tags=["measurements"])
SUMMARY_MODE = os.environ.get("SUMMARY_MODE", "n1")


def station_or_404(station_id: str) -> dict:
    station = STATIONS_BY_ID.get(station_id)
    if station is None:
        raise HTTPException(404, "stasiun tidak ditemukan")
    return station


@router.get("/{station_id}/measurements")
def list_measurements(station_id: str, limit: int = 100, user: dict = Depends(current_user)):
    station = station_or_404(station_id)
    require_station_access(station["region"], user)
    limit = max(1, min(limit, 500))
    with pool.connection() as conn:
        rows = conn.cursor(row_factory=dict_row).execute(
            """SELECT id, station_id, officer_id, ph, turbidity_ntu, temp_c, note,
                      measured_at, version, deleted
               FROM measurements
               WHERE station_id = %s AND NOT deleted
               ORDER BY measured_at DESC LIMIT %s""",
            (station_id, limit),
        ).fetchall()
    return {"station_id": station_id, "items": rows}


def _summary_n1(station_id: str, days: int) -> list[dict]:
    out = []
    with pool.connection() as conn:
        for d in range(days):
            row = conn.execute(
                """SELECT avg(ph) AS avg_ph, max(turbidity_ntu) AS max_ntu, count(*) AS n
                   FROM measurements
                   WHERE station_id = %s
                     AND measured_at >= date_trunc('day', now()) - make_interval(days => %s)
                     AND measured_at < date_trunc('day', now()) - make_interval(days => %s)
                                      + interval '1 day'""",
                (station_id, d, d),
            ).fetchone()
            out.append({"day_offset": d, **row})
    return out


def _summary_groupby(station_id: str, days: int) -> list[dict]:
    with pool.connection() as conn:
        rows = conn.execute(
            """SELECT (current_date - measured_at::date)::int AS day_offset,
                      avg(ph) AS avg_ph, max(turbidity_ntu) AS max_ntu, count(*) AS n
               FROM measurements
               WHERE station_id = %s
                 AND measured_at >= date_trunc('day', now()) - make_interval(days => %s)
                 AND measured_at < date_trunc('day', now()) + interval '1 day'
               GROUP BY 1 ORDER BY 1""",
            (station_id, days),
        ).fetchall()
    return rows


@router.get("/{station_id}/summary")
def summary(
    station_id: str,
    days: int = Query(default=30, ge=1, le=90),
    user: dict = Depends(current_user),
):
    station = station_or_404(station_id)
    require_station_access(station["region"], user)
    if SUMMARY_MODE == "groupby":
        return _summary_groupby(station_id, days)
    return _summary_n1(station_id, days)
