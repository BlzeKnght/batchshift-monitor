"""Start the single-user BatchShift service."""

import argparse
import logging
from pathlib import Path

from waitress import serve

from .web import REQUEST_LIMIT, create_app


def main() -> None:
    parser = argparse.ArgumentParser(description="Run the local BatchShift dashboard.")
    parser.add_argument("--port", default=8765, type=int)
    parser.add_argument(
        "--database", default=Path("instance/batchshift.sqlite3"), type=Path
    )
    args = parser.parse_args()
    if not 1 <= args.port <= 65535:
        parser.error("port must be between 1 and 65535")
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s %(message)s")
    serve(
        create_app(args.database),
        host="127.0.0.1",
        port=args.port,
        max_request_body_size=REQUEST_LIMIT,
        expose_tracebacks=False,
    )


if __name__ == "__main__":
    main()
