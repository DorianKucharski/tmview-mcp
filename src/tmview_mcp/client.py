from __future__ import annotations

from collections.abc import Mapping
from typing import Any

import httpx2

from tmview_mcp.auth import TokenProvider
from tmview_mcp.config import Settings
from tmview_mcp.errors import TmviewApiError
from tmview_mcp.models import MarkImage, SearchPage
from tmview_mcp.responses import ensure_success, json_object, send

_SOURCE = "TMview"
_VIEWABLE_IMAGE_SUBTYPES = frozenset({"png", "jpeg", "gif", "webp"})


class TmviewClient:
    def __init__(self, http: httpx2.AsyncClient, settings: Settings, tokens: TokenProvider) -> None:
        self._http = http
        self._settings = settings
        self._tokens = tokens

    async def search(self, query: str, page: int, size: int) -> SearchPage:
        response = await self._get("/trademarks", params={"query": query, "page": str(page), "size": str(size)})
        return _search_page(json_object(response, _SOURCE), page)

    async def trademark(self, st13: str, language: str) -> dict[str, Any]:
        response = await self._get(f"/trademarks/{st13}", headers={"Accept-Language": language})
        record = json_object(response, _SOURCE)
        if record.get("st13") != st13:
            raise TmviewApiError(f"TMview did not return the record of {st13}")
        return record

    async def image(self, st13: str) -> MarkImage:
        response = await self._get(f"/trademarks/{st13}/image")
        ensure_success(response, _SOURCE)
        media_type = response.headers.get("Content-Type", "").partition(";")[0].strip().lower()
        subtype = media_type.removeprefix("image/").replace("jpg", "jpeg")
        if subtype not in _VIEWABLE_IMAGE_SUBTYPES:
            raise TmviewApiError(f"TMview returned {media_type or 'an unnamed type'}, which cannot be shown as an image")
        if not response.content:
            raise TmviewApiError(f"TMview returned an empty image for {st13}")
        return MarkImage(content=response.content, subtype=subtype)

    async def _get(
        self,
        path: str,
        params: Mapping[str, str] | None = None,
        headers: Mapping[str, str] | None = None,
    ) -> httpx2.Response:
        token = await self._tokens.access_token()
        response = await self._authorized_get(token, path, params, headers)
        if response.status_code != 401:
            return response
        fresh_token = await self._tokens.access_token(rejected=token)
        return await self._authorized_get(fresh_token, path, params, headers)

    async def _authorized_get(
        self,
        token: str,
        path: str,
        params: Mapping[str, str] | None,
        headers: Mapping[str, str] | None,
    ) -> httpx2.Response:
        request = self._http.build_request(
            "GET",
            f"{self._settings.api_url}{path}",
            params=params,
            headers={
                **(headers or {}),
                "Authorization": f"Bearer {token}",
                "X-IBM-Client-Id": self._settings.client_id,
            },
        )
        return await send(self._http, request)


def _search_page(payload: dict[str, Any], page: int) -> SearchPage:
    total = payload.get("totalElements")
    total_pages = payload.get("totalPages")
    trademarks = payload.get("trademarks", [])
    if not isinstance(total, int) or not isinstance(total_pages, int) or not isinstance(trademarks, list):
        raise TmviewApiError("TMview returned an incomplete search result, do not read it as an empty register")
    is_missing_expected_results = page < total_pages and not trademarks
    if is_missing_expected_results:
        raise TmviewApiError(f"TMview reported {total} results but returned none of them")
    return SearchPage(total=total, total_pages=total_pages, page=page, trademarks=trademarks)
