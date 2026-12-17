# Static validation rules

Use these checks as a baseline. Mark inferred checks as such until confirmed against actual exports.

## JSON and root structure

- `JSON-001 ERROR`: invalid JSON syntax.
- `ROOT-001 WARNING`: missing `nodes`, `variables`, or `packages` in a document expected to be a Task Bot export.
- `ROOT-002 INFO`: preserve unknown root-level fields.
- `ROOT-003 UNKNOWN`: whether a particular root field is mandatory for all bot types.

## Nodes

- `NODE-001 ERROR`: duplicate non-empty `uid`.
- `NODE-002 WARNING`: missing `uid` on a node.
- `NODE-003 WARNING`: missing `packageName` or `commandName`.
- `NODE-004 UNKNOWN`: node command cannot be resolved in the versioned catalog.
- `NODE-005 WARNING`: `disabled` has a non-boolean value.
- `NODE-006 INFO`: preserve original order.
- `NODE-007 WARNING`: recursive node nesting exceeds configured safety limit.
- `NODE-008 UNKNOWN`: unexpected compound node fields (`children`, `branches`, etc.).

## Packages

- `PKG-001 ERROR`: duplicate package manifest entries with conflicting versions.
- `PKG-002 WARNING`: node package missing from manifest.
- `PKG-003 UNKNOWN`: package version not present in local catalog.
- `PKG-004 WARNING`: package disabled/unavailable in target Control Room.
- `PKG-005 WARNING`: platform compatibility mismatch.
- `PKG-006 WARNING`: parent/child shared-session version mismatch where documented.

## Attributes and typed values

- `ATTR-001 WARNING`: duplicate attribute names in the same attribute list.
- `ATTR-002 UNKNOWN`: action has an attribute not present in the matching version catalog.
- `ATTR-003 ERROR`: known required attribute is missing.
- `ATTR-004 ERROR`: known attribute has an incompatible typed value.
- `ATTR-005 INFO`: preserve unknown fields in typed envelopes.
- `VALUE-001 WARNING`: type discriminator is missing.
- `VALUE-002 WARNING`: discriminator and payload key disagree.
- `VALUE-003 INFO`: numeric payload encoded as string is permitted by observed sample; do not coerce automatically.
- `VALUE-004 WARNING`: expression and literal payload are mixed ambiguously.

## Variables

- `VAR-001 ERROR`: duplicate variable names (unless target format explicitly supports scoping).
- `VAR-002 WARNING`: expression references a variable not declared in the document.
- `VAR-003 WARNING`: variable type and known action input/output type mismatch.
- `VAR-004 INFO`: unused variable; do not delete automatically.
- `VAR-005 WARNING`: input/output flags conflict with intended parent-child mapping.
- `VAR-006 UNKNOWN`: variable scope behavior not established by export.

## Control flow

- `FLOW-001 WARNING`: compound node has children but no known control-flow catalog entry.
- `FLOW-002 WARNING`: child node is malformed or missing required fields.
- `FLOW-003 UNKNOWN`: branch serialization cannot be resolved.
- `FLOW-004 WARNING`: condition operator incompatible with condition type, when catalogued.
- `FLOW-005 WARNING`: condition references undeclared variable.
- `FLOW-006 INFO`: preserve empty `branches` arrays if present in source.
- `FLOW-007 UNKNOWN`: exact execution ordering for unrecognized branch structures.

## References and runtime dependencies

- `REF-001 WARNING`: TaskBot repository path is unresolved or outside expected workspace.
- `REF-002 WARNING`: file/repository URI cannot be resolved.
- `REF-003 UNKNOWN`: UI object payload is empty or opaque; static validation cannot prove selector validity.
- `REF-004 WARNING`: credential literal detected; replace with Credential Vault/credential variable.
- `RUN-001 UNKNOWN`: runtime behavior cannot be proven statically.
- `RUN-002 INFO`: recommend test in isolated Control Room workspace.

## Severity semantics

- ERROR = deterministic violation against known contract.
- WARNING = suspicious or likely incorrect.
- INFO = useful observation.
- UNKNOWN = needs environment data or a real export.
