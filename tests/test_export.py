import json

import pytest

from typenschild import export
from typenschild.evidence import by_rules
from typenschild.pdf import read_pdf

SOURCE = {"name": "sample.pdf", "sha256": "0" * 64}
ADDRESS = {"postal_code": "70173", "city": "Stuttgart", "country": "DE"}


@pytest.fixture(scope="module")
def values(sample):
    return [v | {"review": "accepted" if v["status"] == "found" else None} for v in by_rules(read_pdf(sample))]


def find(elements, name):
    return next(e for e in elements if e.get("idShort") == name)


def test_reviewed_sample_becomes_a_valid_complete_shell(values):
    env = export.build(values, SOURCE, ADDRESS)
    assert export.missing(env) == []
    aasx, plain = export.to_files(env)
    assert [c["ok"] for c in export.check(aasx)] == [True, True]
    assert len(json.loads(plain)["submodels"]) == 2


def test_only_reviewed_values_go_in_and_keep_their_source(values):
    env = export.build(values, SOURCE, ADDRESS)
    text = json.dumps(env)
    assert "SwitchingFrequency" not in text  # the sample contradicts itself there, so nobody accepted it
    assert "page 1: 10 ... 30 V DC" in text
    plate = env["submodels"][0]["submodelElements"]
    assert find(plate, "ArticleNumber")["qualifiers"][0]["value"] == "page 1: 990412"


def test_names_and_meanings_come_from_the_official_template(values):
    plate = export.build(values, SOURCE, ADDRESS)["submodels"][0]
    official = export.template("DigitalNameplate")
    assert plate["semanticId"] == official["semanticId"]
    assert find(plate["submodelElements"], "ManufacturerName")["semanticId"] == \
        export.child(official, "ManufacturerName")["semanticId"]


def test_missing_required_fields_are_listed(values):
    assert "Nameplate/AddressInformation" in export.missing(export.build(values, SOURCE, {}))


def test_nothing_accepted_is_an_error():
    with pytest.raises(export.ExportError):
        export.build([], SOURCE, {})


def test_a_broken_file_fails_the_check():
    assert not any(c["ok"] for c in export.check(b"not a zip"))
