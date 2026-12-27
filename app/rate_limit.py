import hashlib
import os
import time
import threading

from collections import defaultdict, deque

from fastapi import Request
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware


class RateLimitMiddleware(BaseHTTPMiddleware):

    def __init__(self, app):
        super().__init__(app)

        self.window_seconds = 60

        self.user_limit = int(
            os.getenv("RATE_LIMIT_USER", "60")
        )

        self.ip_limit = int(
            os.getenv("RATE_LIMIT_IP", "300")
        )

        self.requests = defaultdict(deque)
        self.lock = threading.Lock()

    def get_user_key(self, request: Request):
        api_key = request.headers.get("X-User-Key")

        if not api_key:
            return None

        return hashlib.sha256(
            api_key.encode("utf-8")
        ).hexdigest()

    def get_client_ip(self, request: Request):
        if request.client:
            return request.client.host

        return "unknown"

    def is_rate_limited(
        self,
        bucket: str,
        limit: int,
        current_time: float
    ):
        timestamps = self.requests[bucket]

        while (
            timestamps
            and current_time - timestamps[0] >= self.window_seconds
        ):
            timestamps.popleft()

        if len(timestamps) >= limit:
            return True

        timestamps.append(current_time)

        return False

    async def dispatch(self, request: Request, call_next):

        # Health and documentation endpoints are excluded.
        excluded_paths = {
            "/",
            "/health",
            "/docs",
            "/redoc",
            "/openapi.json"
        }

        if request.url.path in excluded_paths:
            return await call_next(request)

        current_time = time.monotonic()

        client_ip = self.get_client_ip(request)

        user_key = self.get_user_key(request)

        with self.lock:

            # Always enforce an IP-level limit.
            ip_limited = self.is_rate_limited(
                f"ip:{client_ip}",
                self.ip_limit,
                current_time
            )

            if ip_limited:
                return JSONResponse(
                    status_code=429,
                    content={
                        "detail": "Too many requests. Try again later."
                    },
                    headers={"Retry-After": "60"}
                )

            # Also enforce a per-API-key limit.
            if user_key:
                user_limited = self.is_rate_limited(
                    f"user:{user_key}",
                    self.user_limit,
                    current_time
                )

                if user_limited:
                    return JSONResponse(
                        status_code=429,
                        content={
                            "detail": "User rate limit exceeded. Try again later."
                        },
                        headers={"Retry-After": "60"}
                    )

        return await call_next(request)