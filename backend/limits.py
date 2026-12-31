"""Bounded, single-process throttles for the single-worker API."""
from collections import deque
from threading import Lock
from time import monotonic

from fastapi import HTTPException, Request

_lock = Lock()
_windows = {}


def limit(key: tuple, maximum: int, seconds: int = 60):
    now = monotonic()
    with _lock:
        if len(_windows) >= 4096:
            for old in [k for k, v in _windows.items() if v[-1] <= now]:
                del _windows[old]
            if key not in _windows and len(_windows) >= 4096:
                raise HTTPException(429, "Please try again later.")
        times = _windows.setdefault(key, deque())
        while times and times[0] <= now:
            times.popleft()
        if len(times) >= maximum:
            raise HTTPException(429, "Please try again later.")
        times.append(now + seconds)


def public_limit(request: Request):
    host = request.client.host if request.client else "unknown"
    route = request.scope["route"].path
    maximum = {"/api/auth/login": 20, "/api/auth/signup": 10,
               "/api/bot/request-otp": 10, "/api/bot/status": 60}.get(route, 30)
    limit((route, host), maximum)
