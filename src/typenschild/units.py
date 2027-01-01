"""Read numbers and units the way datasheets write them, and check that they make sense."""

import re

from .fields import CHOICES, Field

# factor to the unit we store
UNITS = {
    "mm": {"mm": 1, "cm": 10, "m": 1000, "in": 25.4, "inch": 25.4},
    "V": {"V": 1, "VDC": 1, "VAC": 1, "mV": 0.001, "kV": 1000},
    "mA": {"mA": 1, "A": 1000, "µA": 0.001, "uA": 0.001},
    "Hz": {"Hz": 1, "kHz": 1000, "MHz": 1e6},
    "°C": {"°C": 1, "C": 1},
}
# A minus only counts as a sign when it starts a word: "-25...70" but not "10-30" or "10 - 30".
NUMBER = re.compile(r"(?:(?<![\w.,])([-+]))?(\d[\d.,']*\d|\d)")


def clean(text: str) -> str:
    """One spelling for dashes, dots and micro signs."""
    text = re.sub(r"[\u00ad\u2010-\u2015\u2212]", "-", text)
    return text.replace("…", "...").replace("μ", "µ").replace("\u00a0", " ").replace("’", "'")


def to_number(raw: str) -> float:
    """"2,000" is two thousand, "4,00" is four, "3'000" is three thousand.

    shortcut: a comma before exactly three digits is read as thousands, so a German "1,500 V"
    would be wrong; upgrade by passing the document language if such a sheet turns up.
    """
    raw = raw.replace("'", "")
    if "," in raw and "." in raw:
        decimal = max(raw.rfind(","), raw.rfind("."))
        return float(re.sub(r"[.,]", "", raw[:decimal]) + "." + raw[decimal + 1 :])
    if re.fullmatch(r"[1-9]\d{0,2}(,\d{3})+", raw):
        return float(raw.replace(",", ""))
    return float(raw.replace(",", "."))


def numbers(text: str) -> list[float]:
    """Every number in the text, with its sign."""
    text = re.sub(r"\.{2,}", " to ", clean(text))
    found = []
    for m in NUMBER.finditer(text):
        sign = -1 if m[1] == "-" else 1
        try:
            found.append(sign * to_number(m[2]))
        except ValueError:  # "1.2.3" is a version, not a number
            continue
    return found


def measures(text: str, unit: str) -> list[float]:
    """Numbers that carry `unit` (or a multiple of it), converted. A range shares its last unit."""
    text = re.sub(r"\.{2,}", " to ", clean(text))
    names = "|".join(sorted(map(re.escape, UNITS[unit]), key=len, reverse=True))
    found, start = [], 0
    for m in re.finditer(rf"(?<=[\d\s])({names})(?![A-Za-z²³])", text):
        part = text[start : m.start()]
        joined = re.search(r"[-+]?[\d.,']+\s*(?:to|bis|-|/)\s*[-+]?[\d.,']+\s*$", part)
        tail = joined[0] if joined else (re.search(r"[-+]?[\d.,']+\s*$", part) or [""])[0]
        found += [n * UNITS[unit][m[1]] for n in numbers(tail)]
        start = m.end()
    return [round(n, 6) for n in found]


def parse(field: Field, raw: str):
    """Datasheet text to a stored value: a number, [low, high], a choice, or text. None if unreadable."""
    if field.kind == "text":
        if field.pattern:
            parts = [re.sub(r"\s", "", m).replace("×", "x") for m in re.findall(field.pattern, clean(raw))]
            return "/".join(dict.fromkeys(parts)) or None
        return " ".join(clean(raw).replace("|", " ").split()) or None
    if field.kind == "choice":
        text = clean(raw).lower()
        return next((name for name, pattern in CHOICES[field.id] if re.search(pattern, text)), None)
    found = measures(raw, field.unit)
    if field.kind == "number":
        return max(found) if found else None  # "0 ... 800 Hz" and "typ. 5, max. 9" both mean the top
    return [min(found), max(found)] if len(found) > 1 else None


def implausible(values: dict) -> dict[str, str]:
    """Field id to reason code, for values that read fine but cannot be right."""
    from .fields import BY_ID

    bad = {}
    for fid, value in values.items():
        field = BY_ID[fid]
        if field.kind in ("number", "range") and value is not None:
            low, high = field.limits
            if any(not low <= n <= high for n in (value if field.kind == "range" else [value])):
                bad[fid] = "out_of_range"
    thread = re.search(r"M\s?(\d+)", values.get("thread") or "")
    distance = values.get("sensing_distance")
    if thread and distance and distance > 2 * int(thread[1]):
        bad["sensing_distance"] = "too_far_for_size"
    idle, load = values.get("no_load_current"), values.get("load_current")
    if idle and load and idle >= load:
        bad["no_load_current"] = "above_load_current"
    return bad
