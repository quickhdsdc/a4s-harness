"""Semantic portability, standard capability references and value-preserving migration."""

from copy import deepcopy
import io
import json
from pathlib import Path
import runpy
from types import SimpleNamespace
import xml.etree.ElementTree as ET
from zipfile import ZipFile

import httpx
import pytest

from a4s.aasctl.client import BasyxClient, Endpoint
from a4s.machines.drilling_riveting import service
from a4s.machines.drilling_riveting.model import BASE, STATE_ID, SKILLS_ID, SPEC_ID, encode
from a4s.machines.drilling_riveting.semantics import children, domain_key, concepts_for, enrich
from a4s.machines.drilling_riveting.standards import capability_id, offered_capabilities

ROOT = Path(__file__).resolve().parents[1]


def walk(node):
    yield node
    for child in children(node):
        yield from walk(child)


@pytest.fixture(scope="module")
def onboard():
    return runpy.run_path(str(ROOT / "scripts/onboard-drilling-workstation.py"))


@pytest.fixture(scope="module")
def environment(onboard):
    from basyx.aas.adapter.xml import read_aas_xml_file
    from basyx.aas.adapter.json import write_aas_json_file

    with ZipFile(ROOT / "BaSyxMinimal/aas/CollectionofSMTs.aasx") as archive:
        name = next(n for n in archive.namelist() if n.endswith(".aas.xml"))
        root = ET.fromstring(archive.read(name))
    namespace = root.tag.split("}", 1)[0] + "}"
    source = root.find(namespace + "submodels")
    for child in list(root):
        if child is not source:
            root.remove(child)
    for child in list(source):
        if child.findtext(namespace + "id") not in onboard["STANDARD"].values():
            source.remove(child)
    store = read_aas_xml_file(io.BytesIO(ET.tostring(root)), failsafe=False)
    output = io.StringIO()
    write_aas_json_file(output, store)
    standards = {sm["id"]: sm for sm in json.loads(output.getvalue())["submodels"]}
    client = SimpleNamespace(get_submodel=lambda key: deepcopy(standards[key]))
    return onboard["build_environment"](client, "http://localhost:8001")


class Repository:
    def __init__(self, environment):
        self.models = {sm["id"]: deepcopy(sm) for sm in environment["submodels"]}

    def get_submodel(self, identifier):
        return deepcopy(self.models[identifier])

    def replace_submodel(self, identifier, body):
        self.models[identifier] = deepcopy(body)

    def get_shell(self, identifier):
        return {"id": identifier}


def test_complete_seed_strictly_deserializes_and_carries_standard_concepts(environment):
    from basyx.aas.adapter.json import read_aas_json_file

    result = read_aas_json_file(io.StringIO(json.dumps(environment)), failsafe=False)
    assert len(result) == len(environment["submodels"]) + len(
        environment["assetAdministrationShells"]
    ) + len(environment["conceptDescriptions"])
    assert any(
        c["id"].startswith("https://admin-shell.io/idta/CapabilityDescription/")
        for c in environment["conceptDescriptions"]
    )


def test_owned_smes_are_camel_case_described_and_resolve_to_defined_concepts(environment):
    import re

    cds = {cd["id"]: cd for cd in environment["conceptDescriptions"]}
    for sm in environment["submodels"]:
        semantic = sm.get("semanticId", {}).get("keys", [{}])[0].get("value", "")
        if not semantic.startswith(BASE):
            continue
        for node in walk(sm):
            assert any(
                d["language"] == "en" and len(d["text"]) > 12 for d in node.get("description", [])
            )
            if node["modelType"] != "Submodel":
                assert re.fullmatch("[a-z][A-Za-z0-9]*", node["idShort"])
            for key in node["semanticId"]["keys"]:
                concept = cds[key["value"]]
                definition = concept["embeddedDataSpecifications"][0]["dataSpecificationContent"][
                    "definition"
                ]
                assert any(d["language"] == "en" and d["text"] for d in definition)


