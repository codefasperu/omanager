from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse, Response


class SameOriginMiddleware(BaseHTTPMiddleware):
    def __init__(self, app, allowed_origin: str) -> None:
        super().__init__(app)
        self.allowed_origin = allowed_origin

    async def dispatch(self, request: Request, call_next) -> Response:
        if request.method in {"POST", "PUT", "PATCH", "DELETE"}:
            origin = request.headers.get("origin", "").rstrip("/")
            if origin != self.allowed_origin:
                return JSONResponse({"detail": "Invalid request origin"}, status_code=403)
        return await call_next(request)
