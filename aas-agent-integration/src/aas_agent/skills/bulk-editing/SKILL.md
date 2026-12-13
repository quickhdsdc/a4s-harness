---
name: aas-bulk-editing
description: Batch update, create, or prune AAS submodel elements with a complete snapshot, reviewed selection, and result verification. Use for bulk or repeated AAS edits.
---

# Edit AAS elements in bulk

Adapted from A4S `a4s/skills/bulk-editing/SKILL.md`. Use the configured A4S AAS
MCP tools; local users may execute equivalent `aas --json ...` commands.

## Inspect and select

1. Call `aas_help` for the workspace, write mode and command syntax. Resolve the
   requested asset and its submodels through discovery. Keep the selection within
   the user's requested asset, submodel and subtree.
2. Call `aas_snapshot(submodel_id=..., output="before-<unique-name>.json")`.
   This saves complete submodel JSON. Read it with `aas_artifact`, continuing at
   `next_offset` while `truncated` is true. Local agents can process it in Python.
3. Derive exact candidate paths and changes from that snapshot. For a submodel,
   children are in `submodelElements`; for a collection or list they are in `value`.
   Collections use child idShorts; list children use `[index]` without an idShort.
   Keep zero and false as real values when selecting empty Properties.

`aas sm tree` and `aas el ls` are bounded textual summaries even with `--json`:
the current JSON keys are `paths` or `children`, not an `elements` array. Use the
complete snapshot for structural filtering and backups. Use `aas el show` for
selected element metadata when needed.

## Prepare and apply

Show the selected count, exact target paths and proposed changes. Existing task
authorization covers the requested changes; resolve ambiguous deletion scope
before executing it. Use `--dry-run` on commands whose help exposes that flag.
The adapter's read-only mode permits previews but rejects repository mutations.
Actual writes require the operator to start the server with `--allow-writes`.

Build argument arrays, retaining values as single arguments, and call `aas_batch`:

```json
{
  "commands": [
    ["set", "urn:example:sm:part", "TechnicalData.RatedVoltage", "24"],
    ["set", "urn:example:sm:part", "Nameplate.ManufacturerName", "Example@en", "--lang"]
  ]
}
```

For element creation, inspect sibling idShorts first; duplicates make elements
unreadable by path. For deletion from the same `SubmodelElementList`, sort numeric
indices descending: deleting `Items[2]`, then `Items[1]`, then `Items[0]` preserves
the intended targets. Avoid selecting both an ancestor and its descendant.

Each batch accepts at most 50 commands, validates all syntax/policy first, and
executes sequentially under the adapter lock. It stops on the first reported
failure. It provides no transaction, rollback, or protection from other AAS clients.
Read the returned command indices, failure and `not_run` count. For partial success
or timeout, inspect current state and rebuild the remaining selection before
retrying; old list indices may now point to different elements.

Operation invocation and OPC access are excluded from this integration.

## Verify

Save a fresh after-snapshot, compare expected changes against actual state, and
run `aas validate <sm-id>`. Account for every selected path, including failed or
unexecuted commands. Report counts of attempted/succeeded/failed/not-run changes,
verification findings, and backup locations. Keep before/after artifacts for recovery;
the snapshot is evidence and does not implement automatic restoration.
