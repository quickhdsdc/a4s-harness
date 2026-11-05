"""Dual-robot workcell demo, on the same AAS and ledger as the harness."""

from typing import Literal

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, ConfigDict, Field, StrictBool, StrictFloat, field_validator

from ..machines.drilling_riveting import service
from ..machines.drilling_riveting.model import CELL_ID
from .aas_routes import _client, _fail
from .write_routes import _recorded

router = APIRouter(prefix="/api/workstation", tags=["Drilling and riveting"])


class ActionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    expected_revision: int = Field(ge=0)
    parameters: dict[str, StrictFloat] | None = None
    fault: Literal["guard_open", "low_pressure", "tool_worn"] | None = None
    scenario: Literal["panel_drilling_riveting", "panel_inspection"] | None = None
    roles: dict[str, str] | None = None
    profile_key: str | None = Field(default=None, max_length=80)
    condition_key: str | None = Field(default=None, max_length=80)
    restart_cycle: StrictBool = False
    rivet_segments: dict[str, dict] | None = None

    @field_validator("expected_revision", mode="before")
    @classmethod
    def revision_is_not_boolean(cls, value):
        if isinstance(value, bool):
            raise ValueError("expected_revision must be an integer")
        return value


def _run(fn):
    try:
        with _client() as client:
            return fn(client)
    except service.WorkcellError as exc:
        raise HTTPException(exc.status, str(exc)) from exc
    except Exception as exc:
        raise _fail(exc, "Workstation AAS unavailable") from exc


@router.get("")
def workstation():
    return _run(service.snapshot)


@router.post("/actions/{action}")
def action(action: str, body: ActionRequest):
    result = _run(
        lambda client: service.mutate(
            client, action, body.expected_revision, body.model_dump(exclude_none=True)
        )
    )
    warning = _recorded("workstation_action", CELL_ID, result["event"])
    if warning:
        result["recording_warning"] = warning
    return result


@router.post("/skills/{skill}")
def execute_skill(skill: str, body: ActionRequest):
    def invoke(client):
        # Resolve the skill contract from the AAS, including its allowed stage.
        from ..machines.drilling_riveting.model import SKILLS_ID, STEPS, decode
        from ..machines.drilling_riveting.semantics import domain_key

        sm = client.get_submodel(SKILLS_ID)
        contract = next((el for el in sm["submodelElements"] if domain_key(el) == skill), None)
        if not contract:
            raise service.WorkcellError("Unknown skill", 404)
        fields = {
            domain_key(el): decode(el) for el in contract["value"] if el["modelType"] == "Property"
        }
        with service.LOCK:
            _, state = service.read_state(client)
            if state["step"] < 0 or STEPS[state["step"]][0] != fields["stage"]:
                raise service.WorkcellError("Skill precondition failed: wrong process stage", 409)
            return service.mutate(client, "advance", body.expected_revision, {"skill": skill})

    result = _run(invoke)
    warning = _recorded("workstation_skill", CELL_ID, {"skill": skill, **result["event"]})
    if warning:
        result["recording_warning"] = warning
    return result
