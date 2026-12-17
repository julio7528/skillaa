# AI architecture for Automation 360 engineering

## Separation of concerns

### 1. Knowledge catalog
Structured records for package/version/action, parameters, data types, constraints, platform support, docs URL, and evidence provenance.

### 2. Serialization registry
Versioned JSON Schema and action templates. Store observed export samples separately from conceptual models.

### 3. Canonical intermediate representation
Optional internal model for reasoning. It is not an Automation Anywhere import file.

### 4. Compiler / serializer
Maps canonical operations to exact AA nodes using version-specific templates and typed value encoders.

### 5. Validator
Deterministic JSON Schema and semantic checks. LLM must not be the authority for field validity.

### 6. Runtime adapter
Imports/runs bots in a sandbox Control Room and retrieves execution logs where authorized.

## Suggested services

- PackageCatalogService
- ActionCatalogService
- ExportParser
- CanonicalModelMapper
- AutomationSerializer
- StaticValidationService
- DiffService
- RuntimeTestService
- KnowledgeIngestionService

## Retrieval policy

For command generation, retrieve:
1. exact package/action/version record;
2. one or more real exported examples of the same action/version;
3. relevant official documentation;
4. target Control Room compatibility information.

For general explanation, official documentation and examples are sufficient. For serialization, documentation alone is insufficient.

## Learning loop

Only promote new knowledge when:
- source export is known to have imported successfully;
- package/version is recorded;
- sample is sanitized;
- field semantics are understood or explicitly marked opaque;
- regression tests pass.

Do not learn from an unverified LLM-generated bot as if it were a valid template.
