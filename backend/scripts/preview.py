"""Local UI preview in a separate temporary directory. No desktop instance required."""
import argparse
import os
import sqlite3
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory

import uvicorn


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=18010)
    args = parser.parse_args()
    previous = Path.cwd()
    with TemporaryDirectory(prefix="joborbit-preview-") as tmp:
        try:
            os.chdir(tmp)
            for key in list(os.environ):
                if key.startswith(("RECRUITOPS_", "JOBRADAR_")):
                    del os.environ[key]
            # Keep one shared in-memory SQLite database for the lifetime of the server.
            uri = "file:joborbit_preview?mode=memory&cache=shared"
            url = "sqlite+pysqlite:///" + uri + "&uri=true"
            os.environ.update(
                RECRUITOPS_DATABASE_URL=url, RECRUITOPS_API_PORT=str(args.port),
                RECRUITOPS_WRITE_ENABLED="false", RECRUITOPS_AGENT_ROOT=tmp,
                RECRUITOPS_MAIL_ENABLED="false", RECRUITOPS_AUTOMATION_ENABLED="false",
                RECRUITOPS_CODEX_RUNTIME_ENABLED="false", RECRUITOPS_LLM_ENABLED="false",
            )
            from packages.storage import Storage
            from apps.api.main import app
            with closing(sqlite3.connect(uri, uri=True)):
                storage = Storage.from_url(url, initialize=True)
                storage.engine.dispose()
                uvicorn.run(app, host="127.0.0.1", port=args.port)
        finally:
            os.chdir(previous)


if __name__ == "__main__":
    main()
