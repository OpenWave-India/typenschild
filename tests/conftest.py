from pathlib import Path

import pytest

from typenschild.pdf import COLUMN_GAP, join


def make_doc(*rows):
    """Lines as the PDF reader returns them. `|` in a row starts a new table cell."""
    lines = []
    for n, row in enumerate(rows):
        words, x = [], 0
        for token in row.split():
            if token == "|":
                x += COLUMN_GAP + 1
                continue
            words.append({"text": token, "box": [x, n * 10, x + len(token) * 5, n * 10 + 8]})
            x += len(token) * 5 + 3
        lines.append({"id": n, "page": 1, "words": words, "text": join(words), "order": False})
    return {"lines": lines}


@pytest.fixture
def doc():
    return make_doc


@pytest.fixture(scope="session")
def sample() -> bytes:
    return (Path(__file__).parents[1] / "web" / "public" / "sample.pdf").read_bytes()
