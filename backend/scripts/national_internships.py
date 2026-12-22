"""Keep the shared internship catalog current, including after a missed daily run."""
import logging
import os
import subprocess
import sys
import time
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

from packages.internships.discovery_sources import import_snapshot
from packages.storage import Storage
from packages.internships import national_refresh


def run():
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s")
    home = Path(os.environ["JOBRADAR_HOME"])
    home.mkdir(parents=True, exist_ok=True)
    stamp = home / ".national-internships-completed"
    storage = Storage.from_url(os.environ["RECRUITOPS_DATABASE_URL"])
    zone = ZoneInfo("Asia/Shanghai")
    while True:
        now = datetime.now(zone)
        # A freshly cleared workbench can reserve its first collection for the
        # user's timed run while the API serves its verified public snapshot.
        last = national_refresh.latest(home)
        pending = last and last[1] == "running"
        defer = home / ".defer-scheduled-import-until"
        if not pending and defer.is_file():
            remaining = float(defer.read_text(encoding="ascii")) - now.timestamp()
            if remaining > 0:
                time.sleep(min(remaining, 5))
                continue
            defer.unlink(missing_ok=True)
        due = now.replace(hour=7, minute=0, second=0, microsecond=0)
        if now < due:
            due -= timedelta(days=1)
        fresh = stamp.exists() and stamp.stat().st_mtime >= due.timestamp()
        retry_later = last and last[1] == "failed" and now.timestamp() - last[2] < 3600
        if not pending and (fresh or retry_later):
            time.sleep(5)
            continue
        key = national_refresh.request_run(home)
        try:
            # The nationwide JD archive can take several minutes on this link.
            # Keep JobRadar's release digest and database validation in place.
            launcher = ("from jobradar import cli; cli.MAX_MIRROR_SECONDS=1200; "
                        "cli.MAX_DOWNLOAD_SECONDS=1800; cli.SLOW_MAX_PROJECTED=1200; "
                        "raise SystemExit(cli.main())")
            subprocess.run([sys.executable, "-c", launcher, "update",
                            "--plain-text", "--no-index"], check=True, timeout=3600)
            written = import_snapshot(storage, home, lambda label, count: logging.info("%s %d", label, count))
            stamp.write_text(str(written), encoding="ascii")
            national_refresh.finish(home, key, "done")
            logging.info("daily national internships complete: %d written", written)
        except Exception:
            logging.exception("national internships failed; retry in one hour")
            national_refresh.finish(home, key, "failed")


if __name__ == "__main__":
    run()
