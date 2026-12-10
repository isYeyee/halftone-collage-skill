#!/usr/bin/env python3
"""Render a halftone collage poster from a plan.json.

    python scripts/render.py path/to/plan.json [--out DIR] [--no-debug]
"""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from hcollage.layout import PlanError  # noqa: E402
from hcollage.pipeline import render  # noqa: E402


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("plan")
    ap.add_argument("--out", help="output dir (default: <plan dir>/out)")
    ap.add_argument("--no-debug", action="store_true")
    a = ap.parse_args()
    try:
        m = render(a.plan, a.out, debug=not a.no_debug)
    except PlanError as e:
        print("PLAN ERROR:\n" + str(e), file=sys.stderr)
        sys.exit(2)
    print(json.dumps({k: m[k] for k in ("outputs", "placement_count", "role_share", "margins", "fit",
                                        "islands", "warnings")}, indent=2))
    print("title:", {k: m["title"][k] for k in ("tone", "over_collage", "lum_under", "bbox")})
    print("caption:", m["caption"]["anchor"], m["caption"]["bbox"])


if __name__ == "__main__":
    main()
