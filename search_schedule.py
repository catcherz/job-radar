"""Decide whether a serialized Actions run needs to collect a fresh snapshot."""
import json
import os
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

MADRID = ZoneInfo("Europe/Madrid")


def should_collect(event, now, snapshot):
    if event != "schedule":
        return event == "workflow_dispatch"
    local = now.astimezone(MADRID)
    morning = local.replace(hour=9, minute=17, second=0, microsecond=0)
    if local < morning:
        return False  # A delayed trigger from the previous day.
    stamp = snapshot.get("search_started_at") or snapshot.get("updated")
    if not stamp:
        return True
    started = datetime.fromisoformat(stamp.replace("Z", "+00:00"))
    return started.astimezone(MADRID) < morning


if __name__ == "__main__":
    event = os.environ["GITHUB_EVENT_NAME"]
    data = {}
    if event == "schedule":
        raw = Path("site/jobs.js").read_text(encoding="utf-8").strip()
        data = json.loads(raw.removeprefix("window.JOB_DATA = ").removesuffix(";"))
    collect = should_collect(event, datetime.now(MADRID), data)
    print(f"{event}: collect={collect}, last search={data.get('search_started_at')}")
    with open(os.environ["GITHUB_OUTPUT"], "a") as out:
        print(f"collect={str(collect).lower()}", file=out)
