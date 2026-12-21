"""JSON access logs with correlation IDs and Prometheus RED metrics."""
import json
import logging
import time
import uuid

from prometheus_fastapi_instrumentator import Instrumentator

logging.basicConfig(level=logging.INFO, format="%(message)s")
log = logging.getLogger("musiwatch")


def setup(app):
    @app.middleware("http")
    async def access_log(request, call_next):
        rid = request.headers.get("x-request-id") or str(uuid.uuid4())
        started = time.perf_counter()
        try:
            response = await call_next(request)
        except Exception:
            log.exception(json.dumps({
                "rid": rid, "method": request.method, "path": request.url.path,
                "status": 500, "duration_ms": round((time.perf_counter() - started) * 1000, 1),
            }))
            raise
        response.headers["x-request-id"] = rid
        log.info(json.dumps({
            "rid": rid, "method": request.method, "path": request.url.path,
            "status": response.status_code,
            "duration_ms": round((time.perf_counter() - started) * 1000, 1),
        }))
        return response

    Instrumentator().instrument(app).expose(app, endpoint="/metrics", include_in_schema=False)
