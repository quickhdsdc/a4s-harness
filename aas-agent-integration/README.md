# A4S AAS: Codex / Claude Code Integration

English | [简体中文](README.zh-CN.md)

Use the existing `aas` CLI and the DPP generation and bulk editing workflows from
external agents. This separately installable Python adapter depends on the matching
`a4s-harness` version and reuses its CLI implementation. It requires a reachable
AAS/BaSyx service. The A4S Web UI and agent loop do not need to be running.

The package provides a local **stdio MCP server** and installable **Agent Skills**.
The MCP client launches the server process without a listening port. Agents can
read workflow instructions through MCP; installing Skills also lets Codex and
Claude Code discover them by task. This release does not include remote HTTP MCP.

## 1. Install

Use Python 3.11–3.14. From the repository root, create a separate environment.
These examples use Windows PowerShell:

```powershell
python -m venv aas-agent-integration/.venv
$py = (Resolve-Path aas-agent-integration/.venv/Scripts/python.exe).Path
& $py -m pip install . ./aas-agent-integration
```

On Linux/macOS, use `.venv/bin/python` and `.venv/bin/a4s-aas-mcp`. For development,
install separately with `pip install -e .` and `pip install -e ./aas-agent-integration`.

Maintainers can build two wheels and user documentation for distribution:

```powershell
& $py -m pip install build==1.2.2.post1
& $py aas-agent-integration/scripts/build_bundle.py
```

The builder creates `dist/bundle/` and `dist/a4s-aas-agent-0.1.0.zip` under this
directory. They contain the A4S runtime wheel, adapter wheel, English and Chinese
READMEs, configuration examples, licenses, source information, and a SHA256 manifest.
Third-party dependencies are downloaded during installation, requiring internet access.

End users run the following from the extracted bundle directory:

```powershell
python -m venv .venv
.venv/Scripts/python.exe -m pip install --find-links . a4s-aas-agent==0.1.0
```

The runtime wheel contains the existing A4S Python package, rather than a separately
trimmed AAS SDK. It excludes the checkout's root `.env`, research records, frontend,
databases, and BaSyx template deployment. Users connect their own services. Import
the IDTA templates needed for DPP creation beforehand and confirm they appear in
`aas smt list`. The bundle builder checks wheel file boundaries; dependency and
upstream material licenses still apply.

## 2. Connect Codex

Replace the service URL and absolute paths below. Port `8081` is an example;
use the endpoint for your deployment.

```powershell
$mcp = (Resolve-Path aas-agent-integration/.venv/Scripts/a4s-aas-mcp.exe).Path
codex mcp add aas --env A4S_AAS_ENDPOINT=http://127.0.0.1:8081 --env A4S_AAS_SSL_VERIFY=true -- $mcp --workspace C:/aas-workspace --allow-writes
codex mcp list
```

Alternatively, merge [examples/codex.config.toml](examples/codex.config.toml) into
your local `~/.codex/config.toml`. Increase `tool_timeout_sec` for long batches.

## 3. Connect Claude Code

```powershell
$mcp = (Resolve-Path aas-agent-integration/.venv/Scripts/a4s-aas-mcp.exe).Path
claude mcp add --transport stdio --scope user --env A4S_AAS_ENDPOINT=http://127.0.0.1:8081 --env A4S_AAS_SSL_VERIFY=true aas -- $mcp --workspace C:/aas-workspace --allow-writes
claude mcp list
```

Use `/mcp` inside Claude Code to inspect the connection. To share project configuration,
merge [examples/claude.mcp.json](examples/claude.mcp.json) into the target project's
`.mcp.json` and replace the paths. Commit configuration without credentials.
The client may need to reload or start a new session.

These examples enable repository writes for DPP creation and bulk editing. Omit
`--allow-writes` for repository read-only mode. Local entity, plan, and snapshot
files can still be created, and supported CLI dry-runs remain available.

## 4. Install the two Skills

Install into the project where the agent will work, such as `C:/my-aas-project`:

```powershell
$skills = (Resolve-Path aas-agent-integration/.venv/Scripts/a4s-aas-skills.exe).Path
& $skills --client codex --project C:/my-aas-project
& $skills --client claude --project C:/my-aas-project
```

The installer writes `.agents/skills/aas-{dpp-generation,bulk-editing}/SKILL.md`
for Codex and `.claude/skills/aas-{dpp-generation,bulk-editing}/SKILL.md` for
Claude Code. It exits without overwriting existing skill directories. It writes
only project Skills and leaves MCP configuration to the user. Remove the added
Skill directories to uninstall.

Invoke `$aas-dpp-generation` in Codex or `/aas-dpp-generation` in Claude Code.
Both clients can also select Skills based on the task.

Skill installation is optional: agents can call `aas_skill("dpp-generation")` or
`aas_skill("bulk-editing")` through MCP to read the same instructions. Connecting
MCP does not install Skill files on the client.

## 5. Use the integration

Example DPP request for Codex or Claude Code:

> Use AAS MCP to create a product passport from supplier.pdf in aas-workspace.
> Discover available templates and select them based on the document. Preserve
> each field's source and unit, leave missing values empty, then validate the
> result and report mandatory gaps.

Example bulk editing request:

