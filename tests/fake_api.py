from __future__ import annotations

from collections.abc import Callable
from typing import Any

import httpx2

from tmview_mcp.config import Settings

SETTINGS = Settings.from_environment(
    "sandbox",
    {"TMVIEW_CLIENT_ID": "client-id", "TMVIEW_CLIENT_SECRET": "client-secret"},
)
WHITE_WINE = {
    "st13": "EM500000018116511",
    "registrationOffice": "EM",
    "applicationNumber": "014349989",
    "markFeature": "WORD",
    "status": "REGISTERED",
}

Reply = Callable[[httpx2.Request], httpx2.Response]


class FakeApi:
    def __init__(self, *replies: Reply, expires_in: int = 28800) -> None:
        self._replies = list(replies)
        self._expires_in = expires_in
        self.token_requests: list[httpx2.Request] = []
        self.api_requests: list[httpx2.Request] = []

    def transport(self) -> httpx2.MockTransport:
        return httpx2.MockTransport(self._handle)

    def _handle(self, request: httpx2.Request) -> httpx2.Response:
        if str(request.url) == SETTINGS.token_url:
            self.token_requests.append(request)
            token = f"token-{len(self.token_requests)}"
            return httpx2.Response(200, json={"access_token": token, "expires_in": self._expires_in})
        self.api_requests.append(request)
        return self._replies.pop(0)(request)


def json_reply(payload: Any, status: int = 200, headers: dict[str, str] | None = None) -> Reply:
    return lambda _: httpx2.Response(status, json=payload, headers=headers)


def search_reply(*trademarks: dict[str, Any], total: int | None = None, total_pages: int | None = None) -> Reply:
    count = len(trademarks) if total is None else total
    pages = min(count, 1) if total_pages is None else total_pages
    return json_reply({"trademarks": list(trademarks), "totalElements": count, "totalPages": pages, "page": 0})