def test_quantity_units_are_iec61360_metadata_and_unknown_units_stay_unknown(environment):
    repo = Repository(environment)
    cds = {cd["id"]: cd for cd in environment["conceptDescriptions"]}
    parameters = repo.models[SPEC_ID]["submodelElements"][0]["value"]
    expected = {
        "spindleSpeed": "r/min",
        "feedRate": "mm/min",
        "clampForce": "daN",
        "rivetTime": "ms",
        "rivetTorque": "%",
        "airPressure": "MPa",
    }
    for node in parameters:
        content = cds[node["semanticId"]["keys"][0]["value"]]["embeddedDataSpecifications"][0][
            "dataSpecificationContent"
        ]
        if node["idShort"] in expected:
            assert content["unit"] == expected[node["idShort"]]
        if node["idShort"] == "countersinkOffset":
            assert "unit" not in content
            assert "does not specify its unit" in next(
                d["text"] for d in content["definition"] if d["language"] == "en"
            )
    event = enrich(encode("details", {"spindle_speed": {"before": 9000, "after": 8000}}))
    assert {
        cd["embeddedDataSpecifications"][0]["dataSpecificationContent"].get("unit")
        for cd in concepts_for([event])
        if ":quantity-" in cd["id"]
    } == {"r/min"}


def resolve(models, reference):
    keys = reference["keys"]
    node = models[keys[0]["value"]]
    for key in keys[1:]:
        node = next(c for c in children(node) if c.get("idShort") == key["value"])
        assert node["modelType"] == key["type"]
    return node


def test_standard_capabilities_and_skill_relationships_resolve_in_both_directions(environment):
    repo = Repository(environment)
    assert "hole_making" in offered_capabilities(repo.models[capability_id("r1")])
    assert "hole_making" not in offered_capabilities(repo.models[capability_id("r2")])
    for contract in repo.models[SKILLS_ID]["submodelElements"]:
        link = next(c for c in contract["value"] if c["modelType"] == "ReferenceElement")
        assert resolve(repo.models, link["value"])["modelType"] == "Capability"
    count = 0
    for resource in ("r1", "r2", "fixture"):
        for node in walk(repo.models[capability_id(resource)]):
            if node["modelType"] == "RelationshipElement":
                assert resolve(repo.models, node["first"])["modelType"] == "Capability"
                assert resolve(repo.models, node["second"])["modelType"] == "Operation"
                count += 1
    assert count == 14


def test_role_matching_observes_idta_capabilities_instead_of_legacy_comma_strings(environment):
    repo = Repository(environment)
    model = repo.models[capability_id("r1")]
    provided = model["submodelElements"][0]
    provided["value"] = [c for c in provided["value"] if c["idShort"] != "holeMaking"]
    before = repo.get_submodel(STATE_ID)
    state = service.read_state(repo)[1]
    with pytest.raises(service.WorkcellError, match="does not provide capabilities"):
        service.mutate(
            repo,
            "scenario",
            state["revision"],
            {"scenario": "panel_drilling_riveting", "roles": state["roles"]},
        )
    assert repo.get_submodel(STATE_ID) == before


def test_role_matching_observes_standard_required_capabilities(environment):
    repo = Repository(environment)
    sets = repo.models[capability_id("cell")]["submodelElements"]
    tool = next(s for s in sets if s["idShort"] == "RequiredPanelDrillingRivetingTool")
    backing = next(s for s in sets if s["idShort"] == "RequiredPanelDrillingRivetingBacking")
    tool["value"].append(deepcopy(next(c for c in backing["value"] if c["idShort"] == "support")))
    before = repo.get_submodel(STATE_ID)
    state = service.read_state(repo)[1]
    with pytest.raises(service.WorkcellError, match="does not provide capabilities"):
        service.mutate(
            repo,
            "scenario",
            state["revision"],
            {"scenario": "panel_drilling_riveting", "roles": state["roles"]},
        )
    assert repo.get_submodel(STATE_ID) == before


def test_profile_aas_link_uses_actual_camel_case_path_but_http_keys_stay_compatible(environment):
    repo = Repository(environment)
    result = service.snapshot(repo)
    profile = next(p for p in result["profiles"] if p["key"] == "pcd_07_c")
    assert profile["aas_path"] == "profiles.pcd07C"
    assert result["state"]["profile_key"] == "pcd_04_b"
    assert "spindle_speed" in result["state"]["parameters"]
    assert "profileSnapshot" in {e["idShort"] for e in repo.models[STATE_ID]["submodelElements"]}


def test_dictionary_client_follows_pagination_for_portable_exports():
    with BasyxClient(Endpoint("http://basyx.test")) as client:
        client._http.close()
        calls = []

        def respond(request):
            calls.append(dict(request.url.params))
            if request.url.params.get("cursor") == "second":
                return httpx.Response(200, json={"result": [{"id": "b"}], "paging_metadata": {}})
            return httpx.Response(
                200, json={"result": [{"id": "a"}], "paging_metadata": {"cursor": "second"}}
            )

        client._http = httpx.Client(
            base_url="http://basyx.test", transport=httpx.MockTransport(respond)
        )
        assert [c["id"] for c in client.list_concept_descriptions(limit=1)] == ["a", "b"]
        assert calls == [{"limit": "1"}, {"limit": "1", "cursor": "second"}]


