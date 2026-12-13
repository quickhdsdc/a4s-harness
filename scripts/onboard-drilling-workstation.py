"""Provision additively, with explicit contract refresh and original-state migration."""

from __future__ import annotations

import argparse
from copy import deepcopy
from datetime import datetime
import json
from pathlib import Path
import io
import xml.etree.ElementTree as ET
from zipfile import ZipFile

from a4s.aasctl.client import AasHttpError, BasyxClient, Endpoint
from a4s.aasctl.smt import instantiate
from a4s.machines.drilling_riveting.bom import add_bom_models
from a4s.machines.drilling_riveting.semantics import concepts_for, domain_key, enrich, children
from a4s.machines.drilling_riveting.standards import (
    build_capability_models,
    capability_id,
    attach_capability_references,
)
from a4s.machines.drilling_riveting.model import (
    BASE,
    CELL_ID,
    STATE_ID,
    SPEC_ID,
    SKILLS_ID,
    SCENARIO_ID,
    PROFILE_ID,
    DATA_ID,
    custom_models,
    decode,
    labels,
    ref,
)

ROOT = Path(__file__).resolve().parents[1]
STANDARD = {
    "Nameplate": "https://admin-shell.io/idta/SubmodelTemplate/DigitalNameplate/3/0",
    "TechnicalData": "https://admin-shell.io/idta/SubmodelTemplate/TechnicalData/2/0",
}


def local_standard_concepts(models):
    """Read referenced CDs from the supplied archive, without editing the archive."""
    from basyx.aas.adapter.xml import read_aas_xml_file
    from basyx.aas.adapter.json import write_aas_json_file

    wanted = set()

    def scan(value):
        if isinstance(value, dict):
            for key in value.get("keys", []):
                if isinstance(key, dict) and key.get("value"):
                    wanted.add(key["value"])
            for child in value.values():
                scan(child)
        elif isinstance(value, list):
            for child in value:
                scan(child)

    scan(models)
    with ZipFile(ROOT / "BaSyxMinimal/aas/CollectionofSMTs.aasx") as archive:
        name = next(n for n in archive.namelist() if n.endswith(".aas.xml"))
        original = ET.fromstring(archive.read(name))
    namespace = original.tag.split("}", 1)[0] + "}"
    root = ET.Element(original.tag)
    cds = ET.SubElement(root, namespace + "conceptDescriptions")
    for concept in original.findall(
        namespace + "conceptDescriptions/" + namespace + "conceptDescription"
    ):
        if concept.findtext(namespace + "id") in wanted:
            cds.append(concept)
    store = read_aas_xml_file(io.BytesIO(ET.tostring(root)), failsafe=False)
    output = io.StringIO()
    write_aas_json_file(output, store)
    return json.loads(output.getvalue()).get("conceptDescriptions", [])


def populate(node, values):
    name = node.get("idShort")
    if name in values:
        node["value"] = (
            labels(values[name], values[name])
            if node["modelType"] == "MultiLanguageProperty"
            else values[name]
        )
    for child in node.get("value", []) if isinstance(node.get("value"), list) else []:
        if isinstance(child, dict) and "modelType" in child:
            populate(child, values)
    for child in node.get("submodelElements", []):
        populate(child, values)


