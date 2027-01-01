from __future__ import annotations

import tomllib
from collections.abc import Mapping
from dataclasses import dataclass, field
from importlib.resources import files


@dataclass(frozen=True)
class Settings:
    environment: str
    api_url: str
    token_url: str
    coverage: str
    instructions: str
    office_codes: frozenset[str]
    timeout_seconds: float
    token_expiry_margin_seconds: float
    client_id: str
    client_secret: str = field(repr=False)

    @classmethod
    def from_environment(cls, environment: str, variables: Mapping[str, str]) -> Settings:
        config = tomllib.loads(files("tmview_mcp").joinpath("config.toml").read_text(encoding="utf-8"))
        endpoints = config["environments"].get(environment)
        if endpoints is None:
            raise ValueError(f"Unknown environment {environment!r}, use one of {sorted(config['environments'])}")
        return cls(
            environment=environment,
            api_url=endpoints["api_url"],
            token_url=endpoints["token_url"],
            coverage=config["coverage"],
            instructions=config["instructions"],
            office_codes=frozenset(config["office_codes"]),
            timeout_seconds=config["timeout_seconds"],
            token_expiry_margin_seconds=config["token_expiry_margin_seconds"],
            client_id=_required(variables, "TMVIEW_CLIENT_ID"),
            client_secret=_required(variables, "TMVIEW_CLIENT_SECRET"),
        )


def _required(variables: Mapping[str, str], name: str) -> str:
    value = variables.get(name, "").strip()
    if not value:
        raise ValueError(f"Environment variable {name} is not set")
    return value
