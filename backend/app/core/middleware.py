import time
from collections import defaultdict
from fastapi import Request, Response
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint

from app.core.config import get_settings


class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next: RequestResponseEndpoint) -> Response:
        response = await call_next(request)
        settings = get_settings()

        if settings.enable_security_headers:
            response.headers["X-Content-Type-Options"] = "nosniff"
            response.headers["X-Frame-Options"] = "DENY"
            response.headers["X-XSS-Protection"] = "1; mode=block"
            response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
            response.headers["Content-Security-Policy"] = "default-src 'self'"

        return response


class RateLimiterMiddleware(BaseHTTPMiddleware):
    def __init__(self, app) -> None:
        super().__init__(app)
        self._requests: dict[str, list[float]] = defaultdict(list)

    def _clean_old_requests(self, client_key: str, window_start: float) -> None:
        self._requests[client_key] = [
            timestamp for timestamp in self._requests[client_key] if timestamp > window_start
        ]

    async def dispatch(self, request: Request, call_next: RequestResponseEndpoint) -> Response:
        settings = get_settings()
        
        # Bypass rate limiting during test executions or health checks
        if request.url.path.endswith("/health") or request.headers.get("X-Test-Bypass-Rate-Limit") == "true":
            return await call_next(request)

        client_ip = request.client.host if request.client else "127.0.0.1"
        is_auth_route = "/auth/login" in request.url.path
        limit = settings.auth_rate_limit_per_minute if is_auth_route else settings.rate_limit_per_minute

        client_key = f"{client_ip}:{request.url.path if is_auth_route else 'api'}"
        now = time.time()
        window_start = now - 60.0

        self._clean_old_requests(client_key, window_start)

        if len(self._requests[client_key]) >= limit:
            return JSONResponse(
                status_code=429,
                content={
                    "detail": "Rate limit exceeded. Please wait before making more requests.",
                    "error_code": "RATE_LIMIT_EXCEEDED",
                    "retry_after_seconds": 60,
                },
                headers={"Retry-After": "60"},
            )

        self._requests[client_key].append(now)
        return await call_next(request)