def build_environment(client, service_url):
    standards = {name: client.get_submodel(identifier) for name, identifier in STANDARD.items()}
    instances, templates = custom_models(service_url)
    capability_instances, capability_templates, capability_concepts = build_capability_models()
    instances.extend(capability_instances)
    templates.extend(capability_templates)
    shells = []
    blueprint_id = BASE + "type:robot"
    blueprint = {
        "modelType": "AssetAdministrationShell",
        "id": blueprint_id,
        "idShort": "DrillingRivetingRobotType",
        "displayName": labels("钻铆机器人模板", "Drilling and riveting robot template"),
        "assetInformation": {"assetKind": "Type", "globalAssetId": BASE + "asset-type:robot"},
        "submodels": [ref(v, "Submodel") for v in STANDARD.values()]
        + [ref(t["id"], "Submodel") for t in templates],
    }
    shells.append(blueprint)
    for key, name, manufacturer, designation in [
        (
            "cell",
            "DualRobotDrillingRivetingCell01",
            "A4S demo",
            "Dual-robot drilling and riveting workstation",
        ),
        ("r1", "DrillingRivetingRobot01", "KUKA", "Tool-side drilling and riveting robot (demo)"),
        ("r2", "BackingRobot02", "KUKA", "Backing and support robot (demo)"),
        ("fixture", "PanelFixture01", "A4S demo", "Panel fixture and simulated metrology"),
    ]:
        ids = []
        for sm_name, template in standards.items():
            identifier = BASE + "sm:" + key + ":" + sm_name
            instance = instantiate(template, submodel_id=identifier).submodel
            # SerialNumber is optional in IDTA 02006, but useful for demo identity.
            if sm_name == "Nameplate":
                serial = next(
                    (
                        deepcopy(el)
                        for el in template["submodelElements"]
                        if el["idShort"] == "SerialNumber"
                    ),
                    None,
                )
                if serial:
                    serial.pop("qualifiers", None)
                    serial["value"] = "DEMO-" + key.upper() + "-01"
                    instance["submodelElements"].append(serial)
            populate(
                instance,
                {
                    "ManufacturerName": manufacturer,
                    "ManufacturerProductDesignation": designation,
                    "ManufacturerProductType": "Model not verified; demonstration asset",
                    "URIOfTheProduct": BASE + "asset:" + key + ":01",
                },
            )
            instance["description"] = labels(
                "从本地标准 SMT 实例化；DEMO 身份不代表实体铭牌。",
                "Instantiated from the maintained SMT. DEMO identity is not a physical nameplate.",
            )
            instances.append(instance)
            ids.append(identifier)
        if key == "cell":
            ids += [STATE_ID, SPEC_ID, SKILLS_ID, SCENARIO_ID, PROFILE_ID, DATA_ID]
        else:
            ids += [SKILLS_ID]
        ids.append(capability_id(key))
        shell = {
            "modelType": "AssetAdministrationShell",
            "id": CELL_ID if key == "cell" else BASE + "asset:" + key + ":01",
            "idShort": name,
            "displayName": labels(designation, designation),
            "assetInformation": {
                "assetKind": "Instance",
                "globalAssetId": BASE + "physical-demo:" + key + ":01",
            },
            "submodels": [ref(identifier, "Submodel") for identifier in ids],
        }
        if key in ("r1", "r2"):
            shell["derivedFrom"] = ref(blueprint_id, "AssetAdministrationShell")
        shells.append(shell)
    models = templates + instances
    concepts = {
        c["id"]: c
        for c in local_standard_concepts(list(standards.values()))
        + capability_concepts
        + concepts_for([sm for sm in models if sm["id"].startswith(BASE)])
    }
    return add_bom_models({
        "assetAdministrationShells": shells,
        "submodels": models,
        "conceptDescriptions": list(concepts.values()),
    })


def provision(client, environment):
    added = {"shells": 0, "submodels": 0, "concepts": 0, "catalog_refs": 0}
    existing_concepts = {c["id"] for c in client.list_concept_descriptions()}
    for concept in environment.get("conceptDescriptions", []):
        if concept["id"] not in existing_concepts:
            client.create_concept_description(concept)
            added["concepts"] += 1
    for kind, getter, creator in [
        ("submodels", client.get_submodel, client.create_submodel),
        ("assetAdministrationShells", client.get_shell, client.create_shell),
    ]:
        for item in environment[kind]:
            try:
                getter(item["id"])
            except AasHttpError as exc:
                if exc.status != 404:
                    raise
                creator(item)
                added["submodels" if kind == "submodels" else "shells"] += 1
    collection = next(
        shell for shell in client.list_shells(500) if shell.get("idShort") == "CollectionofSMTs"
    )
    existing = {key["value"] for r in collection.get("submodels", []) for key in r.get("keys", [])}
    for sm in environment["submodels"]:
        if sm["kind"] == "Template" and sm["id"] not in existing:
            client.add_submodel_ref(collection["id"], ref(sm["id"], "Submodel"))
            added["catalog_refs"] += 1
    # New extension references are additive, including when the shell already existed.
    for shell in environment["assetAdministrationShells"]:
        present = client.get_shell(shell["id"])
        refs = {key["value"] for r in present.get("submodels", []) for key in r.get("keys", [])}
        for reference in shell["submodels"]:
            if reference["keys"][0]["value"] not in refs:
                client.add_submodel_ref(shell["id"], reference)
    return added


