from __future__ import annotations

import unittest
from typing import Any

import httpx2

from tests.fake_api import SETTINGS, WHITE_WINE, FakeApi, json_reply, search_reply
from tmview_mcp.auth import TokenProvider
from tmview_mcp.client import TmviewClient
from tmview_mcp.errors import TmviewApiError


async def _call(api: FakeApi, method: str, *arguments: Any) -> Any:
    async with httpx2.AsyncClient(transport=api.transport()) as http:
        client = TmviewClient(http, SETTINGS, TokenProvider(http, SETTINGS))
        return await getattr(client, method)(*arguments)


class TestTmviewClient(unittest.IsolatedAsyncioTestCase):
    async def test_search_sends_query_paging_and_credentials(self) -> None:
        api = FakeApi(search_reply(WHITE_WINE))
        found = await _call(api, "search", 'name=="A & B"', 0, 20)
        request = api.api_requests[0]
        self.assertEqual({"query": 'name=="A & B"', "page": "0", "size": "20"}, dict(request.url.params))
        self.assertEqual("Bearer token-1", request.headers["Authorization"])
        self.assertEqual("client-id", request.headers["X-IBM-Client-Id"])
        self.assertEqual([WHITE_WINE], found.trademarks)

    async def test_empty_register_is_a_valid_result(self) -> None:
        found = await _call(FakeApi(search_reply()), "search", "q", 0, 20)
        self.assertEqual((0, []), (found.total, found.trademarks))

    async def test_page_after_the_last_one_is_a_valid_result(self) -> None:
        found = await _call(FakeApi(search_reply(total=5, total_pages=1)), "search", "q", 1, 20)
        self.assertEqual([], found.trademarks)

    async def test_html_with_status_200_is_an_error(self) -> None:
        api = FakeApi(lambda _: httpx2.Response(200, html="<title>Request Rejected</title>"))
        with self.assertRaisesRegex(TmviewApiError, "nothing was retrieved"):
            await _call(api, "search", "q", 0, 20)

    async def test_search_without_totals_is_an_error(self) -> None:
        with self.assertRaisesRegex(TmviewApiError, "incomplete"):
            await _call(FakeApi(json_reply({"trademarks": []})), "search", "q", 0, 20)

    async def test_search_with_total_but_no_items_is_an_error(self) -> None:
        with self.assertRaisesRegex(TmviewApiError, "none of them"):
            await _call(FakeApi(search_reply(total=5, total_pages=1)), "search", "q", 0, 20)

    async def test_rejected_token_is_replaced_once(self) -> None:
        api = FakeApi(json_reply({}, 401), search_reply(WHITE_WINE))
        await _call(api, "search", "q", 0, 20)
        self.assertEqual("Bearer token-2", api.api_requests[1].headers["Authorization"])

    async def test_second_rejection_is_an_error(self) -> None:
        api = FakeApi(json_reply({}, 401), json_reply({}, 401))
        with self.assertRaisesRegex(TmviewApiError, "HTTP 401"):
            await _call(api, "search", "q", 0, 20)
        self.assertEqual(2, len(api.api_requests))

    async def test_rate_limit_error_says_when_to_retry(self) -> None:
        api = FakeApi(json_reply({}, 429, {"Retry-After": "3600"}))
        with self.assertRaisesRegex(TmviewApiError, "rate limit.*Retry after: 3600"):
            await _call(api, "search", "q", 0, 20)

    async def test_bad_query_error_keeps_the_api_explanation(self) -> None:
        problem = {"detail": "Malformed", "errors": [{"detail": "Unknown operator: =o=", "parameter": "query"}]}
        with self.assertRaisesRegex(TmviewApiError, "Malformed. Unknown operator: =o="):
            await _call(FakeApi(json_reply(problem, 400)), "search", "q", 0, 20)

    async def test_network_failure_is_an_error(self) -> None:
        def fail(request: httpx2.Request) -> httpx2.Response:
            raise httpx2.ConnectTimeout("", request=request)

        with self.assertRaisesRegex(TmviewApiError, "unreachable: ConnectTimeout"):
            await _call(FakeApi(fail), "search", "q", 0, 20)

    async def test_trademark_is_requested_in_the_given_language(self) -> None:
        api = FakeApi(json_reply(WHITE_WINE))
        self.assertEqual(WHITE_WINE, await _call(api, "trademark", "EM500000018116511", "pl"))
        self.assertEqual("/tmview-search/trademarks/EM500000018116511", api.api_requests[0].url.path)
        self.assertEqual("pl", api.api_requests[0].headers["Accept-Language"])

    async def test_success_without_the_requested_record_is_an_error(self) -> None:
        for payload in ({}, {"title": "General error", "status": 500}):
            with self.subTest(payload), self.assertRaisesRegex(TmviewApiError, "did not return the record"):
                await _call(FakeApi(json_reply(payload)), "trademark", "EM500000018116511", "en")

    async def test_empty_image_is_an_error(self) -> None:
        api = FakeApi(lambda _: httpx2.Response(200, content=b"", headers={"Content-Type": "image/png"}))
        with self.assertRaisesRegex(TmviewApiError, "empty image"):
            await _call(api, "image", "EM500000018116511")

    async def test_malformed_problem_still_reports_the_status(self) -> None:
        with self.assertRaisesRegex(TmviewApiError, "HTTP 500"):
            await _call(FakeApi(json_reply({"errors": 5}, 500)), "search", "q", 0, 20)

    async def test_image_type_comes_from_the_response(self) -> None:
        api = FakeApi(lambda _: httpx2.Response(200, content=b"jpg", headers={"Content-Type": "image/jpg; q=1"}))
        image = await _call(api, "image", "EM500000018116511")
        self.assertEqual((b"jpg", "jpeg"), (image.content, image.subtype))

    async def test_image_that_cannot_be_shown_is_an_error(self) -> None:
        api = FakeApi(lambda _: httpx2.Response(200, content=b"x", headers={"Content-Type": "image/tiff"}))
        with self.assertRaisesRegex(TmviewApiError, "image/tiff"):
            await _call(api, "image", "EM500000018116511")


if __name__ == "__main__":
    unittest.main()
