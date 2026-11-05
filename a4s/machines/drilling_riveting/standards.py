"""IDTA 02020 instances, built from the pinned upstream 1.0.2 template.

Keep standard slot names and semantic IDs. Only slots explicitly marked
EditIdShort in the template are renamed for repeatable sets and containers.
"""

from copy import deepcopy
from functools import lru_cache
import json
from pathlib import Path

from a4s.aasctl.smt import instantiate
from .semantics import BASE, camel, children, concepts_for, enrich, language, reference, domain_key

CAPABILITY_TEMPLATE = "https://admin-shell.io/idta/SubmodelTemplate/CapabilityDescription/1/0"
CAPABILITY_PROFILE = BASE + "template:CapabilityDescriptionProfile:1:0"


def capability_id(resource):
    return BASE + "sm:" + resource + ":capabilities:01"


@lru_cache(maxsize=1)
def capability_environment():
    return json.loads(Path(__file__).with_name("idta_02020_1_0_2.json").read_text(encoding="utf-8"))


def slot(node, name):
    return next(x for x in children(node) if x.get("idShort") == name)


def capability_template():
    """A named project profile of the standard's supported optional structure.

    Preserve upstream bytes, slot names and semantic IDs. Do not import unused
    polymorphic example placeholders as deployable values. This profile supports
    required/offered capabilities and realization links, not optional OCL or
    composition constraints. Its own identifier never impersonates the full SMT.
    """
    template = deepcopy(capability_environment()["submodels"][0])
    template["id"] = CAPABILITY_PROFILE
    template["displayName"] = language(
        "能力描述 · IDTA 02020 应用剖面", "Capability Description · IDTA 02020 profile"
    )
    template["semanticId"] = reference(CAPABILITY_TEMPLATE)
    template["description"] = language(
        "IDTA 02020 v1.0.2的项目应用剖面：所需/可提供能力及技能实现关系；保留标准字段和语义，不包含可选属性约束与组合关系。",
        "Project profile of IDTA 02020 v1.0.2: required/offered capabilities and realizing skills; retains standard slots and semantics, omitting optional property constraints and composition relations.",
    )
    container = slot(slot(template, "CapabilitySet"), "CapabilityContainer")
    container["value"] = [
        n
        for n in container["value"]
        if n["idShort"] in ("Capability", "CapabilityComment", "CapabilityRelations")
    ]
    relations = slot(container, "CapabilityRelations")
    relations["value"] = [slot(relations, "CapabilityRealizedBy")]
    return template


def element_reference(identifier, *path):
    return {
        "type": "ModelReference",
        "keys": [{"type": "Submodel", "value": identifier}]
        + [{"type": kind, "value": name} for kind, name in path],
    }


def capability_path(resource, capability):
    return element_reference(
        capability_id(resource),
        ("SubmodelElementCollection", "ProvidedCapabilities"),
        ("SubmodelElementCollection", camel(capability)),
        ("Capability", "Capability"),
    )


def requirement_set_name(scenario, role):
    name = camel(scenario)
    return "Required" + name[:1].upper() + name[1:] + role.capitalize()


def attach_capability_references(skills):
    from .model import SKILLS

    definitions = {row[0]: row for row in SKILLS}
    for contract in skills["submodelElements"]:
        key, zh, en, resource, capability, stage = definitions[domain_key(contract)]
        contract["value"] = [
            node for node in contract["value"] if domain_key(node) != "capability_reference"
        ]
        node = enrich(
            {
                "modelType": "ReferenceElement",
                "idShort": "capability_reference",
                "description": language(
                    "指向IDTA能力描述中由本技能实现的能力。",
                    "Reference to the IDTA capability realized by this skill.",
                ),
                "value": capability_path(resource, capability),
            }
        )
        contract["value"].insert(-1, node)


