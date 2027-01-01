"""PDF to numbered lines of positioned words.

The file is untrusted, so the server runs this module in its own process with a time limit:
`python -m typenschild.pdf < file.pdf` prints JSON.
"""

import io
import json
import re
import subprocess
import sys

MAX_BYTES = 15 * 1024 * 1024
MAX_PAGES = 12
COLUMN_GAP = 14  # points; a wider gap between words is a new table cell

ORDERS = re.compile(
    r"(ignore|disregard|forget|override)\b.{0,40}\b(instruction|prompt|above|previous|rule)"
    r"|(ignoriere|missachte|vergiss)\b.{0,40}\b(anweisung|vorherige|oben|regel)"
    r"|system prompt|you are (an? )?(ai|assistant|language model)|as an ai\b|output the following json",
    re.IGNORECASE,
)


class PdfError(Exception):
    """Carries a code the UI translates."""


def is_white(colour) -> bool:
    if colour is None:
        return False
    c = tuple(colour) if isinstance(colour, (list, tuple)) else (colour,)
    if not c or not all(isinstance(x, (int, float)) for x in c):
        return False
    return max(c) <= 0.02 if len(c) == 4 else min(c) >= 0.98


def visible(page):
    """A test for characters a person can see: inside the page, not tiny, not white on white."""
    backs = [s for s in page.rects + page.curves if s.get("fill") and not is_white(s.get("non_stroking_color"))]
    backs += page.images

    def test(char) -> bool:
        if char["object_type"] != "char":
            return True
        x, y = (char["x0"] + char["x1"]) / 2, (char["top"] + char["bottom"]) / 2
        if char["size"] < 3 or not (0 <= x <= page.width and 0 <= y <= page.height):
            return False
        if is_white(char.get("non_stroking_color")):
            return any(b["x0"] <= x <= b["x1"] and b["top"] <= y <= b["bottom"] for b in backs)
        return True

    return test


def rows(words: list[dict]) -> list[list[dict]]:
    """Words that share a text row: they overlap by at least 40 % of the smaller one's height.

    Small index letters and footnote marks sit a little off the row, so equal baselines are not enough.
    """
    out: list[list[dict]] = []
    for word in sorted(words, key=lambda w: (-(w["bottom"] - w["top"]), w["top"])):  # big words open rows
        height = word["bottom"] - word["top"]
        best, share = None, 0.4
        for row in out:
            overlap = (min(row[0]["bottom"], word["bottom"]) - max(row[0]["top"], word["top"])) / height
            if overlap >= share:
                best, share = row, overlap
        if best is None:
            out.append([word])
        else:
            best.append(word)
    return sorted(out, key=lambda row: row[0]["top"])


def read_lines(data: bytes) -> dict:
    import pdfplumber

    lines, sizes, hidden = [], [], 0
    with pdfplumber.open(io.BytesIO(data)) as doc:
        for number, page in enumerate(doc.pages[:MAX_PAGES], 1):
            sizes.append([float(page.width), float(page.height)])
            upright = page.filter(lambda o: o["object_type"] != "char" or o.get("upright", True))
            shown = upright.filter(visible(page))
            hidden += sum(not c["text"].isspace() for c in upright.chars)
            hidden -= sum(not c["text"].isspace() for c in shown.chars)
            words = shown.extract_words(x_tolerance=1.5, y_tolerance=2, keep_blank_chars=False)
            for row in rows(words):
                row.sort(key=lambda w: w["x0"])
                lines.append({
                    "page": number,
                    "words": [
                        {"text": w["text"], "box": [round(float(w[k]), 1) for k in ("x0", "top", "x1", "bottom")]}
                        for w in row
                    ],
                })
        total = len(doc.pages)
    for n, line in enumerate(lines):
        line["id"] = n
        line["text"] = join(line["words"])
        line["order"] = bool(ORDERS.search(line["text"]))
    return {"lines": lines, "pages": sizes, "total_pages": total, "hidden_chars": hidden}


def join(words: list[dict]) -> str:
    text = ""
    for before, word in zip([None, *words], words):
        if before:
            text += " | " if word["box"][0] - before["box"][2] > COLUMN_GAP else " "
        text += word["text"]
    return text


def read_pdf(data: bytes, timeout: int = 40) -> dict:
    """Parse in a separate process, so a hostile or broken file cannot hang the server."""
    if len(data) > MAX_BYTES:
        raise PdfError("too_big")
    if not data.startswith(b"%PDF"):
        raise PdfError("not_pdf")
    try:
        done = subprocess.run(
            [sys.executable, "-m", "typenschild.pdf"], input=data, capture_output=True,
            timeout=timeout, check=False,
        )
    except subprocess.TimeoutExpired:
        raise PdfError("too_slow") from None
    if done.returncode:
        raise PdfError("unreadable")
    doc = json.loads(done.stdout)
    if not doc["lines"]:
        raise PdfError("no_text")  # a scan; OCR is not built in
    return doc


if __name__ == "__main__":
    sys.stdout.buffer.write(json.dumps(read_lines(sys.stdin.buffer.read())).encode())
