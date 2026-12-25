from __future__ import annotations

from collections.abc import AsyncIterator, Iterator
from contextlib import asynccontextmanager, contextmanager
from datetime import date
from typing import Annotated, Any

import httpx2
from mcp.server import MCPServer
from mcp.server.mcpserver import Context, Image
from mcp.server.mcpserver.exceptions import ToolError
from mcp.types import ToolAnnotations
from pydantic import Field

from tmview_mcp.auth import TokenProvider
from tmview_mcp.client import TmviewClient
from tmview_mcp.config import Settings
from tmview_mcp.errors import TmviewApiError
from tmview_mcp.models import NameMatch, SearchCriteria, SearchReport, Status
from tmview_mcp.query import build_query

_READ_ONLY = ToolAnnotations(read_only_hint=True, open_world_hint=True)
_LIVE_STATUSES: tuple[Status, ...] = ("FILED", "REGISTERED")

OfficeCode = Annotated[str, Field(pattern=r"^[A-Z]{2}$")]
NiceClass = Annotated[int, Field(ge=0, le=45)]
SearchText = Annotated[str, Field(min_length=1, max_length=500, pattern=r"\S")]
St13 = Annotated[
    str,
    Field(pattern=r"^[A-Z]{2}[A-Z0-9]+$", description="The st13 identifier from a search result"),
]


def build_server(settings: Settings, transport: httpx2.AsyncBaseTransport | None = None) -> MCPServer:
    @asynccontextmanager
    async def lifespan(_: MCPServer) -> AsyncIterator[TmviewClient]:
        async with httpx2.AsyncClient(timeout=settings.timeout_seconds, transport=transport) as http:
            yield TmviewClient(http, settings, TokenProvider(http, settings))

    server = MCPServer("tmview", instructions=settings.instructions, lifespan=lifespan, log_level="WARNING")

    @server.tool(
        description="Search trade marks by name, owner, Nice class, country, office, status or application date. "
        "Returns live marks (FILED and REGISTERED) unless statuses says otherwise.",
        annotations=_READ_ONLY,
    )
    async def search_trademarks(
        ctx: Context[TmviewClient],
        name: Annotated[
            SearchText | None,
            Field(description="Words in the mark. The characters * and ? work as wildcards"),
        ] = None,
        name_match: Annotated[
            NameMatch,
            Field(description="exact: the whole name, contains: a part of it, similar: fuzzy match"),
        ] = "contains",
        applicant: Annotated[SearchText | None, Field(description="Part of the owner's name")] = None,
        nice_classes: Annotated[
            list[NiceClass] | None,
            Field(description="Marks in any of these classes, for example 9 and 42 for software. "
                "Class 0 holds old national marks without a proper class"),
        ] = None,
        countries: Annotated[
            list[OfficeCode] | None,
            Field(description="Marks protected in any of these countries, for example PL. Includes EU trade marks"),
        ] = None,
        offices: Annotated[
            list[OfficeCode] | None,
            Field(description="Marks filed at any of these offices only, for example EM for EUIPO"),
        ] = None,
        statuses: Annotated[
            list[Status] | None,
            Field(description="FILED and REGISTERED by default. ENDED means refused, cancelled or withdrawn"),
        ] = None,
        applied_from: Annotated[date | None, Field(description="Earliest application date")] = None,
        applied_to: Annotated[date | None, Field(description="Latest application date")] = None,
        page: Annotated[int, Field(ge=0, description="Zero-based page number")] = 0,
        size: Annotated[int, Field(ge=10, le=50)] = 20,
    ) -> SearchReport:
        has_filter = any([name, applicant, nice_classes, countries, offices, applied_from, applied_to])
        if not has_filter:
            raise ToolError("Give at least one filter besides statuses, for example name")
        unknown_codes = sorted({*(countries or ()), *(offices or ())} - settings.office_codes)
        if unknown_codes:
            raise ToolError(f"Unknown codes {unknown_codes}. Use EM for the EU, GB for the United Kingdom, GR for Greece")
        if applied_from and applied_to and applied_from > applied_to:
            raise ToolError(f"applied_from {applied_from} is later than applied_to {applied_to}")
        query = build_query(
            SearchCriteria(
                name=name,
                name_match=name_match,
                applicant=applicant,
                nice_classes=tuple(nice_classes or ()),
                countries=tuple(countries or ()),
                offices=tuple(offices or ()),
                statuses=tuple(statuses or _LIVE_STATUSES),
                applied_from=applied_from,
                applied_to=applied_to,
            )
        )
        with _api_errors_visible_to_model():
            found = await _client(ctx).search(query, page, size)
        return SearchReport(
            environment=settings.environment,
            coverage=settings.coverage,
            query=query,
            total=found.total,
            total_pages=found.total_pages,
            page=found.page,
            trademarks=found.trademarks,
        )

    @server.tool(
        description="Get the full record of one trade mark: owner, dates, status, goods and services, oppositions.",
        annotations=_READ_ONLY,
    )
    async def get_trademark(
        ctx: Context[TmviewClient],
        st13: St13,
        language: Annotated[
            str,
            Field(pattern=r"^[a-z]{2}$", description="Language of goods and services, if available"),
        ] = "en",
    ) -> dict[str, Any]:
        with _api_errors_visible_to_model():
            return await _client(ctx).trademark(st13, language)

    @server.tool(description="Get the image (logo) of one trade mark.", annotations=_READ_ONLY)
    async def get_trademark_image(ctx: Context[TmviewClient], st13: St13) -> Image:
        with _api_errors_visible_to_model():
            image = await _client(ctx).image(st13)
        return Image(data=image.content, format=image.subtype)

    return server


def _client(ctx: Context[TmviewClient]) -> TmviewClient:
    return ctx.request_context.lifespan_context


@contextmanager
def _api_errors_visible_to_model() -> Iterator[None]:
    try:
        yield
    except TmviewApiError as error:
        raise ToolError(str(error)) from error
