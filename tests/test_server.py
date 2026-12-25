from __future__ import annotations

import base64
import unittest
from typing import Any

import httpx2
from mcp import Client

from tests.fake_api import SETTINGS, WHITE_WINE, FakeApi, json_reply, search_reply
from tmview_mcp.server import build_server


async def _call_tool(api: FakeApi, name: str, arguments: dict[str, Any]) -> Any:
    async with Client(build_server(SETTINGS, api.transport())) as client:
        return await client.call_tool(name, arguments)


class TestServer(unittest.IsolatedAsyncioTestCase):
    async def test_every_tool_is_read_only(self) -> None:
        async with Client(build_server(SETTINGS, FakeApi().transport())) as client:
            tools = (await client.list_tools()).tools
        self.assertEqual(
            {"search_trademarks", "get_trademark", "get_trademark_image"},
            {tool.name for tool in tools},
        )
        self.assertTrue(all(tool.annotations and tool.annotations.read_only_hint for tool in tools))

    async def test_search_reports_scope_next_to_results(self) -> None:
        result = await _call_tool(FakeApi(search_reply(WHITE_WINE)), "search_trademarks", {"name": "wine"})
        report = result.structured_content
        self.assertEqual("sandbox", report["environment"])
        self.assertEqual(SETTINGS.coverage, report["coverage"])
        self.assertEqual([WHITE_WINE], report["trademarks"])

    async def test_search_returns_only_live_marks_by_default(self) -> None:
        api = FakeApi(search_reply())
        await _call_tool(api, "search_trademarks", {"name": "wine"})
        self.assertIn("status=in=(FILED,REGISTERED)", api.api_requests[0].url.params["query"])

    async def test_search_without_filters_does_not_use_the_api(self) -> None:
        api = FakeApi()
        result = await _call_tool(api, "search_trademarks", {"statuses": ["ENDED"]})
        self.assertTrue(result.is_error)
        self.assertEqual([], api.api_requests)

    async def test_filters_that_can_never_match_do_not_use_the_api(self) -> None:
        cases = {
            "EU": {"name": "wine", "offices": ["EU"]},
            "UK": {"name": "wine", "countries": ["UK"]},
            "2024-01-01": {"name": "wine", "applied_from": "2024-01-01", "applied_to": "2023-01-01"},
        }
        for offending_value, arguments in cases.items():
            with self.subTest(offending_value):
                api = FakeApi()
                result = await _call_tool(api, "search_trademarks", arguments)
                self.assertTrue(result.is_error)
                self.assertIn(offending_value, result.content[0].text)
                self.assertEqual([], api.api_requests)

    async def test_api_failure_is_a_tool_error_and_not_an_empty_result(self) -> None:
        result = await _call_tool(FakeApi(json_reply({}, 403)), "search_trademarks", {"name": "wine"})
        self.assertTrue(result.is_error)
        self.assertIn("subscription", result.content[0].text)

    async def test_identifier_cannot_change_the_path(self) -> None:
        api = FakeApi()
        result = await _call_tool(api, "get_trademark", {"st13": "EM5/../../x"})
        self.assertTrue(result.is_error)
        self.assertEqual([], api.api_requests)

    async def test_image_is_returned_as_image_content(self) -> None:
        api = FakeApi(lambda _: httpx2.Response(200, content=b"png", headers={"Content-Type": "image/png"}))
        result = await _call_tool(api, "get_trademark_image", {"st13": "EM500000018116511"})
        self.assertEqual("image/png", result.content[0].mime_type)
        self.assertEqual(b"png", base64.b64decode(result.content[0].data))


if __name__ == "__main__":
    unittest.main()
