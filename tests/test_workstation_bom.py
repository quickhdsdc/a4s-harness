"""BoM asset identities, resolvable part relations and additive provisioning."""

from copy import deepcopy
import io
import json
from pathlib import Path
import xml.etree.ElementTree as ET
from zipfile import ZipFile

from basyx.aas.adapter.json import read_aas_json_file

from a4s.machines.drilling_riveting.bom import (
    BOM_ID,
    BOM_TEMPLATE_ID,
    IDTA_BOM_TEMPLATE_ID,
    ROBOT_TYPE_ID,
    add_bom_models,
)
from a4s.machines.drilling_riveting.model import BASE, CELL_ID

SEED = Path(__file__).resolve().parents[1] / "BaSyxMinimal/aas/drilling-riveting-workstation.json"


def environment():
    return json.loads(SEED.read_text(encoding="utf-8"))


def test_startup_seed_does_not_redeclare_collection_bom_template():
    with ZipFile(SEED.with_name("CollectionofSMTs.aasx")) as archive:
        name = next(n for n in archive.namelist() if n.endswith(".aas.xml"))
        root = ET.fromstring(archive.read(name))
    namespace = root.tag.split("}", 1)[0] + "}"
    template_ids = {n.findtext(namespace + "id") for n in root.findall(
        namespace + "submodels/" + namespace + "submodel"
    )}
    assert IDTA_BOM_TEMPLATE_ID in template_ids
    own = {s["id"] for s in environment()["submodels"]}
    assert IDTA_BOM_TEMPLATE_ID not in own
    assert BOM_TEMPLATE_ID in own
    assert BOM_TEMPLATE_ID not in template_ids


def walk(node):
    yield node
    for key in ("submodelElements", "statements"):
        for child in node.get(key, []):
            yield from walk(child)


def test_bom_entities_identify_independent_assets_and_part_relations_resolve():
    env = environment()
    shells = {s["id"]: s for s in env["assetAdministrationShells"]}
    sm = next(s for s in env["submodels"] if s["id"] == BOM_ID)
    assert sm["kind"] == "Instance"
    entry, archetype = sm["submodelElements"]
    assert archetype["value"] == "OneDown"
    assert entry["globalAssetId"] == shells[CELL_ID]["assetInformation"]["globalAssetId"]
    children = {n["idShort"]: n for n in entry["statements"] if n["modelType"] == "Entity"}
    assert set(children) == {"r1", "r2", "fixture"}
    for key, child in children.items():
        assert child["entityType"] == "SelfManagedEntity"
        assert (
            child["globalAssetId"]
            == shells[BASE + "asset:" + key + ":01"]["assetInformation"]["globalAssetId"]
        )
        assert not child["statements"]
    relations = [n for n in entry["statements"] if n["modelType"] == "RelationshipElement"]
    assert len(relations) == 3
    targets = set()
    for relation in relations:
        assert relation["semanticId"]["keys"][0]["value"].endswith("/HasPart/1/0")
        assert relation["first"]["keys"] == [
            {"type": "Submodel", "value": BOM_ID},
            {"type": "Entity", "value": "EntryNode"},
        ]
        assert relation["second"]["keys"][:-1] == relation["first"]["keys"]
        targets.add(relation["second"]["keys"][-1]["value"])
    assert targets == set(children)
    assert not any(
        q.get("kind") == "TemplateQualifier" for n in walk(sm) for q in n.get("qualifiers", [])
    )
    assert "EMPTY" not in json.dumps(sm)
    # Deserialize both the standard SMT and its populated instance strictly.
    read_aas_json_file(io.StringIO(json.dumps(env)), failsafe=False)


def test_adding_bom_preserves_existing_models_and_is_idempotent():
    env = environment()
    env["submodels"] = [s for s in env["submodels"] if s["id"] not in (BOM_ID, BOM_TEMPLATE_ID)]
    for shell in env["assetAdministrationShells"]:
        shell["submodels"] = [
            r for r in shell["submodels"] if r["keys"][0]["value"] not in (BOM_ID, BOM_TEMPLATE_ID)
        ]
    before = deepcopy(env)
    add_bom_models(env)
    assert env["submodels"][: len(before["submodels"])] == before["submodels"]
    shells = {s["id"]: s for s in env["assetAdministrationShells"]}
    for old in before["assetAdministrationShells"]:
        actual = deepcopy(shells[old["id"]])
        expected_id = {CELL_ID: BOM_ID, ROBOT_TYPE_ID: BOM_TEMPLATE_ID}.get(old["id"])
        if expected_id:
            assert actual["submodels"].pop()["keys"][0]["value"] == expected_id
        assert actual == old
    once = deepcopy(env)
    add_bom_models(env)
    assert env == once
