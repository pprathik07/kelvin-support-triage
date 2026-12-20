"""Shared test setup: run the real pipeline on the sample into a fresh temp folder.

Tests never read the committed out/ folder. Stale files there could make the PII
test pass even when the code is broken.
"""

import json
import os
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from triage.load import load  # noqa: E402
from triage.pipeline import run  # noqa: E402
from triage.report import write_all  # noqa: E402

DATA = os.path.join(ROOT, "data", "client-inbox.json")


def fresh_run():
    """Return (rows_by_id, tickets, tmp) where tmp is a TemporaryDirectory holding a new out/ run.

    rows_by_id is read back from the freshly written triage.json, so tests check what's on disk.
    The caller must call tmp.cleanup().
    """
    messages, tickets, exported_at = load(DATA)
    rows = run(messages, tickets, exported_at=exported_at)
    tmp = tempfile.TemporaryDirectory()
    write_all(rows, tmp.name)
    with open(os.path.join(tmp.name, "triage.json"), encoding="utf-8") as f:
        on_disk = json.load(f)
    return {r["id"]: r for r in on_disk}, tickets, tmp