_EFFECTS = {
    "positioning": (
        "使工具或支撑端到达指定工件位置。",
        "Bring a tool or backing end effector to a specified workpiece position.",
    ),
    "hole_making": (
        "在壁板指定位置通过钻削形成孔。",
        "Create a hole at a specified panel location by drilling.",
    ),
    "countersinking": (
        "在已有孔入口形成规定的锥形沉窝。",
        "Form a specified conical countersink at an existing hole entrance.",
    ),
    "fastening": ("通过铆接形成壁板紧固连接。", "Create a panel fastening joint by riveting."),
    "tool_verification": (
        "核查执行任务所需刀具的就绪条件。",
        "Verify readiness conditions of the tool required for a task.",
    ),
    "retraction": ("使刀具从加工位置安全退离。", "Withdraw a tool from its processing position."),
    "support": (
        "从壁板反侧施加规定的支撑接触力。",
        "Apply a specified supporting contact force from the panel backing side.",
    ),
    "cooperative_motion": (
        "使反侧执行端与刀具端运动相配合。",
        "Coordinate backing-side motion with tool-side motion.",
    ),
    "fastening_support": ("在铆接时提供顶铁支撑作用。", "Provide bucking support during riveting."),
    "release": (
        "解除工件或执行端的夹紧接触。",
        "Release clamping contact with the workpiece or end effector.",
    ),
    "parking": (
        "使执行端回到指定待机位置。",
        "Return an end effector to a designated parked position.",
    ),
    "inspection": (
        "获取和复核孔位质量检查结果。",
        "Obtain and review inspection results for panel-hole quality.",
    ),
    "fixture_verification": (
        "核查壁板工装是否满足任务准备条件。",
        "Verify that the panel fixture satisfies task preparation conditions.",
    ),
}


def build_capability_models():
    from .model import SKILLS, SKILLS_ID, custom_models, decode
    from .semantics import domain_key

    source = capability_environment()
    template = capability_template()
    source_set = slot(template, "CapabilitySet")
    source_container = slot(source_set, "CapabilityContainer")
    source_relation = slot(slot(source_container, "CapabilityRelations"), "CapabilityRealizedBy")
    models, dictionary_models = [], []
    capability_labels = {capability: language(zh, en) for _, zh, en, _, capability, _ in SKILLS}

    def make_set(identifier, name, offered, capabilities):
        result = instantiate(
            {**template, "submodelElements": [deepcopy(source_set)]}, submodel_id=identifier
        ).submodel["submodelElements"][0]
        result["idShort"] = name
        result["displayName"] = language("可提供能力", "Offered capabilities")
        result["value"] = []
        for capability, skill_keys in capabilities.items():
            container = instantiate(
                {**template, "submodelElements": [deepcopy(source_container)]},
                submodel_id=identifier,
            ).submodel["submodelElements"][0]
            container["idShort"] = camel(capability)
            container["displayName"] = deepcopy(capability_labels[capability])
            cap = slot(container, "Capability")
            cap["qualifiers"] = [
                {
                    "type": "Offered" if offered else "Required",
                    "valueType": "xs:string",
                    "value": "1",
                    "semanticId": reference(
                        "https://admin-shell.io/idta/CapabilityDescription/CapabilityRoleQualifier/"
                        + ("Offered" if offered else "Required")
                        + "/1/0"
                    ),
                }
            ]
            domain_id = BASE + "concept:capability:" + capability
            cap["supplementalSemanticIds"] = [reference(domain_id)]
            cap["description"] = language(*_EFFECTS[capability])
            cap["displayName"] = deepcopy(capability_labels[capability])
            dictionary_models.append(
                {**deepcopy(cap), "idShort": camel(capability), "semanticId": reference(domain_id)}
            )
            if offered:
                relations = deepcopy(slot(source_container, "CapabilityRelations"))
                relations.pop("qualifiers", None)
                relations["value"] = []
                for skill in skill_keys:
                    relation = deepcopy(source_relation)
                    relation.pop("qualifiers", None)
                    relation["idShort"] = "realizedBy" + camel(skill).capitalize()
                    relation["first"] = capability_path(
                        identifier.split(":sm:")[1].split(":")[0], capability
                    )
                    relation["second"] = element_reference(
                        SKILLS_ID,
                        ("SubmodelElementCollection", camel(skill)),
                        ("Operation", "execute"),
                    )
                    relations["value"].append(relation)
                container["value"].append(relations)
            result["value"].append(container)
        return result

    for resource in ("r1", "r2", "fixture"):
        caps = {}
        for key, zh, en, role, capability, stage in SKILLS:
            if role == resource:
                caps.setdefault(capability, []).append(key)
        identifier = capability_id(resource)
        model = instantiate(template, submodel_id=identifier).submodel
        model["displayName"] = language(
            "能力描述 · " + resource.upper(), "Capability Description · " + resource.upper()
        )
        model["submodelElements"] = [make_set(identifier, "ProvidedCapabilities", True, caps)]
        model["description"] = language(
            "资源可提供的仿真能力及其技能实现关系。",
            "Offered simulation capabilities of the resource and their realizing skill Operations.",
        )
        models.append(model)
    # Required capabilities are derived from the same reusable scenario contracts.
    from .model import SCENARIO_ID

    scenarios = next(sm for sm in custom_models()[0] if sm["id"] == SCENARIO_ID)
    definitions = decode(
        next(el for el in scenarios["submodelElements"] if domain_key(el) == "templates")
    )
    cell = instantiate(template, submodel_id=capability_id("cell")).submodel
    cell["displayName"] = language("场景所需能力", "Required scenario capabilities")
    cell["submodelElements"] = []
    for scenario_key, fields in definitions.items():
        for role in ("tool", "backing", "inspection"):
            caps = {
                name: []
                for name in fields.get("required_" + role + "_capabilities", "").split(",")
                if name
            }
            if caps:
                name = requirement_set_name(scenario_key, role)
                requirement = make_set(cell["id"], name, False, caps)
                scenario_label = {
                    "panel_drilling_riveting": ("壁板钻铆", "Panel drilling and riveting"),
                    "panel_inspection": ("壁板检验", "Panel inspection"),
                }[scenario_key]
                role_label = {"tool": "刀具侧", "backing": "反侧支撑", "inspection": "检验"}[role]
                requirement["displayName"] = language(
                    scenario_label[0] + " · " + role_label + "所需能力",
                    scenario_label[1] + " · required " + role + " capabilities",
                )
                cell["submodelElements"].append(requirement)
    cell["description"] = language(
        "可复用工艺场景按角色声明的所需能力。",
        "Required capabilities of reusable process scenarios, separated by resource role.",
    )
    models.append(cell)
    return (
        models,
        [template],
        deepcopy(source["conceptDescriptions"]) + concepts_for(dictionary_models),
    )


