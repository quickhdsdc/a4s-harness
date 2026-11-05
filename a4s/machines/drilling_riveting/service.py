"""AAS is the persistence boundary; reads never fabricate a fallback plant.

One execution submodel holds recipe, telemetry and evidence. A process lock plus
revision checks serialize this local, single-worker demo. Distributed writers
must use a shared lock/CAS before deploying the service across workers.
"""

from __future__ import annotations

from copy import deepcopy
import math
import threading
import uuid
from urllib.parse import urlsplit

from .model import (
    CELL_ID,
    STATE_ID,
    SPEC_ID,
    SKILLS_ID,
    SCENARIO_ID,
    PROFILE_ID,
    STEPS,
    decode,
    encode,
    now,
)
from .profiles import active_profile, bind_profile, read_profiles, validate_segments
from .semantics import domain_key

LOCK = threading.RLock()


class WorkcellError(ValueError):
    def __init__(self, message, status=422):
        super().__init__(message)
        self.status = status


def bind_service_url(client, service_url):
    """Rebind only this demo's loopback skill routes after a local port conflict."""
    parsed = urlsplit(service_url)
    if (
        parsed.scheme != "http"
        or parsed.hostname not in ("localhost", "127.0.0.1")
        or not parsed.port
        or parsed.username
        or parsed.password
        or parsed.path not in ("", "/")
        or parsed.query
        or parsed.fragment
    ):
        raise WorkcellError("Workstation service URL must be a local HTTP origin")
    model = client.get_submodel(SKILLS_ID)
    changed = False
    for contract in model["submodelElements"]:
        for operation in contract.get("value", []):
            if operation.get("modelType") != "Operation":
                continue
            qualifiers = operation.get("qualifiers", [])
            if not any(
                q["type"] == "movesMachine" and q.get("value") == "false" for q in qualifiers
            ):
                raise WorkcellError(
                    "Only simulated workstation skills can be rebound automatically"
                )
            for qualifier in qualifiers:
                if qualifier["type"] != "invocationDelegation":
                    continue
                old = urlsplit(qualifier.get("value", ""))
                path = "/api/workstation/skills/" + domain_key(contract)
                if (
                    old.scheme != "http"
                    or old.hostname not in ("localhost", "127.0.0.1")
                    or old.path != path
                    or old.username
                    or old.password
                    or old.query
                    or old.fragment
                ):
                    raise WorkcellError(
                        "Custom workstation skill endpoints require explicit configuration"
                    )
                value = service_url.rstrip("/") + path
                if qualifier["value"] != value:
                    qualifier["value"] = value
                    changed = True
    if changed:
        client.replace_submodel(SKILLS_ID, model)
        if client.get_submodel(SKILLS_ID) != model:
            raise WorkcellError("Workstation skill endpoint readback failed")
    return changed


def read_state(client):
    sm = client.get_submodel(STATE_ID)
    return sm, {domain_key(x): decode(x) for x in sm["submodelElements"]}


def specification(client, state=None):
    if state is None:
        _, state = read_state(client)
    profile = active_profile(state)
    sm = client.get_submodel(SPEC_ID)
    elements = {domain_key(x): x for x in sm["submodelElements"]}
    parameters = []
    for el in elements["parameters"]["value"]:
        q = {q["type"]: q.get("value") for q in el.get("qualifiers", [])}
        parameters.append(
            {
                "key": domain_key(el),
                "label": {x["language"]: x["text"] for x in el["displayName"]},
                "nominal": profile["parameters"][domain_key(el)],
                "unit": q["unit"],
                "min": float(q["demoMin"]),
                "max": float(q["demoMax"]),
                "step": float(q["step"]),
                "group": q["group"],
                "source": profile["document"] + ", pp." + profile["parameter_pages"],
                "bounds_source": q["boundsSource"],
            }
        )
    return {
        "parameters": parameters,
        "quality": profile["quality"],
        "source": {
            **decode(elements["source"]),
            "document": profile["document"],
            "fastener": profile["fastener"],
            "material": profile["entry_material"] + " / " + profile["exit_material"],
            "sha256": profile["source_sha256"],
            "revision": profile["revision"],
            "parameter_pages": profile["parameter_pages"],
        },
    }


