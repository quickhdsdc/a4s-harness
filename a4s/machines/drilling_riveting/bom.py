"""IDTA 02011-1-1: a one-level asset hierarchy for the demo workstation.

Entities identify assets by globalAssetId, matching assetInformation in their
own AAS. HasPart relates the entry Entity to each child Entity in this submodel.
The downloaded template and its compatibility changes are recorded alongside it.
"""

from copy import deepcopy
import json
from pathlib import Path

from a4s.aasctl.smt import instantiate
from .model import BASE, CELL_ID, labels, ref

IDTA_BOM_TEMPLATE_ID = "https://admin-shell.io/idta/SubmodelTemplate/HierarchicalStructuresBoM/1/1"
BOM_TEMPLATE_ID = BASE + "template:HierarchicalStructuresBoM:1:1"
BOM_ID = BASE + "sm:cell:bom:01"
ROBOT_TYPE_ID = BASE + "type:robot"


def bom_template():
    template = json.loads(Path(__file__).with_name("idta_02011_1_1.json").read_text(encoding="utf-8"))[
        "submodels"
    ][0]
    template["id"] = BOM_TEMPLATE_ID
    template["displayName"] = labels("钻铆工作站 BoM 模板", "Drilling workstation BoM template")
    return template


def entity_reference(*names):
    return {
        "type": "ModelReference",
        "keys": [{"type": "Submodel", "value": BOM_ID}]
        + [{"type": "Entity", "value": name} for name in names],
    }


def build_bom(shells):
    """Instantiate the supplied SMT using the actual owning/child asset identities."""
    template = bom_template()
    model = instantiate(template, submodel_id=BOM_ID).submodel
    model["displayName"] = labels("工作站组成结构", "Workstation bill of materials")
    entry = next(n for n in model["submodelElements"] if n["idShort"] == "EntryNode")
    entry["globalAssetId"] = shells[CELL_ID]["assetInformation"]["globalAssetId"]
    entry["entityType"] = "SelfManagedEntity"
    source_entry = template["submodelElements"][0]
    source_child = next(n for n in source_entry["statements"] if n["modelType"] == "Entity")
    source_relation = next(n for n in source_entry["statements"] if n["idShort"] == "HasPart")
    # Remove unused example nodes/relations, then instantiate three real demo assets.
    entry["statements"] = []
    for key in ("r1", "r2", "fixture"):
        shell = shells[BASE + "asset:" + key + ":01"]
        child = deepcopy(source_child)
        child["statements"] = []
        relation = deepcopy(source_relation)
        # Use the common instantiator to strip all template-only qualifiers.
        wrapper = {**template, "submodelElements": [child, relation]}
        child, relation = instantiate(wrapper, submodel_id=BOM_ID, include_optional=True).submodel[
            "submodelElements"
        ]
        child["idShort"] = key
        child["displayName"] = deepcopy(shell["displayName"])
        child["description"] = labels(
            "工作站的直属组成资源；资产标识对应其独立 AAS。",
            "Direct component of the workstation; asset identity matches its independent AAS.",
        )
        child["entityType"] = "SelfManagedEntity"
        child["globalAssetId"] = shell["assetInformation"]["globalAssetId"]
        relation["idShort"] = "HasPart" + key.capitalize()
        relation["first"] = entity_reference("EntryNode")
        relation["second"] = entity_reference("EntryNode", key)
        entry["statements"].extend([child, relation])
    archetype = next(n for n in model["submodelElements"] if n["idShort"] == "ArcheType")
    archetype["value"] = "OneDown"
    return model


def add_bom_models(environment):
    """Add the scenario template/instance, leaving the Collection's IDTA SMT alone."""
    shells = {s["id"]: s for s in environment["assetAdministrationShells"]}
    # BaSyx rejects duplicate identifiers across its configured startup packages.
    environment["submodels"] = [
        sm for sm in environment["submodels"] if sm["id"] != IDTA_BOM_TEMPLATE_ID
    ]
    existing = {sm["id"] for sm in environment["submodels"]}
    for model in (bom_template(), build_bom(shells)):
        if model["id"] not in existing:
            environment["submodels"].append(model)
    for reference in shells[ROBOT_TYPE_ID].get("submodels", []):
        for key in reference["keys"]:
            if key["type"] == "Submodel" and key["value"] == IDTA_BOM_TEMPLATE_ID:
                key["value"] = BOM_TEMPLATE_ID
    for shell_id, model_id in ((ROBOT_TYPE_ID, BOM_TEMPLATE_ID), (CELL_ID, BOM_ID)):
        shell = shells[shell_id]
        if not any(r["keys"][0]["value"] == model_id for r in shell.get("submodels", [])):
            shell.setdefault("submodels", []).append(ref(model_id, "Submodel"))
    return environment
