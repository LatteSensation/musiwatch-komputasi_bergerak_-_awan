"""MusiWatch API — P4a security and P4b observability."""
import hashlib, json, os, random, time
from datetime import datetime, timezone
import psycopg
from psycopg_pool import PoolTimeout
from fastapi import Depends, FastAPI, HTTPException, Request, Response
from fastapi.middleware.gzip import GZipMiddleware
from app.auth import current_user, router as auth_router
from app.measurements import router as measurements_router
from app.observability import setup as setup_observability
from app.stations import STATIONS
from app.sync import pool as sync_pool, router as sync_router

app = FastAPI(title="MusiWatch API - Praktik 4")
app.add_middleware(GZipMiddleware, minimum_size=1000)
app.include_router(auth_router)
app.include_router(sync_router)
app.include_router(measurements_router)
DATABASE_URL = os.environ.get("DATABASE_URL", "")

@app.get("/v1/stations")
def list_stations(request: Request, response: Response, limit: int = 50, offset: int = 0,
                  user: dict = Depends(current_user)):
    limit = max(1, min(limit, 500))
    visible = STATIONS if user.get("role") == "admin" else [s for s in STATIONS if s["region"] == user.get("region")]
    page = visible[max(0, offset):max(0, offset) + limit]
    etag = '"' + hashlib.sha256(json.dumps(page, sort_keys=True).encode()).hexdigest()[:16] + '"'
    if request.headers.get("if-none-match") == etag:
        return Response(status_code=304, headers={"ETag": etag, "Cache-Control": "private, max-age=60"})
    response.headers["ETag"] = etag
    response.headers["Cache-Control"] = "private, max-age=60"
    return {"items": page, "next_offset": offset + limit if offset + limit < len(visible) else None}

@app.get("/v1/flaky")
def flaky(user: dict = Depends(current_user)):
    if random.random() < 0.3:
        return Response(status_code=503)
    time.sleep(random.uniform(0.05, 0.4))
    return {"ok": True, "ts": datetime.now(timezone.utc).isoformat()}

@app.get("/health/live")
def live():
    return {"status": "alive"}

@app.get("/health/ready")
def ready():
    if not DATABASE_URL or sync_pool is None:
        raise HTTPException(status_code=503, detail="database is not configured")
    try:
        with sync_pool.connection() as conn:
            conn.execute("SELECT 1")
    except (psycopg.Error, PoolTimeout) as exc:
        raise HTTPException(status_code=503, detail="database is unavailable") from exc
    return {"status": "ready", "db_configured": True}

setup_observability(app)
