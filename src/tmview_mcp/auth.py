from __future__ import annotations

import asyncio
import time
from collections.abc import Callable
from dataclasses import dataclass

import httpx2

from tmview_mcp.config import Settings
from tmview_mcp.errors import TmviewApiError
from tmview_mcp.responses import json_object, send


@dataclass(frozen=True)
class _Token:
    value: str
    expires_at: float


class TokenProvider:
    def __init__(
        self,
        http: httpx2.AsyncClient,
        settings: Settings,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self._http = http
        self._settings = settings
        self._clock = clock
        self._lock = asyncio.Lock()
        self._token: _Token | None = None

    async def access_token(self, rejected: str | None = None) -> str:
        async with self._lock:
            if self._token is None or self._token.value == rejected or self._clock() >= self._token.expires_at:
                self._token = await self._request_token()
            return self._token.value

    async def _request_token(self) -> _Token:
        requested_at = self._clock()
        request = self._http.build_request(
            "POST",
            self._settings.token_url,
            data={
                "client_id": self._settings.client_id,
                "client_secret": self._settings.client_secret,
                "grant_type": "client_credentials",
                "scope": "uid",
            },
        )
        payload = json_object(await send(self._http, request), "EUIPO login")
        value, expires_in = payload.get("access_token"), payload.get("expires_in")
        if not isinstance(value, str) or not isinstance(expires_in, int):
            raise TmviewApiError("EUIPO login returned no access token")
        return _Token(value, requested_at + expires_in - self._settings.token_expiry_margin_seconds)
