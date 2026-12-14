# Agentic Factory Digital Twin

**An Explicit Industrial World Model centered on the Asset Administration Shell.**

A4S Harness provides the agent and operational foundation for an explicit factory
digital twin: inspect engineering context and operating state, invoke simulation
services, investigate anomalies, and prepare actions for human review. The **Asset
Administration Shell (AAS) is the semantic middle layer**: asset identities, units,
relationships, constraints and discoverable interfaces give applications and agents
a shared engineering context. Domain systems retain their own data and solvers.

The flagship film combines this foundation with the associated engineering runtime.
The three demonstrations cover a factory workcell world model, agent-assisted
shopfloor monitoring, and machine onboarding with AI-assisted AAS creation.

## See the digital twin in action

The animated previews link to the complete, silent videos with subtitles.

### 1. Agentic Factory Digital Twin as an Explicit Industrial World Model

**AAS semantics → explicit engineering models → multi-level simulation → reviewed actions.**

A generic Aircraft panel-assembly cell connects process documents, requirements,
native CAD geometry, asset composition and operating state through the AAS.
System-level discrete-event simulation evaluates resources, throughput and
disturbances; robot-level models connect kinematics and multibody simulation
interfaces. The agent discovers these services through semantic interfaces and
uses the same context for production queries, fault explanations and approved
virtual skills. Model construction, parameter optimization and calibration form
the architecture's engineering loop.

[![Animated preview: Explicit Industrial World Model](docs/videos/agentic-factory-digital-twin-world-model-en-preview.gif)](docs/videos/agentic-factory-digital-twin-world-model-en.mp4)

