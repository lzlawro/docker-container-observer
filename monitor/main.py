# monitor/main.py
from __future__ import annotations
import json
import os
import sys
import time
from datetime import datetime, timezone

from monitor.collector import get_container_stats, CollectorError


def _env_bool(name: str, default: bool) -> bool:
    v = os.getenv(name)
    if v is None:
        return default
    return v.strip().lower() in {"1", "true", "t", "yes", "y"}


INTERVAL_SECONDS = int(os.getenv("INTERVAL_SECONDS", "10"))
INCLUDE_NON_RUNNING = _env_bool("INCLUDE_NON_RUNNING", True)


def _utc_ts() -> str:
    # ISO 8601 without microseconds, with Z suffix
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def main():
    try:
        # cadence anchored to start, less drift over time
        next_tick = time.monotonic()

        while True:
            try:
                rows = get_container_stats(
                    include_non_running=INCLUDE_NON_RUNNING,
                    retry_on_zero_mem=True,
                    retry_delay_seconds=0.2,
                )
                if not rows:
                    # Optional heartbeat: remove if you prefer silence on empty hosts
                    print(json.dumps({"timestamp": _utc_ts(), "containers": 0}), flush=True)
                else:
                    for r in rows:
                        record = {"timestamp": _utc_ts(), **r}
                        print(json.dumps(record), flush=True)
            except CollectorError as e:
                # Single structured error line, then exit non‑zero
                err = {"timestamp": _utc_ts(), "level": "error", "message": str(e)}
                print(json.dumps(err), file=sys.stderr, flush=True)
                sys.exit(1)

            # schedule next run exactly INTERVAL_SECONDS later
            next_tick += INTERVAL_SECONDS
            sleep_for = max(0, next_tick - time.monotonic())
            time.sleep(sleep_for)
    except KeyboardInterrupt:
        print(json.dumps({"timestamp": _utc_ts(), "event": "shutdown"}), flush=True)


if __name__ == "__main__":
    main()