def snapshot(client):
    from .standards import capability_id

    client.get_shell(CELL_ID)  # A missing shell is a broken installation, even if the SM survived.
    _, state = read_state(client)
    skills = []
    for contract in client.get_submodel(SKILLS_ID)["submodelElements"]:
        values = {
            domain_key(el): decode(el) for el in contract["value"] if el["modelType"] == "Property"
        }
        operation = next(el for el in contract["value"] if el["modelType"] == "Operation")
        skills.append(
            {
                "key": domain_key(contract),
                **values,
                "label": {v["language"]: v["text"] for v in operation["displayName"]},
            }
        )
    return {
        "aas_id": CELL_ID,
        "state_id": STATE_ID,
        "skills_id": SKILLS_ID,
        "specification_id": SPEC_ID,
        "scenario_id": SCENARIO_ID,
        "profiles_id": PROFILE_ID,
        "capability_ids": {key: capability_id(key) for key in ("cell", "r1", "r2", "fixture")},
        "resource_ids": {
            key: "urn:a4s:drilling-riveting:asset:" + key + ":01" for key in ("r1", "r2", "fixture")
        },
        "state": state,
        "specification": specification(client, state),
        "profiles": list(read_profiles(client, with_paths=True).values()),
        "skills": skills,
        "active_steps": active_steps(client, state),
        "steps": [
            {"key": k, "label": {"zh": z, "en": e}, "resource": r, "skill": s}
            for k, z, e, r, s in STEPS
        ],
        "observed_at": now(),
    }


def active_steps(client, state):
    definition = client.get_submodel(SCENARIO_ID)
    model = {domain_key(el): decode(el) for el in definition["submodelElements"]}
    rules = model["templates"].get(state["scenario"], {}).get("rules", "")
    stages = [s.strip() for s in rules.split(">") if s.strip()]
    known = {step[0]: index for index, step in enumerate(STEPS)}
    if not stages or len(set(stages)) != len(stages) or any(s not in known for s in stages):
        raise WorkcellError("Scenario task rules are missing or unsupported.", 409)
    return [known[s] for s in stages]


def resource_capabilities(client, resource, legacy):
    from a4s.aasctl.client import AasHttpError
    from .standards import capability_id, offered_capabilities

    try:
        return offered_capabilities(client.get_submodel(capability_id(resource)))
    except KeyError:
        # In-memory legacy repositories and pre-upgrade installations.
        return set(legacy.split(","))
    except AasHttpError as exc:
        if exc.status != 404:
            raise
        return set(legacy.split(","))


def role_capability_requirements(client, scenario, role, legacy):
    from a4s.aasctl.client import AasHttpError
    from .standards import capability_id, requirement_set_name, declared_capabilities

    try:
        model = client.get_submodel(capability_id("cell"))
    except KeyError:
        return set(filter(None, legacy.split(",")))
    except AasHttpError as exc:
        if exc.status != 404:
            raise
        return set(filter(None, legacy.split(",")))
    name = requirement_set_name(scenario, role)
    selected = next(
        (node for node in model["submodelElements"] if node.get("idShort") == name), None
    )
    if selected is None:
        if legacy:
            raise WorkcellError(
                "Scenario capability requirements are missing from the IDTA model.", 409
            )
        return set()
    return declared_capabilities(selected, "Required")


def _check_interlocks(state):
    failed = [k for k, value in state["interlocks"].items() if not value]
    if state["fault"] != "none" or failed:
        raise WorkcellError("Interlock check failed: " + ", ".join(failed or [state["fault"]]), 409)


def _telemetry(state):
    t, p = state["telemetry"], state["parameters"]
    t.update(spindle_speed=0, feed_rate=0, clamp_force=0, bucking_force=0)
    t["air_pressure"] = p["air_pressure"] if state["interlocks"]["pressure_ok"] else 0.4
    if state["phase"] != "running":
        return
    step = STEPS[state["step"]][0]
    if step not in ("locate", "release"):
        t.update(clamp_force=p["clamp_force"], bucking_force=p["bucking_force"])
    if step == "rivet":
        t["clamp_force"] = 0  # All PCDs require removing gun-side clamping during riveting.
    if step in ("drill", "countersink"):
        t["spindle_speed"] = p["spindle_speed" if step == "drill" else "countersink_speed"]
        t["feed_rate"] = p["feed_rate" if step == "drill" else "countersink_feed"]
    t["position_error"] = 0.008  # Deterministic simulated measurement, not PCD data.
    if step in ("inspect", "rivet", "release"):
        t["hole_diameter"] = 4.075


