from __future__ import annotations

import argparse
import os

from tmview_mcp.config import Settings
from tmview_mcp.server import build_server


def main() -> None:
    parser = argparse.ArgumentParser(prog="tmview-mcp")
    parser.add_argument("--environment", default="production")
    arguments = parser.parse_args()
    try:
        settings = Settings.from_environment(arguments.environment, os.environ)
    except ValueError as error:
        parser.error(str(error))
    build_server(settings).run()


if __name__ == "__main__":
    main()
