import time
import uuid

from fastapi import Request
from fastapi.responses import JSONResponse

from backend.app.core.logging import logger


async def log_requests(request: Request, call_next):
    request_id = str(uuid.uuid4())
    start = time.perf_counter()
    details = {
        "request_id": request_id,
        "method": request.method,
        "path": request.url.path,
    }

    try:
        response = await call_next(request)
    except Exception:
        logger.exception("Unhandled error", extra=details)
        response = JSONResponse(
            status_code=500,
            content={"detail": "Internal server error", "request_id": request_id},
        )

    details["status_code"] = response.status_code
    details["duration_ms"] = round((time.perf_counter() - start) * 1000, 2)
    logger.info("Request completed", extra=details)
    response.headers["X-Request-ID"] = request_id
    return response