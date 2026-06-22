from __future__ import annotations

import os
from secrets import compare_digest

from fastapi import Request
from fastapi.responses import JSONResponse


CONTROL_TOKEN_ENV = "ASIMON_CONTROL_TOKEN"
PUBLIC_PREFIXES = ("/static/",)
PUBLIC_PATHS = {"/", "/favicon.ico"}


async def control_plane_auth_middleware(request: Request, call_next):
    token = os.getenv(CONTROL_TOKEN_ENV, "").strip()
    if not token or _is_public_path(request.url.path):
        return await call_next(request)

    scheme, _, value = request.headers.get("authorization", "").partition(" ")
    if scheme.lower() != "bearer" or not value or not compare_digest(value, token):
        return JSONResponse(
            {"detail": "Missing or invalid control-plane bearer token"},
            status_code=401,
            headers={"WWW-Authenticate": "Bearer"},
        )
    return await call_next(request)


def _is_public_path(path: str) -> bool:
    return path in PUBLIC_PATHS or any(path.startswith(prefix) for prefix in PUBLIC_PREFIXES)
