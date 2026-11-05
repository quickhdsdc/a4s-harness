"""Reviewed document recipes, distinct from reusable task/scenario rules."""

from copy import deepcopy
import json
from pathlib import Path

DEFAULT_PROFILE = "pcd_04_b"


def reviewed_catalog():
    return json.loads(Path(__file__).with_name("pcd_catalog.json").read_text(encoding="utf-8"))


def builtin_profile(key=DEFAULT_PROFILE):
    return deepcopy(next(p for p in reviewed_catalog()["profiles"] if p["key"] == key))


def catalog_model():
    from .model import PROFILE_ID, encode, submodel

    return submodel(
        PROFILE_ID,
        "ProcessConfigurationCatalog",
        [
            encode("schema_version", 1),
            encode("default_profile", DEFAULT_PROFILE),
            encode("profiles", {p["key"]: p for p in reviewed_catalog()["profiles"]}),
        ],
    )


def read_profiles(client, *, with_paths=False):
    from .model import PROFILE_ID, decode
    from .semantics import domain_key

    sm = client.get_submodel(PROFILE_ID)
    parent = next(el for el in sm["submodelElements"] if domain_key(el) == "profiles")
    result = decode(parent)
    if with_paths:
        for el in parent["value"]:
            result[domain_key(el)]["aas_path"] = parent["idShort"] + "." + el["idShort"]
    return result


def active_profile(state):
    # Compatibility for the original explicitly RI-04-B demo. Provisioning migrates
    # that old state before the upgraded API is started; other profiles are never guessed.
    return state.get("profile_snapshot") or builtin_profile()


def bind_profile(state, profile, condition_key):
    from .service import WorkcellError

    if condition_key not in profile["conditions"]:
        raise WorkcellError("Unknown PCD applicability condition.")
    state.update(
        profile_key=profile["key"],
        condition_key=condition_key,
        profile_snapshot=deepcopy(profile),
        parameters=deepcopy(profile["parameters"]),
        rivet_segments=deepcopy(profile["rivet_segments"]),
        recipe_status="pcd_reference",
    )


def validate_segments(proposed, reference):
    from .service import WorkcellError

    if not isinstance(proposed, dict) or set(proposed) != set(reference):
        raise WorkcellError("Riveting segment identities must match the selected PCD program.")
    numeric = {
        "duration_ms": (0, 5000),
        "flow_channels": (0, 2),
        "seating_torque_pct": (0, 100),
        "bucking_force_daN": (0, 100),
    }
    import math

    for key, segment in proposed.items():
        original = reference[key]
        if set(segment) != set(original) or any(
            segment[k] != original[k] for k in ("order", "kind", "source_page")
        ):
            raise WorkcellError(
                "Segment order, action and provenance are defined by the selected PCD."
            )
        for field, (low, high) in numeric.items():
            value = segment[field]
            if (
                isinstance(value, bool)
                or not isinstance(value, (int, float))
                or not math.isfinite(value)
                or not low <= value <= high
            ):
                raise WorkcellError(f"{key}.{field}: outside demo range {low}..{high}")
        if segment["flow_channels"] not in (0, 1, 2):
            raise WorkcellError("Flow channels must be 0, 1 or 2.")
        if segment["kind"] == "wait" and segment["flow_channels"] != 0:
            raise WorkcellError("A wait segment must have zero flow channels.")
