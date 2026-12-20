"""Triage the support inbox and write drafts + a review queue to out/. Sends nothing.

Usage:
  python run.py                      # triage the sample, write out/
  python run.py --bench 1800         # time it on 1,800 synthetic emails (writes nothing to out/)
"""

import argparse
import json
import os
import sys

from triage.load import load
from triage.pipeline import run
from triage.report import summary, write_all

# Defaults are relative to this file, so it works from any folder.
HERE = os.path.dirname(os.path.abspath(__file__))
DEFAULT_INPUT = os.path.join(HERE, "data", "client-inbox.json")
DEFAULT_OUT = os.path.join(HERE, "out")


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Triage the support inbox: draft factual replies and route the rest to people. Sends nothing.")
    parser.add_argument("--input", default=DEFAULT_INPUT, help="inbox + ticket export JSON (default: data/client-inbox.json)")
    parser.add_argument("--out", default=DEFAULT_OUT, help="folder for the output files (default: out/)")
    parser.add_argument("--bench", type=int, metavar="N",
                        help="time the pipeline on N synthetic emails built from the sample (e.g. 1800)")
    args = parser.parse_args(argv)

    try:
        messages, tickets, exported_at = load(args.input)
    except FileNotFoundError:
        sys.exit(f"Error: input file not found: {args.input}")
    except (json.JSONDecodeError, KeyError) as exc:
        sys.exit(f"Error: {args.input} is not in the expected format ({exc.__class__.__name__}: {exc})")

    if args.bench is not None:
        if args.bench < 1:
            sys.exit("Error: --bench needs a positive number, e.g. --bench 1800")
        from triage.bench import bench, report
        print(report(*bench(messages, tickets, args.bench)))
        return None

    rows = run(messages, tickets, exported_at=exported_at)
    write_all(rows, args.out)
    shown = "out/" if args.out == DEFAULT_OUT else args.out
    print(summary(rows))
    print(f"Wrote triage.json, triage.csv, review.md, review.html to {shown}")
    print(f"Open the review queue: {os.path.join(os.path.abspath(args.out), 'review.html')}")
    return rows


if __name__ == "__main__":
    main()
