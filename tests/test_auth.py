from __future__ import annotations

import asyncio
import unittest
from urllib.parse import parse_qs

import httpx2

from tests.fake_api import SETTINGS, FakeApi
from tmview_mcp.auth import TokenProvider
from tmview_mcp.errors import TmviewApiError


class TestTokenProvider(unittest.IsolatedAsyncioTestCase):
    async def test_parallel_calls_share_one_login(self) -> None:
        api = FakeApi()
        async with httpx2.AsyncClient(transport=api.transport()) as http:
            tokens = TokenProvider(http, SETTINGS)
            values = await asyncio.gather(*(tokens.access_token() for _ in range(5)))
        self.assertEqual({"token-1"}, set(values))
        self.assertEqual(1, len(api.token_requests))

    async def test_token_is_renewed_before_it_expires(self) -> None:
        api = FakeApi(expires_in=100)
        times = iter([0.0, 39.0, 41.0, 41.0])
        async with httpx2.AsyncClient(transport=api.transport()) as http:
            tokens = TokenProvider(http, SETTINGS, clock=lambda: next(times))
            values = [await tokens.access_token() for _ in range(3)]
        self.assertEqual(["token-1", "token-1", "token-2"], values)

    async def test_login_uses_client_credentials(self) -> None:
        api = FakeApi()
        async with httpx2.AsyncClient(transport=api.transport()) as http:
            await TokenProvider(http, SETTINGS).access_token()
        form = parse_qs(api.token_requests[0].content.decode())
        self.assertEqual(["client_credentials"], form["grant_type"])
        self.assertEqual(["uid"], form["scope"])

    async def test_rejected_login_error_does_not_contain_the_secret(self) -> None:
        transport = httpx2.MockTransport(lambda _: httpx2.Response(401, json={"error": "invalid_client"}))
        async with httpx2.AsyncClient(transport=transport) as http:
            with self.assertRaisesRegex(TmviewApiError, "TMVIEW_CLIENT_SECRET") as caught:
                await TokenProvider(http, SETTINGS).access_token()
        self.assertNotIn(SETTINGS.client_secret, str(caught.exception))


if __name__ == "__main__":
    unittest.main()
