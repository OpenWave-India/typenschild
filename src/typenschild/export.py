"""Reviewed values to an Asset Administration Shell, built on the official IDTA templates.

Element names and semantic ids are copied from the template files, never typed by hand here.
"""

import io
import json
import re
import uuid
from functools import cache
from importlib.resources import files

from basyx.aas import model
from basyx.aas.adapter.aasx import AASXReader, AASXWriter, DictSupplementaryFileContainer
from basyx.aas.adapter.json import read_aas_json_file, write_aas_json_file

from .fields import BY_ID

BASE = "https://github.com/OpenWave-India/typenschild"
ARBITRARY = "https://admin-shell.io/SMT/General/Arbitrary"
SECTIONS = {"sensing": "Sensing", "electrical": "Electrical", "mechanical": "Mechanical"}

# What we ask in plain words, and what the UI must collect because datasheets rarely print it.
DEFINITIONS = {
    "sensing_distance": "Distance at which a standard steel target approaching the sensor switches it.",
    "mounting": "How close to surrounding metal the sensor may be installed.",
    "switching_frequency": "Highest number of switching operations per second.",
    "supply_voltage": "Voltage range in which the sensor works.",
    "output_type": "Type of the transistor output.",
    "switching_function": "State of the output while no target is present.",
    "load_current": "Highest current the output may carry.",
    "no_load_current": "Current the sensor draws without a load.",
    "voltage_drop": "Voltage lost across the closed output.",
    "thread": "Thread or diameter of the housing.",
    "housing_length": "Overall length of the housing.",
    "housing_material": "Material of the housing.",
    "connection": "How the sensor is wired.",
    "ambient_temperature": "Air temperature range in which the sensor may run.",
    "protection": "Protection against dust and water as an IP code.",
}


class ExportError(Exception):
    """Carries a code the UI translates."""


@cache
def template(name: str) -> dict:
    file = next(f for f in files("typenschild.templates").iterdir() if f.name.endswith(f"_{name}.json"))
    return json.loads(file.read_text("utf-8"))["submodels"][0]


def child(parent: dict, name: str) -> dict:
    return next(e for e in parent.get("submodelElements") or parent["value"] if e.get("idShort") == name)


def fill(element: dict, value) -> dict:
    """An instance of one template element: same name, type and meaning, with our value."""
    out = {k: element[k] for k in ("idShort", "modelType", "semanticId", "valueType", "typeValueListElement",
                                   "valueTypeListElement", "semanticIdListElement", "orderRelevant") if k in element}
    if element["modelType"] == "MultiLanguageProperty":
        value = [{"language": "en", "text": value}]
    return out | {"value": value}


def external(iri: str) -> dict:
    return {"type": "ExternalReference", "keys": [{"type": "GlobalReference", "value": iri}]}


def evidence(item: dict, source: dict) -> list[dict]:
    """Where the value came from, kept inside the AAS so it travels with the file."""
    if item["review"] == "edited":
        place = "entered by a person"
    else:
        place = f"page {item['page']}: {item['raw']}"
    return [
        {"type": "typenschild/source", "valueType": "xs:string", "value": place, "kind": "ConceptQualifier"},
        {"type": "typenschild/sourceFile", "valueType": "xs:string", "kind": "ConceptQualifier",
         "value": f"{source['name']} sha256:{source['sha256']}"},
    ]


def named(parent: dict, name: str, field_id: str, items: dict, source: dict) -> list[dict]:
    """A template element filled from a reviewed value, with its evidence. Empty if there is no value."""
    if field_id not in items:
        return []
    return [fill(child(parent, name), text(items, field_id)) | {"qualifiers": evidence(items[field_id], source)}]


def nameplate(items: dict, source: dict, extra: dict) -> dict:
    t = template("DigitalNameplate")
    elements = []
    if extra.get("product_uri"):
        elements.append(fill(child(t, "ProductTypeId"), extra["product_uri"]))
    elements += named(t, "ManufacturerName", "manufacturer", items, source)
    address = child(t, "AddressInformation")
    lines = {"PostalCode": extra.get("postal_code"), "CityName": extra.get("city"),
             "CountryCode": extra.get("country")}
    if any(lines.values()):
        elements.append(fill(address, [fill(child(address, k), v) for k, v in lines.items() if v]))
    elements += named(t, "ModelNameOfProduct", "type_code", items, source)
    elements += named(t, "ArticleNumber", "article_number", items, source)
    return submodel(t, elements)


def technical_data(items: dict, source: dict) -> dict:
    t = template("TechnicalData")
    general = child(t, "GeneralInformation")
    known = {"ManufacturerName": "manufacturer", "ManufacturerProductDesignation": "type_code",
             "ManufacturerArticleNumber": "article_number", "ManufacturerOrderCode": "article_number"}
    elements = [fill(general, [e for k, v in known.items() for e in named(general, k, v, items, source)])]
    sections = []
    for group, title in SECTIONS.items():
        rows = [technical(item, source) for item in items.values() if BY_ID[item["id"]].group == group]
        if rows:
            sections.append({"modelType": "SubmodelElementCollection", "idShort": title,
                             "semanticId": external(ARBITRARY), "value": rows})
    if sections:
        areas = child(t, "TechnicalPropertyAreas")
        area = fill(areas["value"][0], sections)
        area.pop("idShort", None)  # list items have no name
        elements.append(fill(areas, [area]))
    return submodel(t, elements)