> Use AAS MCP to remove empty Properties from the specified asset's TechnicalData
> submodel, preserving 0 and false. Save a complete snapshot and list candidate
> paths first, then perform the batch deletion, verify the result, and report
> failed or unexecuted changes.

| MCP tool | Purpose |
| --- | --- |
| `aas_help(topic)` | Get syntax and the command catalog from the current CLI parser, plus workspace and write mode |
| `aas_cli(argv)` | Execute an argument array, adding `--json` automatically; omit the `aas` executable name |
| `aas_batch(commands)` | Check all arguments, then run 1–50 commands sequentially, stopping on failure and returning individual results |
| `aas_skill(name)` | Read the bundled DPP or bulk editing workflow |
| `aas_snapshot(submodel_id, output)` | Save complete submodel JSON to a new file for filtering, comparison, and backup |
| `aas_artifact(action, path, ...)` | Read workspace text/JSON files in pages or create new files, preserving existing files |
| `aas_extract(kind, source, output, ...)` | Run the existing `a4s extract` on a workspace document to generate an entity file |

For example, pass `{"argv":["shell","list"]}` to `aas_cli`. A batch takes
`{"commands":[["set","<sm-id>","A","24"],["set","<sm-id>","B","42"]]}`.
Query actual syntax with `aas_help(["set"])` or `aas_help(["smt","instantiate"])`.
Clients may prefix MCP tool names with the server name.

## 6. Configuration and behavior

| Setting | Purpose |
| --- | --- |
| `A4S_AAS_ENDPOINT` | Required target AAS repository URL |
| `A4S_AAS_TOKEN` | Optional bearer token for the AAS/BaSyx service |
| `A4S_AAS_SSL_VERIFY=true` | Enable AAS TLS certificate verification; explicitly enabled in the examples |
| `A4S_SMT_ENDPOINT` | Template source repository, separate from the write target; defaults to the target service |
| `--workspace` | Required directory for documents, entities, plans, snapshots, and indexes |
| `--allow-writes` | Enable AAS repository creation, updates, and deletion; disabled by default |
| `--timeout` | Per-command subprocess timeout in seconds; defaults to 120; increase for long PDF extractions |

The adapter reads configuration from the MCP process environment and prevents the
CLI from implicitly loading the checkout's `.env`. The operator configures target
and template source endpoints on the server; commands cannot override them. File
arguments are restricted to the workspace. The adapter is not an operating system
sandbox: the CLI inherits process and network permissions. Direct terminal use of
`aas` follows the CLI's own configuration and permissions.

Model and embedding features in `aas_extract` and `index/find/match` use A4S's
provider configuration. Codex or Claude Code login does not supply API credentials
to those commands. Configure the local environment, for example with
`A4S_PROVIDER=openai`, `OPENAI_API_KEY`, and `A4S_MODEL`, and use A4S's existing
retrieval settings for embeddings. Azure and Anthropic use the existing A4S
configuration; Anthropic also requires its optional dependency extra. Extraction
may send document content to the configured model provider. Alternatively, the
host agent can extract and map fields itself, then batch explicit `set` commands.
All artifact paths refer to the machine running the MCP server.

Batches execute sequentially without transactions or automatic rollback. Calls
within one MCP process are serialized; other clients can still modify the AAS
concurrently. After a failure or timeout, inspect actual state before retrying,
especially after list deletions that shift indices. `ok=false` includes validation
or population failures reported in CLI JSON; exit code 0 alone does not establish
success.

Output has length limits and reports `truncated`. Long stdout is preserved in
`output_artifact`; batch result bodies exceeding the response budget are saved in
`result_artifact`. Read these files through `aas_artifact` in pages. A truncated
command output stops the batch because its complete result cannot be confirmed;
read the full result and inspect state before continuing.

This adapter supports AAS modeling and excludes `op` and `opc` commands. It does
not run the Harness approval gate or ledger. Client authorization and the server's
write switch are the control boundaries for this release. Successful CLI `populate`
commands may also clean up empty Properties and collections; review the plan and
save a snapshot first. Choose explicit `set` commands for precise field updates.
DPP template completeness and metamodel validation do not certify regulatory compliance.

## 7. Validation and sources

Maintainers can run the tests in a separate environment:

```powershell
& $py -m pip install pytest==9.1.0
& $py -m pytest -c aas-agent-integration/pyproject.toml aas-agent-integration/tests
```

The tests use a local mock AAS HTTP service and real MCP stdio handshakes and tool
calls. They do not connect production equipment or consume model APIs. Model
extraction from real supplier documents and physical equipment are outside their coverage.

The code and workflows originate from [A4S](https://github.com/quickhdsdc/a4s-harness).
The two Skills adapt `a4s/skills/dpp-generation` and `a4s/skills/bulk-editing`, adding
MCP arguments, current JSON output shapes, partial batch failure handling, and
complete snapshots. The adapter uses the repository's non-commercial research
license; see [LICENSE](LICENSE) and [LICENSING.md](LICENSING.md).

Official integration documentation: [Codex MCP](https://developers.openai.com/codex/mcp),
[Codex Skills](https://developers.openai.com/codex/skills),
[Claude Code MCP](https://code.claude.com/docs/en/mcp),
[Claude Code Skills](https://code.claude.com/docs/en/skills), and
[MCP stdio](https://modelcontextprotocol.io/specification/2025-11-25/basic/transports).
