from __future__ import annotations

from typing import Any

import httpx2

from tmview_mcp.errors import TmviewApiError

_HINTS = {
    401: "check TMVIEW_CLIENT_ID and TMVIEW_CLIENT_SECRET",
    403: "check that the EUIPO app has an approved TMview Search subscription",
    404: "no such record",
    429: "the rate limit of the EUIPO plan is used up",
}


async def send(http: httpx2.AsyncClient, request: httpx2.Request) -> httpx2.Response:
    try:
        return await http.send(request)
    except httpx2.RequestError as error:
        raise TmviewApiError(f"{request.url.host} is unreachable: {type(error).__name__}") from error


def json_object(response: httpx2.Response, source: str) -> dict[str, Any]:
    ensure_success(response, source)
    payload = _parsed(response)
    if not isinstance(payload, dict):
        raise TmviewApiError(f"{source} did not return a JSON object, nothing was retrieved")
    return payload


def ensure_success(response: httpx2.Response, source: str) -> None:
    if response.is_success:
        return
    reasons = [_HINTS.get(response.status_code), _problem_detail(response), _retry_after(response)]
    raise TmviewApiError(". ".join([f"{source} failed with HTTP {response.status_code}", *filter(None, reasons)]))


def _problem_detail(response: httpx2.Response) -> str | None:
    problem = _parsed(response)
    if not isinstance(problem, dict):
        return None
    errors = problem.get("errors")
    listed_errors = errors if isinstance(errors, list) else []
    details = [error.get("detail") or error.get("details") for error in listed_errors if isinstance(error, dict)]
    return ". ".join(str(text) for text in [problem.get("detail"), *details] if text) or None


def _retry_after(response: httpx2.Response) -> str | None:
    value = response.headers.get("Retry-After")
    return f"Retry after: {value}" if value else None


def _parsed(response: httpx2.Response) -> Any:
    try:
        return response.json()
    except ValueError:
        return None
