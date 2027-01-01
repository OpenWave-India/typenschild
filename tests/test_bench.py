import json

import pytest

from typenschild.bench import ROOT, judge
from typenschild.fields import BY_ID


@pytest.mark.parametrize(
    "field, expected, got, outcome",
    [
        ("manufacturer", "SICK", "SICK AG", "right"),
        ("sensing_distance", 4, 4.0, "right"),
        ("sensing_distance", 4, 3.24, "wrong"),
        ("supply_voltage", [10, 30], [10.0, 30.0], "right"),
        ("voltage_drop", 2, None, "missed"),
        ("voltage_drop", None, 2.0, "invented"),
        ("voltage_drop", None, None, "absent"),
        ("thread", "?", "M12x1", None),
    ],
)
def test_judge(field, expected, got, outcome):
    assert judge(field, expected, got) == outcome


def test_every_label_names_every_field():
    sheets = json.loads((ROOT / "labels.json").read_text("utf-8"))
    assert all(set(s["values"]) == set(BY_ID) for s in sheets)
