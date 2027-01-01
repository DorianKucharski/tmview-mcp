from __future__ import annotations

import unittest

from tmview_mcp.config import Settings

_VARIABLES = {"TMVIEW_CLIENT_ID": "id", "TMVIEW_CLIENT_SECRET": "very-secret"}


class TestSettings(unittest.TestCase):
    def test_production_and_sandbox_use_different_hosts(self) -> None:
        production = Settings.from_environment("production", _VARIABLES)
        sandbox = Settings.from_environment("sandbox", _VARIABLES)
        self.assertEqual("https://api.euipo.europa.eu/tmview-search", production.api_url)
        self.assertEqual("https://api-sandbox.euipo.europa.eu/tmview-search", sandbox.api_url)
        self.assertNotEqual(production.token_url, sandbox.token_url)

    def test_missing_secret_names_the_variable(self) -> None:
        with self.assertRaisesRegex(ValueError, "TMVIEW_CLIENT_SECRET"):
            Settings.from_environment("sandbox", {"TMVIEW_CLIENT_ID": "id", "TMVIEW_CLIENT_SECRET": " "})

    def test_unknown_environment_is_rejected(self) -> None:
        with self.assertRaisesRegex(ValueError, "'staging'"):
            Settings.from_environment("staging", _VARIABLES)

    def test_repr_hides_the_secret(self) -> None:
        self.assertNotIn("very-secret", repr(Settings.from_environment("sandbox", _VARIABLES)))


if __name__ == "__main__":
    unittest.main()
