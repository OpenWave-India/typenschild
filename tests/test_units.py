import pytest

from typenschild.fields import BY_ID
from typenschild.units import implausible, measures, parse, to_number


@pytest.mark.parametrize(
    "raw, number", [("2,000", 2000), ("4,00", 4), ("6,48", 6.48), ("3'000", 3000), ("1.5", 1.5), ("1.234,5", 1234.5)]
)
def test_numbers_in_english_and_german_style(raw, number):
    assert to_number(raw) == number


@pytest.mark.parametrize(
    "raw, unit, expected",
    [
        ("10…30 VDC", "V", [10, 30]),
        ("10–30 VDC", "V", [10, 30]),  # an en dash is a range here ...
        ("–25 °C ... +75 °C", "°C", [-25, 75]),  # ... and a minus here
        ("-40 ... 70 °C (-40 ... 158 °F)", "°C", [-40, 70]),
        ("2.5 kHz", "Hz", [2500]),
        ("≤ 0.2 A", "mA", [200]),
        ("Ø 12 x 65 mm", "mm", [65]),
        ("IP67", "mm", []),
    ],
)
def test_measures(raw, unit, expected):
    assert measures(raw, unit) == expected


@pytest.mark.parametrize(
    "field, raw, expected",
    [
        ("switching_frequency", "0 ... 800 Hz", 800),
        ("supply_voltage", "24 V", None),  # one number is no range
        ("mounting", "nicht bündig", "non-flush"),
        ("mounting", "Quasi-flush", "quasi-flush"),
        ("switching_function", "Complementary", "NO+NC"),
        ("switching_function", "Schließer (NO)", "NO"),
        ("thread", "Threaded barrel, M12 × 1", "M12x1"),
        ("protection", "IP67 1)", "IP67"),
        ("protection", "II", None),
    ],
)
def test_parse(field, raw, expected):
    assert parse(BY_ID[field], raw) == expected


def test_implausible_values_are_named():
    values = {"sensing_distance": 40.0, "thread": "M12x1", "no_load_current": 300.0, "load_current": 200.0}
    assert implausible(values) == {"sensing_distance": "too_far_for_size", "no_load_current": "above_load_current"}
    assert implausible({"supply_voltage": [10.0, 3000.0]}) == {"supply_voltage": "out_of_range"}
