"""Tie each value back to a place in the PDF.

A value is only "found" when its text is really on the page next to a name that fits the field.
What the model claims is never enough on its own.
"""

import re

from .fields import BY_ID, Field
from .units import clean, implausible, parse


def squash(text: str) -> str:
    return re.sub(r"[\s|]+", "", clean(text)).lower()


def locate(line: dict, raw: str) -> list[dict] | None:
    """The words of `line` that spell `raw`, ignoring spaces. None if it is not there."""
    needle = squash(raw)
    if not needle:
        return None
    text, owner = "", []
    for n, word in enumerate(line["words"]):
        part = squash(word["text"])
        text += part
        owner += [n] * len(part)
    at = -1
    while (at := text.find(needle, at + 1)) >= 0:
        end = at + len(needle)
        # "4 mm" must not match inside "24 mm", nor "M12" inside "M120"
        if needle[0].isdigit() and at and re.match(r"[\d.,]", text[at - 1]) and owner[at - 1] == owner[at]:
            continue
        if needle[-1].isdigit() and end < len(text) and text[end].isdigit() and owner[end] == owner[end - 1]:
            continue
        return line["words"][owner[at] : owner[end - 1] + 1]
    return None


def boxes(words: list[dict]) -> list[float]:
    b = [w["box"] for w in words]
    return [min(x[0] for x in b), min(x[1] for x in b), max(x[2] for x in b), max(x[3] for x in b)]


def has_label(field: Field, line: dict) -> bool:
    """Does a table cell on this line name the field, and not a lookalike such as the *safe* distance?"""
    cells = clean(line["text"]).lower().split(" | ")
    return any(any(x in c for x in field.labels) and not any(x in c for x in field.avoid) for c in cells)


def same(field: Field, a, b) -> bool:
    if field.kind == "text":
        return squash(str(a)) == squash(str(b))
    return a == b


def build(field_id: str, raw: str | None, line_id: int | None, doc: dict) -> dict:
    """One reviewed-by-nobody-yet value with its evidence and a status the UI can trust."""
    field = BY_ID[field_id]
    out = {"id": field_id, "raw": None, "value": None, "status": "missing", "reason": None,
           "page": None, "box": None, "line": None}
    if not raw or not raw.strip() or raw.strip().lower() in ("null", "none", "n/a", "-"):
        return out
    raw = raw.strip()[:200]
    lines = [x for x in doc["lines"] if not x["order"]]
    cited = [x for x in lines if x["id"] == line_id]
    hits = [(x, words) for x in cited + [x for x in lines if x["id"] != line_id] if (words := locate(x, raw))]
    # The cited line wins if it also names the field; otherwise the first line that does.
    hits.sort(key=lambda h: not has_label(field, h[0]))
    out.update(raw=raw, value=parse(field, raw))
    if not hits:
        return out | {"status": "unverified", "reason": "not_in_pdf"}
    line, words = hits[0]
    out.update(page=line["page"], box=boxes(words), line=line["text"])
    if out["value"] is None:
        # "4" alone is no measure, but "4 mm" on the page is: read on to the unit.
        last = line["words"].index(words[-1])
        longer = " ".join(w["text"] for w in words + line["words"][last + 1 : last + 3])
        out["value"] = parse(field, longer)
    if out["value"] is None:
        return out | {"status": "check", "reason": "unreadable"}
    above = [x for x in lines if x["id"] == line["id"] - 1 and x["page"] == line["page"]]
    header = field.kind == "text" and above and has_label(field, above[0])  # a table with its names on top
    if not has_label(field, line) and not header and field.id not in ("manufacturer", "type_code"):
        return out | {"status": "check", "reason": "no_label"}
    return out | {"status": "found"}


def review_flags(values: list[dict], doc: dict) -> list[dict]:
    """Mark values that are implausible, or that another line of the same PDF contradicts."""
    bad = implausible({v["id"]: v["value"] for v in values})
    for v in values:
        field = BY_ID[v["id"]]
        if v["id"] in bad and v["status"] == "found":
            v.update(status="check", reason=bad[v["id"]])
        elif v["status"] == "found" and field.kind == "number":
            others = [after_label(field, x) for x in doc["lines"] if has_label(field, x) and not x["order"]]
            if any(o is not None and not same(field, o, v["value"]) for o in others):
                v.update(status="check", reason="conflict")
    return values


def quote_after_label(field: Field, line: dict) -> str | None:
    """The text that follows the field's name on a line, if it reads as a value."""
    text = clean(line["text"])
    for label in field.labels:
        at = text.lower().find(label)
        if at < 0:
            continue
        cells = [c.strip(" :=") for c in text[at + len(label) :].split(" | ")]
        # symbols such as "s n" or "U B" sit in cells of their own between name and value
        cells = [c for c in cells if len(re.sub(r"\W", "", c)) > 1 and not re.fullmatch(r"[A-Za-z] \w", c)]
        for raw in cells[:2]:
            looks_right = field.kind != "text" or re.search(r"[\dA-ZÄÖÜ]", raw)
            if looks_right and parse(field, raw) is not None:
                return raw
    return None


def after_label(field: Field, line: dict):
    raw = quote_after_label(field, line)
    return None if raw is None else parse(field, raw)


def by_rules(doc: dict) -> list[dict]:
    """No model at all: take the first readable text after a known name. The baseline to beat."""
    values = []
    for field in BY_ID.values():
        hits = ((quote_after_label(field, x), x["id"]) for x in doc["lines"]
                if not x["order"] and has_label(field, x))
        raw, line = next((h for h in hits if h[0]), (None, None))
        values.append(build(field.id, raw, line, doc))
    return review_flags(values, doc)