def mutate(client, action, expected_revision, payload=None):
    payload = payload or {}
    with LOCK:
        sm, before = read_state(client)
        if before["mode"] != "simulation":
            raise WorkcellError("This service supports simulation assets only", 409)
        if before["revision"] != expected_revision:
            raise WorkcellError("State changed. Refresh and retry with the current revision.", 409)
        state = deepcopy(before)
        details = {}
        if action == "recipe":
            if state["phase"] in ("running", "paused", "fault"):
                raise WorkcellError("Finish or reset the cycle before changing its recipe.", 409)
            specs = {p["key"]: p for p in specification(client, state)["parameters"]}
            values = payload.get("parameters")
            if not isinstance(values, dict) or not values or set(values) - set(specs):
                raise WorkcellError("Provide known process parameters.")
            for key, value in values.items():
                p = specs[key]
                if (
                    isinstance(value, bool)
                    or not isinstance(value, (float, int))
                    or not math.isfinite(value)
                    or not p["min"] <= value <= p["max"]
                ):
                    raise WorkcellError(f"{key}: demo range {p['min']}..{p['max']} {p['unit']}")
            details = {
                k: {"before": state["parameters"][k], "after": v}
                for k, v in values.items()
                if state["parameters"][k] != v
            }
            state["parameters"].update(values)
            program = deepcopy(payload.get("rivet_segments") or state["rivet_segments"])
            validate_segments(program, active_profile(state)["rivet_segments"])
            first = next(s for s in program.values() if s["order"] == 1)
            aliases = {
                "rivet_time": "duration_ms",
                "rivet_torque": "seating_torque_pct",
                "bucking_force": "bucking_force_daN",
            }
            for key, field in aliases.items():
                if (
                    payload.get("rivet_segments") is not None
                    and first[field] != state["parameters"][key]
                ):
                    raise WorkcellError(
                        "First-segment parameters must agree with the riveting program."
                    )
                first[field] = state["parameters"][key]
            validate_segments(program, active_profile(state)["rivet_segments"])
            state["rivet_segments"] = program
            state["recipe_status"] = (
                "pcd_reference"
                if all(state["parameters"][k] == p["nominal"] for k, p in specs.items())
                and program == active_profile(state)["rivet_segments"]
                else "demo_modified"
            )
        elif action == "profile":
            restarting = state["phase"] in ("running", "paused")
            if state["phase"] == "fault":
                raise WorkcellError(
                    "Review and recover the fault before changing the PCD profile.", 409
                )
            if restarting and payload.get("restart_cycle") is not True:
                raise WorkcellError(
                    "Finish or reset the cycle before changing the PCD profile.", 409
                )
            catalog = read_profiles(client)
            key = payload.get("profile_key")
            if key not in catalog:
                raise WorkcellError("Unknown PCD profile.")
            bind_profile(state, catalog[key], payload.get("condition_key"))
            state.update(
                phase="ready",
                step=-1,
                completed_holes=0,
                selected_hole=1,
                execution_id=uuid.uuid4().hex,
            )
            state["telemetry"].update(hole_diameter=0.0, position_error=0.0)
            details = {
                "profile_key": key,
                "condition_key": state["condition_key"],
                "source_sha256": catalog[key]["source_sha256"],
                "previous_execution": {
                    k: deepcopy(before[k])
                    for k in (
                        "execution_id",
                        "phase",
                        "step",
                        "completed_holes",
                        "selected_hole",
                        "profile_key",
                        "condition_key",
                        "parameters",
                        "rivet_segments",
                        "revision",
                    )
                },
            }
        elif action == "start":
            if state["phase"] not in ("ready", "paused"):
                raise WorkcellError("Only a ready or paused cycle can start.", 409)
            _check_interlocks(state)
            if state["phase"] == "ready":
                state["step"] = active_steps(client, state)[0]
            state["phase"] = "running"
        elif action == "pause":
            if state["phase"] != "running":
                raise WorkcellError("No running cycle to pause.", 409)
            state["phase"] = "paused"
        elif action == "advance":
            if state["phase"] != "running":
                raise WorkcellError("Start the simulation before advancing.", 409)
            _check_interlocks(state)
            sequence = active_steps(client, state)
            if state["step"] not in sequence:
                raise WorkcellError(
                    "Current stage no longer belongs to the scenario. Reset the cycle.", 409
                )
            stage = STEPS[state["step"]][0]
            details = {
                "stage": stage,
                "hole": state["selected_hole"],
                "resources": dict(state["roles"]),
                "result": "simulated_pass",
                "telemetry": deepcopy(state["telemetry"]),
            }
            if payload.get("skill"):
                details["skill"] = payload["skill"]
            if stage == "inspect":
                quality = specification(client, state)["quality"]
                measured = state["telemetry"]["hole_diameter"]
                if not quality["hole_min"] <= measured <= quality["hole_max"]:
                    raise WorkcellError("Hole inspection outside the PCD diameter range.", 409)
                details["hole_diameter"] = measured
            if stage == "rivet":
                details["rivet_segments"] = deepcopy(state["rivet_segments"])
            if state["step"] == sequence[-1]:
                state["completed_holes"] += 1
                if state["scenario"] == "panel_drilling_riveting":
                    state["telemetry"]["tool_holes"] += 1
                if state["completed_holes"] == state["total_holes"]:
                    state.update(phase="completed", step=-1)
                else:
                    state["selected_hole"] += 1
                    state["step"] = sequence[0]
                    state["telemetry"]["hole_diameter"] = 0.0
            else:
                state["step"] = sequence[sequence.index(state["step"]) + 1]
        elif action == "fault":
            fault = payload.get("fault")
            switches = {
                "guard_open": "guard_closed",
                "low_pressure": "pressure_ok",
                "tool_worn": "tool_ok",
            }
            if fault not in switches:
                raise WorkcellError("Unknown demo fault.")
            if state["phase"] == "fault":
                raise WorkcellError("Resolve the existing fault first.", 409)
            state["interlocks"][switches[fault]] = False
            state.update(fault=fault, phase="fault")
            if fault == "low_pressure":
                state["telemetry"]["air_pressure"] = 0.4
            details = {"fault": fault, "intervention": "operator_review_required"}
        elif action == "recover":
            if state["phase"] != "fault":
                raise WorkcellError("No fault to recover.", 409)
            details = {"fault": state["fault"], "review": "operator_confirmed_in_demo"}
            state["interlocks"] = dict.fromkeys(state["interlocks"], True)
            state["telemetry"]["air_pressure"] = state["parameters"]["air_pressure"]
            state.update(fault="none", phase="paused" if state["step"] >= 0 else "ready")
        elif action == "reset":
            if state["phase"] == "running":
                raise WorkcellError("Pause the cycle before resetting.", 409)
            if state["phase"] == "fault":
                raise WorkcellError("Review and recover the fault before resetting.", 409)
            state.update(phase="ready", step=-1, completed_holes=0, selected_hole=1)
            state["execution_id"] = uuid.uuid4().hex
            state["telemetry"].update(hole_diameter=0.0, position_error=0.0)
        elif action == "scenario":
            if state["phase"] not in ("ready", "completed"):
                raise WorkcellError("Finish or reset the cycle before rebinding roles.", 409)
            scenario = payload.get("scenario")
            roles = payload.get("roles")
            definition = client.get_submodel(SCENARIO_ID)
            model = {domain_key(el): decode(el) for el in definition["submodelElements"]}
            if scenario not in model["templates"] or not isinstance(roles, dict):
                raise WorkcellError("Unknown scenario or missing roles.")
            required_roles = {
                "tool_robot": "tool",
                "backing_robot": "backing",
                "inspection": "inspection",
            }
            if set(roles) != set(required_roles) or len(set(roles.values())) != 3:
                raise WorkcellError("Bind three distinct resources to the scenario roles.")
            for role, resource in roles.items():
                available = resource_capabilities(
                    client, resource, model["resources"].get(resource, "")
                )
                required = role_capability_requirements(
                    client,
                    scenario,
                    required_roles[role],
                    model["templates"][scenario].get(
                        f"required_{required_roles[role]}_capabilities", ""
                    ),
                )
                if resource not in model["resources"] or not required <= available:
                    raise WorkcellError(
                        f"Resource {resource} does not provide capabilities for {role}."
                    )
            state.update(
                scenario=scenario,
                roles=roles,
                phase="ready",
                step=-1,
                completed_holes=0,
                selected_hole=1,
            )
            details = {"scenario": scenario, "roles": roles}
            state["execution_id"] = uuid.uuid4().hex
        else:
            raise WorkcellError("Unknown workstation action", 404)
        _telemetry(state)
        state["revision"] += 1
        state["updated_at"] = now()
        event = {
            "id": uuid.uuid4().hex,
            "action": action,
            "timestamp": state["updated_at"],
            "revision": state["revision"],
            "details": details,
            "mode": "simulation",
            "configuration": {
                "profile_key": state.get("profile_key", "pcd_04_b"),
                "condition_key": state.get("condition_key", "case_1"),
                "source_sha256": active_profile(state)["source_sha256"],
                "execution_id": state.get("execution_id", "legacy"),
            },
        }
        if action == "recipe" and state.get("rivet_segments") != before.get("rivet_segments"):
            event["program_change"] = {
                "before": before.get("rivet_segments", {}),
                "after": deepcopy(state["rivet_segments"]),
            }
        state["events"].append(event)
        # One document contains the state and its evidence. No separate JSON cache.
        sm["submodelElements"] = [encode(k, v) for k, v in state.items()]
        from .semantics import ensure_concepts

        ensure_concepts(client, [sm])
        client.replace_submodel(STATE_ID, sm)
        _, observed = read_state(client)
        if observed != state:
            raise WorkcellError(
                "AAS readback differs from the submitted state. Refresh before retrying.", 502
            )
        return {"state": observed, "event": event, "verified": True}
