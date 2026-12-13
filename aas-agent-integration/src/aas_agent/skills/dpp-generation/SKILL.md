---
name: aas-dpp-generation
description: Generate an AAS Digital Product Passport from supplier documents and IDTA templates, retaining field provenance and reporting mandatory gaps. Use for DPP creation or enrichment through A4S.
---

# Generate an AAS Digital Product Passport

Adapted from A4S `a4s/skills/dpp-generation/SKILL.md`. Use the configured A4S AAS
MCP server, or the installed `aas` CLI when working locally with shell access.
The result is a source-grounded AAS and a completeness report. Metamodel
validation and template completeness do not establish regulatory compliance.

## Connect and choose templates

1. Call `aas_help` to learn the server workspace, write mode, and available syntax.
   Tool names may have a client-specific MCP prefix. CLI examples below map to
   `aas_cli(argv=[...])`, omitting `aas` and `--json`; preserve empty path arguments.
2. Read the supplier document and identify product class, configuration and scope.
   Discover actual template identifiers with `aas smt list`, then inspect each
   with `aas smt show <template-id>`. A template's semanticId carries its meaning;
   its idShort is a label. Never assume the template identifier is its semanticId.
3. Choose templates based on source coverage and applicable requirements. Read
   cardinalities: mandatory fields missing from the source become report findings.

## Extract evidence

Put source documents in the workspace reported by `aas_help`. Use `aas_extract`
with source and output paths, or run `a4s extract --pdf <file> --out <entities.json>`
locally. Read the resulting file with `aas_artifact(action="read", path=...)`;
follow `next_offset` while `truncated` is true.

The extraction CLI, semantic index, and matcher need separately configured
server-side model/embedding credentials. A Codex or Claude subscription does not
configure those providers. If unavailable, extract entities directly with the
host agent and write the entities JSON using `aas_artifact(action="write", ...)`,
or choose target paths from the discovered template and use explicit `aas set`.
The current extraction/matcher shape is an object with an `entities` array, e.g.
`{"entities":[{"entity":"rated voltage","value":"24","unit":"V","description":"nominal DC voltage","source":"supplier.pdf p.3"}],"configurations":[],"warnings":[]}`.
Keep product configuration in the entity's optional `variant` field when applicable.
Direct field writes can proceed without the matcher.

Keep each value, its unit, and document/page evidence separately. Record
configuration differences and uncertain readings. Resolve unit conversions
explicitly with a recorded derivation; retain absent values as gaps.

## Create and populate

Create only the requested asset and submodels. Discover existing instances first;
use stable asset identity and discovered references when continuing existing work.
For existing submodels, call `aas_snapshot` with a fresh backup filename before editing.

```text
aas shell create <aas-id> --id-short <label> --global-asset-id <asset-id>
aas smt instantiate <discovered-template-id> --as <new-sm-id> --id-short <label> --attach-to <aas-id>
aas sm tree <new-sm-id>
```

Instantiate the discovered template to retain semanticIds. Include optional slots
when evidence covers them; template example values are only for explicitly requested
demo data. Preview supported mutations with `--dry-run`. For real writes, the
operator starts the MCP server with `--allow-writes`; keep actions within the
user's task scope.

For a small mapping, inspect `aas el show <sm-id> <path>` and write the exact path:

```text
aas set <sm-id> <path> <value>
aas set <sm-id> ManufacturerName "Example Manufacturer@en" --lang
```

For a larger mapping with configured retrieval:

```text
aas index <sm-id>
aas match --entities entities.json --into <sm-id> --out plan.json --no-create
aas populate --plan plan.json --dry-run
aas populate --plan plan.json --skip-warnings
```

Read the plan before applying. Check semantic meaning, parent collection, unit,
source and proposed changes. `--no-create` keeps unmatched entities in the report
instead of adding fields outside the chosen template. The current `populate`
command may also remove empty Properties and collections after a fully successful application;
inspect its cleanup results and retain the pre-edit snapshot. Use explicit `set`
commands when that cleanup would exceed the requested scope.

Use `aas_batch(commands=[...])` for reviewed independent field writes (at most 50
commands). It runs in order and stops after a failure; completed writes persist.
Read every result, and inspect actual repository state before retrying a timeout.

## Verify and deliver

For each created/changed submodel run:

```text
aas validate <sm-id>
aas smt diff <template-id> <sm-id>
```

Fix metamodel findings. Report mandatory `missing` versus `empty` fields,
unmapped evidence, unresolved units and uncertain values. Save a final snapshot
and a provenance report in the workspace, including asset/submodel/template IDs,
source locations, written field paths and conversion derivations. Completion
means every requested submodel is verified and each remaining gap is explained.
