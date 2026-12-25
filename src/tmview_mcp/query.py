from __future__ import annotations

from collections.abc import Iterable

from tmview_mcp.models import NameMatch, SearchCriteria

_NAME_FIELD = "wordMarkSpecification.verbalElement"


def build_query(criteria: SearchCriteria) -> str:
    constraints = [
        *_name_constraint(criteria.name, criteria.name_match),
        *_contains_constraint("applicants.name", criteria.applicant),
        *_any_of_constraint("niceClasses", criteria.nice_classes),
        *_any_of_constraint("territories", criteria.countries),
        *_any_of_constraint("registrationOffice", criteria.offices),
        *_any_of_constraint("status", criteria.statuses),
        *([f"applicationDate>={criteria.applied_from.isoformat()}"] if criteria.applied_from else []),
        *([f"applicationDate<={criteria.applied_to.isoformat()}"] if criteria.applied_to else []),
    ]
    return " and ".join(constraints)


def _name_constraint(name: str | None, match: NameMatch) -> list[str]:
    if not name:
        return []
    if match == "contains":
        return _contains_constraint(_NAME_FIELD, name)
    operator = "=fuzzy=" if match == "similar" else "=="
    return [f"{_NAME_FIELD}{operator}{_quoted(name)}"]


def _contains_constraint(field: str, value: str | None) -> list[str]:
    return [f"{field}=={_quoted(f'*{value}*')}"] if value else []


def _any_of_constraint(field: str, values: Iterable[int | str]) -> list[str]:
    joined = ",".join(str(value) for value in values)
    return [f"{field}=in=({joined})"] if joined else []


def _quoted(value: str) -> str:
    escaped = value.replace("\\", "\\\\").replace('"', '\\"')
    return f'"{escaped}"'