def upgrade_semantics(client, service_url):
    """Change metadata/paths, preserving every decoded execution value and event."""
    own_ids = (STATE_ID, SPEC_ID, SKILLS_ID, SCENARIO_ID, PROFILE_ID, DATA_ID) + tuple(
        t["id"] for t in custom_models(service_url)[1]
    )
    before = [client.get_submodel(identifier) for identifier in own_ids]
    backup = (
        ROOT / "work/records" / ("aas-semantics-" + datetime.now().strftime("%Y%m%d-%H%M%S-%f"))
    )
    backup.mkdir(parents=True, exist_ok=False)
    (backup / "before.json").write_text(
        json.dumps({"submodels": before}, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    upgraded = []

    def business_values(node):
        if node["modelType"] == "Operation":
            return {
                "qualifiers": node.get("qualifiers", []),
                **{
                    key: {domain_key(v["value"]): decode(v["value"]) for v in node.get(key, [])}
                    for key in ("inputVariables", "outputVariables", "inoutputVariables")
                },
            }
        nested = list(children(node))
        if nested or node["modelType"] in ("Submodel", "SubmodelElementCollection"):
            return {
                (
                    "execute" if child["modelType"] == "Operation" else domain_key(child)
                ): business_values(child)
                for child in nested
                if domain_key(child) != "capability_reference"
            }
        return decode(node)

    for original in before:
        result = enrich(deepcopy(original))
        if result["id"] == SKILLS_ID:
            attach_capability_references(result)
        if business_values(original) != business_values(result):
            raise RuntimeError("Semantic migration changed values: " + result["id"])
        upgraded.append(result)
    existing = {c["id"] for c in client.list_concept_descriptions()}
    dictionary_refreshed = 0
    for concept in concepts_for(upgraded):
        if concept["id"] not in existing:
            client.create_concept_description(concept)
        elif hasattr(client, "replace_concept_description"):
            current = client.get_concept_description(concept["id"])
            old = current["embeddedDataSpecifications"][0]["dataSpecificationContent"]
            new = concept["embeddedDataSpecifications"][0]["dataSpecificationContent"]
            if (old.get("unit"), old.get("dataType")) != (new.get("unit"), new.get("dataType")):
                raise RuntimeError(
                    "Version the changed quantity concept instead of overwriting its meaning: "
                    + concept["id"]
                )
            if current != concept:
                client.replace_concept_description(concept["id"], concept)
                if client.get_concept_description(concept["id"]) != concept:
                    raise RuntimeError("ConceptDescription refresh readback failed")
                dictionary_refreshed += 1
    refreshed = []
    for original, result in zip(before, upgraded):
        if client.get_submodel(original["id"]) != original:
            raise RuntimeError("AAS changed during migration; no overwrite: " + original["id"])
        if result != original:
            client.replace_submodel(result["id"], result)
        if client.get_submodel(result["id"]) != result:
            raise RuntimeError("Semantic migration readback failed: " + result["id"])
        refreshed.append(result["id"])
    capability_instances, capability_templates, _ = build_capability_models()
    capability_before = []
    capability_metadata_refreshed = []

    def copy_names(current, desired):
        if "displayName" in desired:
            current["displayName"] = deepcopy(desired["displayName"])
        by_name = {child.get("idShort"): child for child in children(desired)}
        for child in children(current):
            candidate = by_name.get(child.get("idShort"))
            if candidate and candidate["modelType"] == child["modelType"]:
                copy_names(child, candidate)

    for desired in capability_instances + capability_templates:
        original = client.get_submodel(desired["id"])
        capability_before.append(original)
    (backup / "capabilities-before.json").write_text(
        json.dumps({"submodels": capability_before}, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    for original, desired in zip(capability_before, capability_instances + capability_templates):
        result = deepcopy(original)
        copy_names(result, desired)
        if client.get_submodel(original["id"]) != original:
            raise RuntimeError("Capability model changed during metadata migration")
        if result != original:
            client.replace_submodel(result["id"], result)
            if client.get_submodel(result["id"]) != result:
                raise RuntimeError("Capability metadata readback failed")
            capability_metadata_refreshed.append(result["id"])
    report = {
        "submodels": refreshed,
        "backup": str(backup),
        "dictionary_refreshed": dictionary_refreshed,
        "capability_metadata_refreshed": capability_metadata_refreshed,
        "execution_values_preserved": True,
    }
    (backup / "verification.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    return report


def upgrade_execution(client):
    """Migrate the known original RI-04-B state, preserving recipes and evidence."""
    import uuid
    from a4s.machines.drilling_riveting.model import decode, encode, now
    from a4s.machines.drilling_riveting.profiles import builtin_profile

    sm = client.get_submodel(STATE_ID)
    state = {domain_key(el): decode(el) for el in sm["submodelElements"]}
    if "profile_snapshot" in state:
        return False
    if state["phase"] == "running":
        raise RuntimeError("Pause the existing simulation before migrating its execution state")
    profile = builtin_profile()
    state.update(
        profile_key=profile["key"],
        condition_key="case_1",
        profile_snapshot=profile,
        rivet_segments=deepcopy(profile["rivet_segments"]),
        execution_id=uuid.uuid4().hex,
    )
    first = state["rivet_segments"]["segment_01"]
    for key, field in {
        "rivet_time": "duration_ms",
        "rivet_torque": "seating_torque_pct",
        "bucking_force": "bucking_force_daN",
    }.items():
        first[field] = state["parameters"][key]
    state["revision"] += 1
    state["updated_at"] = now()
    state["events"].append(
        {
            "id": uuid.uuid4().hex,
            "action": "schema_upgrade",
            "timestamp": state["updated_at"],
            "revision": state["revision"],
            "details": {"profile_key": profile["key"]},
            "mode": "simulation",
        }
    )
    sm["submodelElements"] = [encode(key, value) for key, value in state.items()]
    fresh = {domain_key(el): decode(el) for el in client.get_submodel(STATE_ID)["submodelElements"]}
    if fresh["revision"] != state["revision"] - 1:
        raise RuntimeError("Execution changed during migration; retry without overwriting it")
    client.replace_submodel(STATE_ID, sm)
    observed = {
        domain_key(el): decode(el) for el in client.get_submodel(STATE_ID)["submodelElements"]
    }
    if observed != state:
        raise RuntimeError("Execution migration readback failed")
    return True


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--endpoint", default="http://localhost:8081")
    parser.add_argument("--service-url", default="http://localhost:8000")
    parser.add_argument(
        "--upgrade",
        action="store_true",
        help="Add missing profile/data contracts and migrate the original execution state",
    )
    parser.add_argument(
        "--write-seed", action="store_true", help="Regenerate the maintained initial-state seed"
    )
    parser.add_argument(
        "--refresh-contracts",
        action="store_true",
        help="Refresh owned catalog/data contracts and project templates; retain execution state",
    )
    parser.add_argument(
        "--upgrade-semantics",
        action="store_true",
        help="Add IDTA capabilities and dictionary, migrate owned SME metadata while preserving current execution values",
    )
    args = parser.parse_args()
    seed = ROOT / "BaSyxMinimal/aas/drilling-riveting-workstation.json"
    with BasyxClient(Endpoint(args.endpoint)) as client:
        if args.write_seed or args.upgrade_semantics or not seed.exists():
            environment = build_environment(client, args.service_url)
            seed.write_text(
                json.dumps(environment, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
            )
        else:
            environment = json.loads(seed.read_text(encoding="utf-8"))
        add_bom_models(environment)
        if args.upgrade:
            # Use current generated extension contracts even when reusing an older seed.
            existing = {sm["id"] for sm in environment["submodels"]}
            for sm in sum((list(x) for x in custom_models(args.service_url)), []):
                if sm["id"] not in existing:
                    environment["submodels"].append(sm)
            for shell in environment["assetAdministrationShells"]:
                if shell["id"] == CELL_ID:
                    shell["submodels"] += [
                        ref(i, "Submodel")
                        for i in (PROFILE_ID, DATA_ID)
                        if i not in {r["keys"][0]["value"] for r in shell["submodels"]}
                    ]
        result = provision(client, environment)
        if args.upgrade_semantics:
            result["semantics_migrated"] = upgrade_semantics(client, args.service_url)
        if args.refresh_contracts:
            instances, templates = custom_models(args.service_url)
            contracts = [sm for sm in instances if sm["id"] in (PROFILE_ID, DATA_ID)]
            refreshed = []
            for sm in contracts + templates:
                client.replace_submodel(sm["id"], sm)
                observed = client.get_submodel(sm["id"])
                if (
                    {domain_key(el): decode(el) for el in observed["submodelElements"]}
                    != {domain_key(el): decode(el) for el in sm["submodelElements"]}
                    or observed.get("semanticId") != sm.get("semanticId")
                    or observed.get("kind") != sm.get("kind")
                ):
                    raise RuntimeError("Contract refresh readback failed: " + sm["id"])
                refreshed.append(sm["id"])
            result["contracts_refreshed"] = refreshed
        if args.upgrade:
            result["execution_migrated"] = upgrade_execution(client)
        print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
