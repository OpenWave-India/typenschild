import json

from fastapi.testclient import TestClient

from typenschild.server import app

client = TestClient(app, base_url="http://127.0.0.1")


def test_pdf_to_shell_over_http(sample):
    reply = client.post("/api/extract?engine=rules", content=sample, headers={"content-type": "application/pdf"})
    document, done = map(json.loads, reply.text.splitlines())
    values = [v | {"review": "accepted"} for v in done["values"] if v["status"] == "found"]
    source = {"name": "sample.pdf", "sha256": document["sha256"]}
    result = client.post("/api/export", json={"values": values, "source": source}).json()
    assert all(c["ok"] for c in result["checks"])
    assert result["missing"] == ["Nameplate/AddressInformation"]


def test_other_websites_cannot_use_the_server(sample):
    assert client.get("/api/info", headers={"host": "evil.example"}).status_code == 400
    assert client.post("/api/extract", content=sample, headers={"content-type": "text/plain"}).status_code == 400


def test_wrong_kind_of_value_is_refused_not_crashed():
    bad = [{"id": "supply_voltage", "value": "ten", "review": "edited"}]
    reply = client.post("/api/export", json={"values": bad, "source": {"name": "a", "sha256": "0" * 64}})
    assert reply.status_code == 400
