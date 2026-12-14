"""Demo model definitions. PCD values are recipes, never certified machine limits."""

from __future__ import annotations

from copy import deepcopy
from datetime import datetime, timezone
from .semantics import BASE, enrich, domain_key

CELL_ID = BASE + "cell:01"
STATE_ID = BASE + "sm:execution:01"
SPEC_ID = BASE + "sm:process:01"
SKILLS_ID = BASE + "sm:skills:01"
SCENARIO_ID = BASE + "sm:scenario:01"
PROFILE_ID = BASE + "sm:configurations:01"
DATA_ID = BASE + "sm:multimodal:01"
SOURCE = "PCD-AIRCRAFT-KUKA-RI-04-B, p.1"

# The nominal column is transcribed from the supplied PCD. Bounds are demo input
# validation only: the PCD does not declare adjustable operating envelopes.
PARAMETERS = [
    (
        "spindle_speed",
        "钻孔主轴转速",
        "Drilling spindle speed",
        9000,
        "r/min",
        1000,
        12000,
        100,
        "drilling",
    ),
    ("feed_rate", "钻孔进给速度", "Drilling feed rate", 900, "mm/min", 100, 1500, 10, "drilling"),
    ("clamp_force", "压脚夹紧力", "Clamping force", 40, "daN", 10, 60, 1, "drilling"),
    (
        "countersink_speed",
        "锪窝主轴转速",
        "Countersinking speed",
        1500,
        "r/min",
        500,
        3000,
        100,
        "countersinking",
    ),
    (
        "countersink_feed",
        "锪窝进给速度",
        "Countersinking feed",
        150,
        "mm/min",
        50,
        400,
        10,
        "countersinking",
    ),
    (
        "countersink_offset",
        "锪窝补偿（参考）",
        "Countersink offset (reference)",
        -0.23,
        "",
        -0.5,
        0,
        0.01,
        "countersinking",
    ),
    (
        "rivet_time",
        "锤铆时间（分段1）",
        "Riveting time (segment 1)",
        100,
        "ms",
        50,
        300,
        10,
        "riveting",
    ),
    ("bucking_force", "顶铁顶紧力", "Bucking force", 40, "daN", 10, 60, 1, "riveting"),
    ("rivet_torque", "铆枪端顶紧力矩", "Rivet-side seating torque", 14, "%", 5, 30, 1, "riveting"),
    ("air_pressure", "设备气压", "Air pressure", 0.7, "MPa", 0.5, 0.8, 0.01, "riveting"),
]

STEPS = [
    ("locate", "协同定位", "Cooperative positioning", "r1", "position"),
    ("clamp", "双侧压紧", "Two-sided clamping", "r2", "support"),
    ("drill", "钻孔", "Drilling", "r1", "drill"),
    ("countersink", "锪窝", "Countersinking", "r1", "countersink"),
    ("inspect", "孔质量复核", "Hole inspection", "fixture", "inspect"),
    ("rivet", "协同铆接", "Cooperative riveting", "r1", "rivet"),
    ("release", "松开与记录", "Release and record", "r2", "release"),
]

SKILLS = [
    ("position", "定位", "Position", "r1", "positioning", "locate"),
    ("drill", "制孔", "Drill", "r1", "hole_making", "drill"),
    ("countersink", "锪窝", "Countersink", "r1", "countersinking", "countersink"),
    ("rivet", "铆接", "Rivet", "r1", "fastening", "rivet"),
    ("tool_check", "刀具检查", "Check tool", "r1", "tool_verification", "locate"),
    ("retract", "退刀", "Retract", "r1", "retraction", "release"),
    ("align", "反侧对准", "Align backing robot", "r2", "positioning", "locate"),
    ("support", "反侧顶紧", "Apply backing force", "r2", "support", "clamp"),
    ("follow", "协同跟随", "Follow tool", "r2", "cooperative_motion", "drill"),
    ("buck", "顶铆", "Buck rivet", "r2", "fastening_support", "rivet"),
    ("release", "松夹", "Release", "r2", "release", "release"),
    ("park", "返回待机位", "Park", "r2", "parking", "release"),
    ("inspect", "孔质量检测", "Inspect hole", "fixture", "inspection", "inspect"),
    ("fixture_check", "工装检查", "Check fixture", "fixture", "fixture_verification", "locate"),
]


def now():
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds")


def ref(identifier, key_type="GlobalReference"):
    return {
        "type": "ExternalReference" if key_type == "GlobalReference" else "ModelReference",
        "keys": [{"type": key_type, "value": identifier}],
    }


