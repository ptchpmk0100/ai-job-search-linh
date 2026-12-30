#!/usr/bin/env python3
"""Check that a published digest is the whole local report, not a summary of it.

  python3 tools/digest_verify.py reports/daily/<date>.md <published-copy>.md

The published copy is the page text fetched back from Notion, saved to a file. The check fails loudly (exit 1)
when the number of posting links, the first Top picks row or the last line differ. A hand-written "short
version" of the report fails the link count, which is how a 97-posting run once reached Notion with about 25.
"""

import re
import sys
from pathlib import Path


def facts(text: str) -> dict:
    lines = [l for l in text.splitlines() if l.strip()]
    top = re.search(r"^## Top picks\s*\n+(?:\|.*\n){2}(\|.*)", text, re.M)
    return {
        "links": len(set(re.findall(r"\[Link\]\((https?://[^)\s]+)\)", text))),
        "first_top_pick": re.sub(r"\s+", " ", top.group(1)).strip() if top else "",
        "last_line": lines[-1].strip() if lines else "",
    }


def main(argv: list[str]) -> int:
    if len(argv) != 3:
        print("usage: digest_verify.py <local-report> <published-copy>", file=sys.stderr)
        return 2
    local, published = (facts(Path(a).read_text(encoding="utf-8")) for a in argv[1:])
    bad = [f"{k}: local {local[k]!r} vs published {published[k]!r}" for k in local if local[k] != published[k]]
    if bad:
        print("DIGEST MISMATCH\n" + "\n".join(bad))
        return 1
    print(f"digest ok: {local['links']} posting links, same first Top pick and last line")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
