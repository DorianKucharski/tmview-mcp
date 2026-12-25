from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import Any, Literal

NameMatch = Literal["exact", "contains", "similar"]
Status = Literal["FILED", "REGISTERED", "ENDED", "EXPIRED"]


@dataclass(frozen=True)
class SearchCriteria:
    name: str | None = None
    name_match: NameMatch = "contains"
    applicant: str | None = None
    nice_classes: tuple[int, ...] = ()
    countries: tuple[str, ...] = ()
    offices: tuple[str, ...] = ()
    statuses: tuple[Status, ...] = ()
    applied_from: date | None = None
    applied_to: date | None = None


@dataclass(frozen=True)
class SearchPage:
    total: int
    total_pages: int
    page: int
    trademarks: list[dict[str, Any]]


@dataclass(frozen=True)
class SearchReport:
    environment: str
    coverage: str
    query: str
    total: int
    total_pages: int
    page: int
    trademarks: list[dict[str, Any]]


@dataclass(frozen=True)
class MarkImage:
    content: bytes
    subtype: str
