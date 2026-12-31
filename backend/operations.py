"""HTTP health probes and fixed-field operational events."""
import json
import logging
from datetime import datetime, timezone
from time import perf_counter
from uuid import uuid4

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from database import engine

router = APIRouter(prefix="/health", include_in_schema=False)
events = logging.getLogger("academicflow.http")
events.setLevel(logging.INFO)
events.propagate = False
events.addHandler(logging.StreamHandler())


@router.get("/live")
async def live():
    return {"status": "live"}


@router.get("/ready")
def ready():
    with engine.connect() as connection:
        connection.execute(text("SELECT 1")).scalar_one()
    return {"status": "ready"}


async def monitor_request(request: Request, call_next):
    started = perf_counter()
    request_id = uuid4().hex
    failure = None
    try:
        response = await call_next(request)
    except SQLAlchemyError:
        failure = "database"
        response = JSONResponse({"detail": "Database unavailable."}, status_code=503)
    except Exception:
        # Do not send exception text, SQL, provider responses or inputs to logs.
        failure = "application"
        response = JSONResponse({"detail": "Request could not be completed."}, status_code=500)

    response.headers["Cache-Control"] = "no-store"
    response.headers["X-Request-ID"] = request_id
    # Use the registered path template only. Neither the raw URL nor any
    # incoming identifier, header, query, name or form field belongs here.
    route = getattr(request.scope.get("route"), "path", "unmatched")
    if route not in ("/health/live", "/health/ready") or response.status_code >= 400:
        method = request.method if request.method in {"GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS", "HEAD"} else "OTHER"
        event = {
            "event": "http",
            "time": datetime.now(timezone.utc).isoformat(timespec="milliseconds"),
            "request_id": request_id,
            "method": method,
            "route": route,
            "status": response.status_code,
            "duration_ms": round((perf_counter() - started) * 1000, 1),
        }
        if failure:
            event["failure"] = failure
        events.log(logging.ERROR if response.status_code >= 500 else logging.INFO, json.dumps(event))
    return response