def labels(zh, en):
    return [{"language": "zh", "text": zh}, {"language": "en", "text": en}]


def prop(name, value, value_type=None, **extras):
    kind = value_type or (
        "xs:boolean"
        if isinstance(value, bool)
        else "xs:int"
        if isinstance(value, int)
        else "xs:double"
        if isinstance(value, float)
        else "xs:string"
    )
    text = str(value).lower() if isinstance(value, bool) else str(value)
    return enrich(
        {
            "modelType": "Property",
            "idShort": name,
            "valueType": kind,
            "value": text,
            "semanticId": ref(BASE + "concept:" + name),
            **extras,
        }
    )


def collection(name, children):
    return enrich(
        {
            "modelType": "SubmodelElementCollection",
            "idShort": name,
            "semanticId": ref(BASE + "concept:" + name),
            "value": children,
        }
    )


def encode(name, value):
    if isinstance(value, dict):
        return collection(name, [encode(k, v) for k, v in value.items()])
    if isinstance(value, list):
        return collection(name, [encode(f"event_{i:06}", v) for i, v in enumerate(value)])
    return prop(name, value)


def decode(node):
    if node["modelType"] == "SubmodelElementCollection":
        values = {domain_key(child): decode(child) for child in node.get("value", [])}
        return list(values.values()) if domain_key(node) == "events" else values
    value = node.get("value", "")
    if node.get("valueType") == "xs:boolean":
        return str(value).lower() == "true"
    if node.get("valueType") == "xs:int":
        return int(value)
    if node.get("valueType") == "xs:double":
        return float(value)
    return value


def submodel(identifier, name, elements, kind="Instance", semantic=None):
    return enrich(
        {
            "modelType": "Submodel",
            "id": identifier,
            "idShort": name,
            "kind": kind,
            "administration": {"version": "1", "revision": "0"},
            "semanticId": ref(semantic or BASE + "smt:" + name + ":1:0"),
            "submodelElements": elements,
        }
    )


def initial_state():
    from .profiles import builtin_profile

    profile = builtin_profile()
    return {
        "revision": 0,
        "phase": "ready",
        "step": -1,
        "completed_holes": 0,
        "total_holes": 12,
        "selected_hole": 1,
        "updated_at": now(),
        "mode": "simulation",
        "profile_key": profile["key"],
        "condition_key": "case_1",
        "profile_snapshot": profile,
        "rivet_segments": deepcopy(profile["rivet_segments"]),
        "execution_id": "demo-cycle-0001",
        "recipe_status": "pcd_reference",
        "fault": "none",
        "scenario": "panel_drilling_riveting",
        "workpiece": "panel_demo_01",
        "parameters": {p[0]: p[3] for p in PARAMETERS},
        "telemetry": {
            "spindle_speed": 0,
            "feed_rate": 0,
            "clamp_force": 0,
            "bucking_force": 0,
            "air_pressure": 0.7,
            "position_error": 0.0,
            "hole_diameter": 0.0,
            "tool_holes": 0,
        },
        "interlocks": {
            "guard_closed": True,
            "robots_ready": True,
            "fixture_locked": True,
            "pressure_ok": True,
            "tool_ok": True,
        },
        "roles": {"tool_robot": "r1", "backing_robot": "r2", "inspection": "fixture"},
        "events": [],
    }


