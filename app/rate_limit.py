import hashlib
import os
import threading
import time
from collections import defaultdict, deque

from fastapi import Request
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware


def _positive_env_int(name: str, default: int, maximum: int = 1_000_000) -> int:
    """Read a bounded positive integer without crashing application startup."""
    try:
        value = int(os.getenv(name, str(default)))
    except (TypeError, ValueError):
        value = default
    return min(max(value, 1), maximum)


class RateLimitMiddleware(BaseHTTPMiddleware):
    """Per-process sliding-window limits by client IP and user API key.

    This is suitable for local development and a single worker only. A
    multi-worker or multi-instance deployment needs a shared store such as
    Redis so every worker enforces the same counters.
    """

    def __init__(self, app):
        super().__init__(app)
        self.window_seconds = 60
        self.user_limit = _positive_env_int("RATE_LIMIT_USER", 60)
        self.ip_limit = _positive_env_int("RATE_LIMIT_IP", 300)
        self.requests = defaultdict(deque)
        self.lock = threading.Lock()

    @staticmethod
    def get_user_key(request: Request):
        api_key = request.headers.get("X-User-Key")
        if not api_key:
            return None
        # Hash the credential before using it as an in-memory bucket key.
        return hashlib.sha256(api_key.encode("utf-8")).hexdigest()

    @staticmethod
    def get_client_ip(request: Request):
        # Do not trust X-Forwarded-For directly; configure trusted proxy
        # handling at the ASGI server/reverse proxy when deployed behind one.
        if request.client:
            return request.client.host
        return "unknown"

    def is_rate_limited(self, bucket, limit, current_time):
        timestamps = self.requests[bucket]
        while timestamps and current_time - timestamps[0] >= self.window_seconds:
            timestamps.popleft()
        if len(timestamps) >= limit:
            return True
        timestamps.append(current_time)
        return False

    async def dispatch(self, request: Request, call_next):
        excluded_paths = {"/", "/health", "/docs", "/redoc", "/openapi.json"}
        if request.url.path in excluded_paths:
            return await call_next(request)

        current_time = time.monotonic()
        client_ip = self.get_client_ip(request)
        user_key = self.get_user_key(request)

        with self.lock:
            # Remove expired buckets so the in-memory store does not grow forever.
            for bucket in list(self.requests.keys()):
                timestamps = self.requests[bucket]
                while timestamps and current_time - timestamps[0] >= self.window_seconds:
                    timestamps.popleft()
                if not timestamps:
                    del self.requests[bucket]

            if self.is_rate_limited(f"ip:{client_ip}", self.ip_limit, current_time):
                return JSONResponse(
                    status_code=429,
                    content={"detail": "Too many requests. Try again later."},
                    headers={"Retry-After": str(self.window_seconds)},
                )

            if user_key and self.is_rate_limited(f"user:{user_key}", self.user_limit, current_time):
                return JSONResponse(
                    status_code=429,
                    content={"detail": "User rate limit exceeded. Try again later."},
                    headers={"Retry-After": str(self.window_seconds)},
                )

        return await call_next(request)
