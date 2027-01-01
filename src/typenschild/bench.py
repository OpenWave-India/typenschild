"""Measure how often a reader is right on real public datasheets.

    uv run python -m typenschild.bench rules qwen3:4b

Manufacturers' PDFs are not in this repository. They are downloaded on the first run and checked
against the stored hash, because a maker may replace a datasheet at any time.
"""

import hashlib
import json
import sys
import time
from pathlib import Path

import httpx

from .evidence import by_rules, squash
from .extract import extract
from .fields import BY_ID
from .pdf import read_pdf

ROOT = Path(__file__).parents[2] / "benchmark"
OUTCOMES = ("right", "wrong", "missed", "invented", "absent")


def judge(field_id: str, expected, got) -> str | None:
    """right, wrong, missed (stated but not found), invented (not stated but given), absent (rightly empty)."""
    if expected == "?":  # the datasheet itself is unclear: not scored
        return None
    if got is None:
        return "absent" if expected is None else "missed"
    if expected is None:
        return "invented"
    if BY_ID[field_id].kind == "text":  # "SICK" is enough for "SICK AG"
        return "right" if squash(expected) in squash(str(got)) else "wrong"
    return "right" if got == expected else "wrong"


def fetch(sheet: dict) -> bytes | None:
    path = ROOT / "pdfs" / f"{sheet['id']}.pdf"
    if not path.exists():
        path.parent.mkdir(exist_ok=True)
        try:
            path.write_bytes(httpx.get(sheet["url"], follow_redirects=True, timeout=60).raise_for_status().content)
        except httpx.HTTPError as error:
            print(f"  {sheet['id']}: download failed ({error})")
            return None
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != sheet["sha256"]:
        print(f"  {sheet['id']}: the file is not the one that was labelled, skipped")
        return None
    return data


def measure(engine: str, sheets: list[dict]) -> dict:
    fields = {f: dict.fromkeys(OUTCOMES, 0) for f in BY_ID}
    # what the "In the PDF" mark is worth: how many marked values are right
    marked, misses, seconds, count, unseen = {"right": 0, "all": 0}, [], 0.0, 0, {"right": 0, "stated": 0}
    for sheet in sheets:
        data = fetch(sheet)
        if data is None:
            continue
        start = time.perf_counter()
        doc = read_pdf(data)
        values = by_rules(doc) if engine == "rules" else list(extract(doc, engine))[-1]["values"]
        seconds += time.perf_counter() - start
        count += 1
        for v in values:
            expected = sheet["values"][v["id"]]
            outcome = judge(v["id"], expected, v["value"])
            if outcome is None:
                continue
            fields[v["id"]][outcome] += 1
            if v["status"] == "found":
                marked["all"] += 1
                marked["right"] += outcome == "right"
            if not sheet["used_while_building"] and outcome in ("right", "wrong", "missed"):
                unseen["stated"] += 1
                unseen["right"] += outcome == "right"
            if outcome in ("wrong", "missed", "invented"):
                misses.append({"sheet": sheet["id"], "field": v["id"], "outcome": outcome,
                               "expected": expected, "got": v["value"], "status": v["status"]})
        print(f"  {sheet['id']}: {time.perf_counter() - start:.0f} s", flush=True)
    total = {o: sum(f[o] for f in fields.values()) for o in OUTCOMES}
    return {"engine": engine, "sheets": count, "total": total, "unseen": unseen, "marked": marked,
            "seconds": round(seconds / max(count, 1), 1), "fields": fields, "misses": misses}


def main():
    sheets = json.loads((ROOT / "labels.json").read_text("utf-8"))
    path = ROOT / "results.json"
    runs = {r["engine"]: r for r in json.loads(path.read_text("utf-8"))} if path.exists() else {}
    for engine in sys.argv[1:] or ["rules"]:
        print(engine)
        run = runs[engine] = measure(engine, sheets)
        t = run["total"]
        print(f"  {t}  right: {t['right'] / (t['right'] + t['wrong'] + t['missed']):.1%}"
              f"  unseen sheets: {run['unseen']['right'] / max(run['unseen']['stated'], 1):.1%}"
              f"  marked values right: {run['marked']['right'] / max(run['marked']['all'], 1):.1%}")
    path.write_text(json.dumps(list(runs.values()), ensure_ascii=False, indent=1), "utf-8")
    # the web UI shows the same numbers, without the list of misses
    short = [{k: v for k, v in r.items() if k != "misses"} for r in runs.values()]
    (ROOT.parent / "web" / "public" / "benchmark.json").write_text(json.dumps(short), "utf-8")


if __name__ == "__main__":
    main()