def custom_models(service_url="http://localhost:8000"):
    specs = []
    for key, zh, en, value, unit, low, high, step, group in PARAMETERS:
        specs.append(
            prop(
                key,
                value,
                displayName=labels(zh, en),
                qualifiers=[
                    {"type": k, "valueType": "xs:string", "value": str(v)}
                    for k, v in {
                        "unit": unit,
                        "demoMin": low,
                        "demoMax": high,
                        "step": step,
                        "group": group,
                        "source": SOURCE,
                        "boundsSource": "demo_only",
                    }.items()
                ],
                description=labels(
                    "工艺文件参考值；输入边界仅用于演示。",
                    "PCD reference value; input bounds are for the demo only.",
                ),
            )
        )
    process = submodel(
        SPEC_ID,
        "DrillingRivetingProcess",
        [
            collection("parameters", specs),
            collection(
                "quality",
                [
                    prop("hole_min", 4.04),
                    prop("hole_max", 4.11),
                    prop("coaxiality_max", 0.02),
                    prop("tool_life", 2400),
                    prop("stack_min", 3.2),
                    prop("stack_max", 3.6),
                ],
            ),
            collection(
                "source",
                [
                    prop("document", SOURCE),
                    prop("fastener", "NAS1097KE5-5"),
                    prop("tool", "D4.06_10_D10_71.5"),
                    prop("material", "2524-T3 / 2099-T83"),
                    prop("equipment_reference", "KUKA-Dualrob-SFGYJX"),
                    prop("note", "Reference recipe, not a certified machine envelope"),
                ],
            ),
        ],
    )
    operations = []
    for key, zh, en, role, capability, stage in SKILLS:
        contract = collection(
            key,
            [
                prop("role", role),
                prop("capability", capability),
                prop("stage", stage),
                prop("implementation", "preprogrammed_simulation"),
                prop("preconditions", "running; current stage matches; all interlocks true"),
                prop("expected_effect", "advance one stage; cooperative effects simulated"),
                prop("evidence", "execution revision, timestamp and event id"),
                {
                    "modelType": "Operation",
                    "idShort": "Execute",
                    "semanticId": ref(BASE + "skill:" + key),
                    "displayName": labels(zh, en),
                    "description": labels(
                        zh + "的仿真调用接口，检查工序条件并记录执行证据，不控制实体设备。",
                        "Simulated invocation of "
                        + en
                        + "; checks process conditions and records evidence without physical control.",
                    ),
                    "qualifiers": [
                        {
                            "type": "invocationDelegation",
                            "valueType": "xs:string",
                            "value": service_url.rstrip("/") + "/api/workstation/skills/" + key,
                        },
                        {"type": "movesMachine", "valueType": "xs:boolean", "value": "false"},
                    ],
                    "inputVariables": [{"value": prop("expected_revision", 0)}],
                    "outputVariables": [{"value": prop("revision", 0)}],
                },
            ],
        )
        operations.append(contract)
    skills = submodel(SKILLS_ID, "RobotSkillServices", operations)
    from .standards import attach_capability_references

    attach_capability_references(skills)
    scenario = submodel(
        SCENARIO_ID,
        "CooperativeScenario",
        [
            collection(
                "templates",
                [
                    collection(
                        "panel_drilling_riveting",
                        [
                            prop("goal", "Drill, countersink, inspect and rivet a panel"),
                            prop(
                                "required_tool_capabilities",
                                "positioning,hole_making,countersinking,fastening",
                            ),
                            prop(
                                "required_backing_capabilities",
                                "support,cooperative_motion,fastening_support,release",
                            ),
                            prop("required_inspection_capabilities", "inspection"),
                            prop(
                                "rules",
                                "locate > clamp > drill > countersink > inspect > rivet > release",
                            ),
                        ],
                    ),
                    collection(
                        "panel_inspection",
                        [
                            prop(
                                "goal",
                                "Inspect a panel using the same roles and inspection contract",
                            ),
                            prop("required_inspection_capabilities", "inspection"),
                            prop("rules", "locate > clamp > inspect > release"),
                        ],
                    ),
                ],
            ),
            collection(
                "resources",
                [
                    prop(
                        "r1",
                        "positioning,hole_making,countersinking,fastening,tool_verification,retraction",
                    ),
                    prop(
                        "r2",
                        "positioning,support,cooperative_motion,fastening_support,release,parking",
                    ),
                    prop("fixture", "inspection,fixture_verification"),
                ],
            ),
        ],
    )
    state = submodel(
        STATE_ID, "WorkcellExecution", [encode(k, v) for k, v in initial_state().items()]
    )
    from .profiles import catalog_model
    from .multimodal import interface_model

    instances = [process, skills, scenario, state, catalog_model(), interface_model()]
    templates = []
    for sm in instances:
        template = deepcopy(sm)
        template["id"] = BASE + "template:" + sm["idShort"] + ":1:0"
        template["kind"] = "Template"
        template["description"] = labels(
            "A4S 项目自定义模板；非 IDTA 标准模板。",
            "A4S project extension, not an IDTA standardized template.",
        )
        # Blueprints must not accidentally retain this installation's invocation URL.
        if sm["id"] == SKILLS_ID:
            for contract in template["submodelElements"]:
                contract["value"] = [
                    el for el in contract["value"] if domain_key(el) != "capability_reference"
                ]
                op = contract["value"][-1]
                op["qualifiers"] = [
                    q for q in op["qualifiers"] if q["type"] != "invocationDelegation"
                ]
        templates.append(template)
    return instances, templates