def test_metadata_migration_preserves_running_values_and_all_history(
    environment, onboard, tmp_path, monkeypatch
):
    repo = Repository(environment)
    state = service.read_state(repo)[1]
    service.mutate(repo, "start", state["revision"])
    state = service.read_state(repo)[1]
    service.mutate(repo, "advance", state["revision"])
    before = service.read_state(repo)[1]
    # Reproduce the original deployment wire names, including old operation casing.
    for sm in repo.models.values():
        if not sm["id"].startswith(BASE) or sm["id"] == capability_id("cell"):
            continue
        for node in walk(sm):
            if node["modelType"] == "Submodel":
                continue
            node["idShort"] = domain_key(node)
            if node["modelType"] == "Operation":
                node["idShort"] = "Execute"
    repo.concepts = {cd["id"]: deepcopy(cd) for cd in environment["conceptDescriptions"]}
    repo.list_concept_descriptions = lambda: list(repo.concepts.values())
    repo.create_concept_description = lambda cd: repo.concepts.update({cd["id"]: deepcopy(cd)})
    upgrade = onboard["upgrade_semantics"]
    monkeypatch.setitem(upgrade.__globals__, "ROOT", tmp_path)
    report = upgrade(repo, "http://localhost:8001")
    assert report["execution_values_preserved"]
    assert service.read_state(repo)[1] == before
    assert len(report["submodels"]) == 12
    assert Path(report["backup"], "before.json").is_file()
    assert "profileSnapshot" in {e["idShort"] for e in repo.models[STATE_ID]["submodelElements"]}


def test_export_includes_supplemental_capability_concepts(environment):
    from a4s.server.aas_routes import _referenced_concepts

    repo = Repository(environment)
    repo.list_concept_descriptions = lambda: environment["conceptDescriptions"]
    selected = _referenced_concepts(repo, [repo.models[capability_id("r1")]])
    assert BASE + "concept:capability:hole_making" in {c["id"] for c in selected}


def test_new_runtime_event_concepts_are_created_before_state_write(environment):
    repo = Repository(environment)
    repo.endpoint = SimpleNamespace(base_url="memory://runtime-semantic-test", token=None)
    repo.concepts = {}
    order = []
    repo.list_concept_descriptions = lambda: []

    def concept(cd):
        repo.concepts[cd["id"]] = cd
        order.append("concept")

    repo.create_concept_description = concept
    original = repo.replace_submodel

    def replace(identifier, body):
        order.append("state")
        original(identifier, body)

    repo.replace_submodel = replace
    before = service.read_state(repo)[1]
    service.mutate(repo, "recipe", before["revision"], {"parameters": {"spindle_speed": 8500}})
    assert order[-1] == "state" and "concept" in order
    for node in walk(repo.models[STATE_ID]):
        for key in node.get("semanticId", {}).get("keys", []):
            assert key["value"] in repo.concepts


def test_catalog_discovery_is_restored_additively_after_a_fresh_seed_load(environment):
    from a4s.machines.drilling_riveting.standards import (
        CAPABILITY_PROFILE,
        ensure_capability_catalog_reference,
    )

    repo = Repository(environment)
    shell = {
        "id": "catalog",
        "idShort": "CollectionofSMTs",
        "submodels": [
            {"type": "ModelReference", "keys": [{"type": "Submodel", "value": "existing-template"}]}
        ],
    }
    repo.list_shells = lambda limit: [deepcopy(shell)]
    repo.add_submodel_ref = lambda identifier, reference: shell["submodels"].append(reference)
    assert ensure_capability_catalog_reference(repo)
    assert [r["keys"][0]["value"] for r in shell["submodels"]] == [
        "existing-template",
        CAPABILITY_PROFILE,
    ]
    assert not ensure_capability_catalog_reference(repo)


def test_project_dictionary_does_not_depend_on_model_traversal_order(environment):
    models = [sm for sm in environment["submodels"] if sm["id"].startswith(BASE)]
    normal = {c["id"]: c for c in concepts_for(models)}
    reversed_models = {c["id"]: c for c in concepts_for(list(reversed(models)))}
    assert normal == reversed_models
