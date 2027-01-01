"""Draw the sample datasheet for an invented sensor and store what the reader finds in it.

    uv run python tools/make_sample.py [model]

Without a model name the simple rules read it. The result is what the "Try the sample" button replays.
"""

import hashlib
import json
import sys
from pathlib import Path

from reportlab.lib.colors import HexColor, white
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen.canvas import Canvas

from typenschild.server import events

OUT = Path(__file__).parent.parent / "web" / "public"
W, H = A4
DARK, GREY = HexColor("#1d1a18"), HexColor("#8a837c")

TABLES = {
    "General data": [
        ("Type code", "MS12-4PO-60"), ("Order code", "990412"), ("Rated operating distance Sn", "4 mm"),
        ("Assured operating distance Sa", "0 ... 3.24 mm"), ("Installation", "flush"),
    ],
    "Electrical data": [
        ("Supply voltage UB", "10 ... 30 V DC"), ("Switching output", "PNP"),
        ("Switching function", "Normally open (NO)"), ("Output current", "max. 200 mA"),
        ("No-load supply current", "max. 12 mA"), ("Switching frequency", "2,500 Hz"),
        ("Hysteresis", "3 ... 15 %"), ("Short-circuit protection", "yes, pulsing"),
    ],
    "Mechanical data": [
        ("Thread size", "M12 x 1"), ("Housing length", "60 mm"), ("Thread length", "40 mm"),
        ("Housing material", "Brass, nickel-plated"), ("Sensing face", "PBT"),
        ("Connection", "Connector M12 x 1, 4-pin"),
    ],
    "Ambient conditions": [
        ("Ambient temperature", "-25 ... 70 \u00b0C"), ("Degree of protection", "IP67"),
    ],
}


def draw(path: Path):
    c = Canvas(str(path), pagesize=A4, invariant=1)
    c.setTitle("MS12-4PO-60 sample datasheet")
    c.setFillColor(DARK)
    c.rect(0, H - 92, W, 92, fill=1, stroke=0)
    c.setFillColor(white)
    c.setFont("Helvetica-Bold", 22)
    c.drawString(48, H - 50, "MS12-4PO-60")
    c.setFont("Helvetica", 11)
    c.drawString(48, H - 70, "Inductive proximity sensor")
    c.drawRightString(W - 48, H - 50, "Musterwerk Sensorik")
    c.drawRightString(W - 48, H - 70, "SAMPLE: this product does not exist")
    y = H - 122
    c.setFillColor(DARK)
    # The bullet disagrees with the table on purpose, so the sample shows a value that needs a person.
    for line in ("M12 threaded barrel, 4 mm, flush", "Switching frequency 5 kHz", "PNP, normally open, LED"):
        c.rect(48, y + 1, 4, 4, fill=1, stroke=0)
        c.drawString(60, y, line)
        y -= 16
    for title, rows in TABLES.items():
        y -= 18
        c.setFont("Helvetica-Bold", 11)
        c.drawString(48, y, title)
        y -= 6
        c.setStrokeColor(DARK)
        c.line(48, y, W - 48, y)
        for name, value in rows:
            y -= 16
            c.setFont("Helvetica", 9.5)
            c.drawString(48, y, name)
            c.drawString(290, y, value)
            c.setStrokeColor(HexColor("#d9d4ce"))
            c.line(48, y - 5, W - 48, y - 5)
    c.setFillColor(GREY)
    c.setFont("Helvetica", 8)
    c.drawString(48, 40, "Manufacturer: Musterwerk Sensorik (invented)   |   Sample data for Typenschild")
    c.save()


if __name__ == "__main__":
    pdf = OUT / "sample.pdf"
    draw(pdf)
    engine = sys.argv[1] if len(sys.argv) > 1 else "rules"
    rows = [json.loads(r) for r in events(pdf.read_bytes(), "sample.pdf", engine)]
    (OUT / "sample.json").write_text(json.dumps(rows, ensure_ascii=False, indent=1), "utf-8")
    for v in rows[-1].get("values", [rows[-1]]):
        print(v.get("id"), "|", v.get("raw"), "|", v.get("value"), "|", v.get("status"), v.get("reason"))
    print(hashlib.sha256(pdf.read_bytes()).hexdigest())