def declared_capabilities(model, role="Offered"):
    offered = set()

    def visit(node):
        if node.get("modelType") == "Capability" and any(
            q.get("type") == role and q.get("value") == "1" for q in node.get("qualifiers", [])
        ):
            for semantic in node.get("supplementalSemanticIds", []):
                for key in semantic.get("keys", []):
                    if key.get("value", "").startswith(BASE + "concept:capability:"):
                        offered.add(key["value"].rsplit(":", 1)[1])
        for child in children(node):
            visit(child)

    visit(model)
    return offered


def offered_capabilities(model):
    return declared_capabilities(model)


def ensure_capability_catalog_reference(client):
    """Restore discovery after loading the seed alongside the original AASX."""
    from a4s.aasctl.client import AasHttpError

    try:
        profile = client.get_submodel(CAPABILITY_PROFILE)
    except AasHttpError as exc:
        if exc.status == 404:
            return False  # An older installation has not opted into this model yet.
        raise
    if profile.get("kind") != "Template":
        raise ValueError("The maintained capability profile is not a template")
    catalog = next(
        (s for s in client.list_shells(500) if s.get("idShort") == "CollectionofSMTs"), None
    )
    if catalog is None:
        return False
    if any(
        k.get("value") == CAPABILITY_PROFILE
        for r in catalog.get("submodels", [])
        for k in r.get("keys", [])
    ):
        return False
    client.add_submodel_ref(
        catalog["id"],
        {"type": "ModelReference", "keys": [{"type": "Submodel", "value": CAPABILITY_PROFILE}]},
    )
    return True