[Watch the factory twin film (2:36, English UI and subtitles)](docs/videos/agentic-factory-digital-twin-world-model-en.mp4).
Fresh recordings show native CAD, real agent tool calls, factory simulation,
robot-model checks, production and device queries, and reviewed virtual execution.
The closing simulation architecture places OpenUSD, NVIDIA Omniverse / Isaac Sim
and Warp / Newton around explicit model interfaces. See the
[NVIDIA Newton architecture](https://developer.nvidia.com/newton-physics).
All case and document identities in this edition use generic Aircraft identifiers.

### 2. Shopfloor twin: Festo monitoring and reviewed response

**Observe → investigate → approve → act → read back.**

An agent brings AAS equipment semantics, OPC UA observations and MES context
together to investigate an anomaly and prepare a maintenance and production
response. Operator approval precedes the demonstrated MES writes; subsequent
readback makes the result reviewable.

[![Animated preview: Festo monitoring and agent response](docs/videos/festo-agent-monitoring-public-en-preview.gif)](docs/videos/festo-agent-monitoring-public-en.mp4)

[Watch the Festo demo (2:10, English subtitles)](docs/videos/festo-agent-monitoring-public-en.mp4).
Machine footage and monitoring capture were recorded separately. The labeled
stop-for-inspection freeze-frame is an illustration, not evidence that the agent
stopped a PLC.

### 3. Semantic foundation: AAS creation and machine integration

**Discover → onboard → extract → review → publish structured asset knowledge.**

Discover machines in Eclipse SLM / FabOS, create an AAS from a blueprint, and enrich
it with information extracted from machine documents. Reviewed submodels make
engineering data available to connected factory applications and agents.

[![Animated preview: AAS creation and machine integration](docs/videos/aas-creation-machine-integration-public-en-preview.gif)](docs/videos/aas-creation-machine-integration-public-en.mp4)

[Watch the AAS integration demo (3:07, English subtitles)](docs/videos/aas-creation-machine-integration-public-en.mp4).
Device and network identifiers are redacted in this public edition.

## How the pieces fit together

| Layer | Role in the factory digital twin |
| --- | --- |
| Engineering and production context | PCD profiles, recipes, asset composition, capability descriptions and MES information |
| AAS semantic middle layer | Asset identity, submodels, units, relationships and configured interface bindings |
| Agent and tools | Discover and read context, investigate events, propose changes and invoke permitted operations |
| Operational interfaces | OPC UA signals and configured operations, MES adapters, local workflow simulation |
| Review and evidence | Policy checks, operator approval, execution records and readback |

Models, numerical backends and the agent have distinct responsibilities. The
film's simulation results retain their source and units; physical connectivity
depends on configured bindings and verified equipment integration. The standalone
[harness workstation](docs/drilling-riveting-workstation.md) also offers a lighter
workflow simulation for exploring process recipes and asset composition.

## Start locally

Follow the [tutorial](docs/tutorial.md) to install the Python package and frontend
dependencies and configure the local services. On Windows, run `start.cmd`.
For the [workcell](docs/drilling-riveting-workstation.md), use `start.cmd --skip-mes`.
Startup retains existing Docker volumes and selects a free API port when needed;
use the URLs printed at startup. The Operations page also has a built-in simulation.

External agents can use the separate [AAS CLI / Skills integration](aas-agent-integration/README.md)
([中文](aas-agent-integration/README.zh-CN.md)), with an optional stdio MCP bridge.
For cloud development and synchronization, read the [development handoff](docs/cloud-development.md).

Further engineering workflows: [reviewed AAS updates](docs/aas-instance-updates.md),
[IDTA template catalog](docs/idta-template-catalog.md),
[blueprint discovery and instance creation](docs/blueprint-library.md), and
[local BaSyx setup](BaSyxMinimal/README.md).

If you use this work in research, please [cite the A4S paper](#citation).

## Required AAS dependency versions

The local AAS Creation and reviewed-update workflow requires the following
tested versions, verified against the running environment on 2026-10-22.
Treat these as compatibility requirements; changing a version requires repeating
the template import, parse, instantiate and reviewed-update checks.

| Dependency | Required version |
| --- | --- |
| Python | `>=3.11,<3.15` (local verification: `3.14.0`) |
| BaSyx Python SDK | `basyx-python-sdk==2.2.0` |
| BaSyx AAS Environment | `2.0.0-milestone-15` |
| BaSyx AAS Registry | `2.0.0-SNAPSHOT`, locked to the tested image digest |
| BaSyx Submodel Registry | `2.0.0-SNAPSHOT`, locked to the tested image digest |
| BaSyx AAS Discovery | `2.0.0-SNAPSHOT`, locked to the tested image digest |
| BaSyx AAS Web UI | `SNAPSHOT`, locked to the tested image digest |
| MongoDB | `7.0.16` |
| Eclipse Mosquitto | `2.0.15` |

The SDK is pinned in both the `aas` and `ui` extras in `pyproject.toml`;
installing only the core CLI does not install it. For the AAS web workflow:

```powershell
.venv/Scripts/python.exe -m pip install -e ".[ui,aas]"
```

Docker images, including the mutable SNAPSHOT tags, are pinned by digest in
`BaSyxMinimal/docker-compose.yml`. Exact image references and verification
commands are in [the BaSyx README](BaSyxMinimal/README.md#required-versions).

The bundled IDTA catalog is a tested, curated import: 64 of 67 upstream template
models passed strict SDK parsing, 63 unique templates were included, and 201
compatibility adjustments were recorded in the generated catalog. The original
downloads are preserved unchanged. See [the import results and limitations](docs/idta-template-catalog.md#source-selection-and-results);
upgrading the SDK alone does not establish that every upstream template is valid.

## Connect an OPC UA server

Copy an AAS blueprint to a local JSON file and set the endpoint and node IDs in
its interface bindings. For readable properties, use a `valueSource` qualifier;
for callable operations, use an `invocationDelegation` qualifier. The format is
`opc.tcp://HOST:PORT#NODE_ID`, for example:

```json
{
  "type": "valueSource",
  "value": "opc.tcp://opc.example.org:4840#ns=2;s=Line1.Temperature"
}
```

Use the OPC UA Browse command or your server's address-space browser to get the
node IDs, then edit the copied blueprint and import it into your AAS repository.
Keep server addresses and credentials in your local configuration. See
[OPC UA connection setup](docs/opc-connection.md) for details and an operation
example.

## Project map

- `a4s/`: agent runtime, AAS and OPC UA clients, MES adapters, server API
- `frontend/`: web interface, including Operations and simulation
- `BaSyxMinimal/`: local AAS repository configuration and example blueprints
- `docs/`: setup, interface configuration, and repository layout
- `tests/`: automated checks

## Security and scope

Do not commit local `.env` files, access tokens, certificates, server addresses,
or exported production data. Use example hostnames in shared blueprints and put
deployment-specific values in local configuration. Simulation demonstrates
software behavior only; it does not validate or authorize physical equipment
actions.

## Citation

If you use A4S Harness or build on its approach in your research, please cite:

Li, J., Ruan, Q., Shi, D., Schneider, M., Meyer, O., Oberle, M., Yi, L., & Tao, F.
(2026). **Agentic active Asset Administration Shell for circular manufacturing.**
*Journal of Manufacturing Systems, 88*, 858–886.
[Paper](https://www.sciencedirect.com/science/article/pii/S0278612526001950) ·
[DOI: 10.1016/j.jmsy.2026.07.011](https://doi.org/10.1016/j.jmsy.2026.07.011)

```bibtex
@article{li2026agentic,
  title   = {Agentic active {Asset Administration Shell} for circular manufacturing},
  author  = {Li, Jianzhang and Ruan, Qian and Shi, Dachuan and Schneider, Matthias
             and Meyer, Olga and Oberle, Michael and Yi, Li and Tao, Fei},
  journal = {Journal of Manufacturing Systems},
  volume  = {88},
  pages   = {858--886},
  year    = {2026},
  doi     = {10.1016/j.jmsy.2026.07.011},
  url     = {https://www.sciencedirect.com/science/article/pii/S0278612526001950}
}
```

GitHub's **Cite this repository** menu uses [CITATION.cff](CITATION.cff),
which identifies this paper as the preferred citation.

## License

**Non-commercial research use only. Commercial use is prohibited.**

Original contributions controlled by the project licensors are offered under
the [Dachuan Shi Non-Commercial Research License 1.0](LICENSE)
(`LicenseRef-Dachuan-Shi-NC-1.0`). This includes a prohibition on commercial products,
paid services, customer projects, internal business use, commercial R&D and
commercial model training. A separate prior written authorization is required
for commercial use; this license grants none.

Third-party software, assets, datasets and previously granted rights retain
their applicable terms. See the repository's `LICENSING.md` for scope and
licensing history. This is source-available software, not OSI-approved
open-source software.