def technical(item: dict, source: dict) -> dict:
    field, value = BY_ID[item["id"]], item["value"]
    row = {"idShort": "".join(p.capitalize() for p in field.id.split("_")),
           "displayName": [{"language": "en", "text": field.en}, {"language": "de", "text": field.de}],
           "semanticId": {"type": "ModelReference",
                          "keys": [{"type": "ConceptDescription", "value": concept_id(field.id)}]},
           "qualifiers": evidence(item, source)}
    if field.kind == "range":
        return row | {"modelType": "Range", "valueType": "xs:double", "min": str(value[0]), "max": str(value[1])}
    kind = "xs:double" if field.kind == "number" else "xs:string"
    return row | {"modelType": "Property", "valueType": kind, "value": str(value)}


def submodel(t: dict, elements: list) -> dict:
    return {"modelType": "Submodel", "id": f"urn:uuid:{uuid.uuid4()}", "idShort": t["idShort"],
            "kind": "Instance", "semanticId": t["semanticId"], "administration": t["administration"],
            "submodelElements": elements}


def concept_id(field_id: str) -> str:
    return f"{BASE}/concept/{field_id}/1"


def concept(field_id: str) -> dict:
    """Our own short definition. ECLASS text is licensed, so none of it is copied here."""
    field = BY_ID[field_id]
    content = {
        "modelType": "DataSpecificationIec61360",
        "preferredName": [{"language": "en", "text": field.en}, {"language": "de", "text": field.de}],
        "definition": [{"language": "en", "text": DEFINITIONS[field_id]}],
        "dataType": "REAL_MEASURE" if field.unit else "STRING",
    }
    if field.unit:
        content["unit"] = field.unit
    return {"modelType": "ConceptDescription", "id": concept_id(field_id),
            "idShort": "".join(p.capitalize() for p in field_id.split("_")),
            "embeddedDataSpecifications": [{
                "dataSpecification": external(
                    "https://admin-shell.io/DataSpecificationTemplates/DataSpecificationIec61360/3/0"),
                "dataSpecificationContent": content}]}


def text(items: dict, field_id: str) -> str | None:
    return str(items[field_id]["value"]) if field_id in items else None


def build(values: list[dict], source: dict, extra: dict) -> dict:
    """AAS environment as JSON. Only values a person accepted or edited go in."""
    items = {v["id"]: v for v in values
             if v["id"] in BY_ID and v.get("review") in ("accepted", "edited") and v["value"] is not None}
    if not items:
        raise ExportError("nothing_accepted")
    submodels = [nameplate(items, source, extra), technical_data(items, source)]
    name = "_".join(filter(None, [text(items, "manufacturer"), text(items, "type_code")])) or "sensor"
    asset = extra.get("product_uri") or f"urn:uuid:{uuid.uuid5(uuid.NAMESPACE_URL, name)}"
    shell = {
        "modelType": "AssetAdministrationShell", "id": f"urn:uuid:{uuid.uuid4()}",
        "idShort": ("AAS_" + re.sub(r"\W+", "_", name, flags=re.ASCII)).rstrip("_")[:128],
        "assetInformation": {"assetKind": "Type", "globalAssetId": asset},
        "submodels": [{"type": "ModelReference", "keys": [{"type": "Submodel", "value": s["id"]}]}
                      for s in submodels],
    }
    return {"assetAdministrationShells": [shell], "submodels": submodels,
            "conceptDescriptions": [concept(i) for i in items if i in DEFINITIONS]}


def missing(env: dict) -> list[str]:
    """Elements the IDTA templates require (cardinality One) that are not filled in."""
    gaps = []

    def walk(t_elements, elements, path):
        names = {e.get("idShort"): e for e in elements}
        for t in t_elements:
            rule = next((q["value"] for q in t.get("qualifiers", []) if q["type"].endswith("Cardinality")), "")
            here = names.get(t.get("idShort"))
            if here is None:
                if rule in ("One", "OneToMany"):
                    gaps.append(f"{path}/{t['idShort']}")
            elif t["modelType"] == "SubmodelElementCollection":
                walk(t["value"] or [], here["value"], f"{path}/{t['idShort']}")

    for sub in env["submodels"]:
        t = template("DigitalNameplate" if sub["idShort"] == "Nameplate" else "TechnicalData")
        walk(t["submodelElements"], sub["submodelElements"], sub["idShort"])
    return gaps


def to_files(env: dict) -> tuple[bytes, bytes]:
    """The same content as .aasx and .json, written by the BaSyx SDK in strict mode."""
    store = read_aas_json_file(io.StringIO(json.dumps(env)), failsafe=False)
    aasx = io.BytesIO()
    shell = next(o for o in store if isinstance(o, model.AssetAdministrationShell))
    with AASXWriter(aasx) as writer:
        writer.write_aas(shell.id, store, DictSupplementaryFileContainer(), write_json=True)
    plain = io.StringIO()
    write_aas_json_file(plain, store, indent=2)
    return aasx.getvalue(), plain.getvalue().encode()


def check(aasx: bytes) -> list[dict]:
    """Two independent readers: BaSyx (strict) and the IDTA-hosted aas-test-engines."""
    from aas_test_engines import file as engine

    report = []
    try:
        store = model.DictIdentifiableStore()
        with AASXReader(io.BytesIO(aasx), failsafe=False) as reader:
            reader.read_into(store, DictSupplementaryFileContainer())
        report.append({"tool": "Eclipse BaSyx Python SDK", "ok": True, "detail": f"{len(store)} objects read"})
    except Exception as error:  # noqa: BLE001 - any failure to read the file back is the finding itself
        report.append({"tool": "Eclipse BaSyx Python SDK", "ok": False, "detail": str(error)[:500]})
    result = engine.check_aasx_file(io.BytesIO(aasx))
    lines = [] if result.ok() else [x.strip() for x in result.to_lines()]
    report.append({"tool": "aas-test-engines", "ok": result.ok(), "detail": "\n".join(lines)[:1500]})
    return report
