#!/usr/bin/env python3
"""Once-a-day gate for the explicitly requested /daily pipeline.

The calendar day is the Europe/Berlin day: it rolls over at 00:00 German time, whatever the
machine's own timezone is. The first caller of a Berlin day claims it by creating
`job_scraper/logs/daily-gate/<berlin-date>.json` with O_CREAT|O_EXCL, which is atomic, so two
starts at the same moment cannot both win. Every later caller that day is refused. A claim is
never released: a failed, dry-run or interrupted pipeline still uses up its day. The only way to
run again is for Linh to delete that day's stamp by hand.

  daily_gate.py today                       print the Berlin date (YYYY-MM-DD)
  daily_gate.py claim --owner <name>        claim today; exit 0 granted, 3 refused
  daily_gate.py enter                       scheduled /daily only: confirm the wrapper holds the
                                            claim and use up its single entry; exit 0 / 3
  daily_gate.py status                      show today's stamp (exit 0 claimed, 1 free)

The individual commands (/scrape, /rank, /apply, ...) never call this.
"""

import argparse
import json
import os
import sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

BERLIN = ZoneInfo("Europe/Berlin")
REFUSED = 3
OWNERS = ("scheduler", "interactive", "seed")


def gate_dir(root=None):
    return Path(root or os.environ.get("JOB_REPO") or Path(__file__).resolve().parent.parent) / "job_scraper" / "logs" / "daily-gate"


def berlin_now():
    return datetime.now(BERLIN)


def today(now=None):
    return (now or berlin_now()).strftime("%Y-%m-%d")


def _create_exclusive(path, payload):
    """Create path atomically; return False if it already exists."""
    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o644)
    except FileExistsError:
        return False
    with os.fdopen(fd, "w", encoding="utf-8") as fh:
        json.dump(payload, fh)
    return True


def read_stamp(day, root=None):
    try:
        return json.loads((gate_dir(root) / f"{day}.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def claim(owner, pid=None, now=None, root=None):
    """Claim the Berlin day. Returns (granted, stamp); stamp is the winner's record."""
    now = now or berlin_now()
    day = today(now)
    stamp = {"day": day, "owner": owner, "pid": pid, "claimed_at": now.isoformat(timespec="seconds")}
    if _create_exclusive(gate_dir(root) / f"{day}.json", stamp):
        return True, stamp
    return False, read_stamp(day, root) or {"day": day, "owner": "unknown"}


def _alive(pid):
    try:
        os.kill(int(pid), 0)
    except (OSError, TypeError, ValueError):
        return False
    return True


def enter(now=None, root=None):
    """For `/daily --scheduled`: valid only while the wrapper that holds today's claim is alive,
    and only once. Typing `/daily --scheduled` by hand therefore cannot get past the gate."""
    now = now or berlin_now()
    day = today(now)
    stamp = read_stamp(day, root)
    if not stamp or stamp.get("owner") != "scheduler" or not _alive(stamp.get("pid")):
        return False, stamp
    entered = _create_exclusive(gate_dir(root) / f"{day}.entered", {"entered_at": now.isoformat(timespec="seconds")})
    return entered, stamp


def refusal_text(stamp):
    return (
        f"REFUSED: the daily pipeline already ran for {stamp.get('day')} (Europe/Berlin), claimed by "
        f"{stamp.get('owner')} at {stamp.get('claimed_at', 'unknown time')}. It runs ONCE per day and the "
        f"next window opens at 00:00 German time. Individual commands (/scrape, /rank, /apply, ...) are unaffected."
    )


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("today")
    sub.add_parser("enter")
    sub.add_parser("status")
    c = sub.add_parser("claim")
    c.add_argument("--owner", required=True, choices=OWNERS)
    c.add_argument("--pid", type=int, default=None, help="process that holds the claim (scheduler: the wrapper)")
    a = ap.parse_args(argv)

    if a.cmd == "today":
        print(today())
        return 0
    if a.cmd == "status":
        stamp = read_stamp(today())
        print(json.dumps(stamp) if stamp else f"free: no daily run claimed for {today()} (Europe/Berlin)")
        return 0 if stamp else 1
    if a.cmd == "claim":
        granted, stamp = claim(a.owner, a.pid)
        if granted:
            print(f"GRANTED {stamp['day']} to {a.owner}")
            return 0
        print(refusal_text(stamp))
        return REFUSED
    granted, stamp = enter()
    if granted:
        print(f"GRANTED {stamp['day']}")
        return 0
    print(refusal_text(stamp) if stamp else f"REFUSED: no scheduler claim for {today()}; /daily --scheduled is only valid when started by ops/daily-run.sh.")
    return REFUSED


if __name__ == "__main__":
    sys.exit(main())
