# HITL Protocol Schema Definitions

The two JSON Schema documents (Draft 2020-12) that define the proposed
human-in-the-loop (HITL) protocol.

- `request.schema.json` — the HITL request schema.
- `response.schema.json` — the HITL response schema.

A request message must validate against the request schema and a response
message against the response schema. The schemas define the structure of a
message only. The relational obligations that a self-contained schema cannot
express, such as the global uniqueness of the `id`, the echoing of the `id` and
`correlationData` from the request, the membership of the chosen `interaction`
in the permitted set, and the re-validation of each returned value against the
type the request declared, are runtime obligations of the participating systems.

These files are the canonical definitions referenced throughout the thesis and
by the accompanying converters, verifiers, and framework examples in this
repository. The verifier in `../schema_verifier` checks that both are legal
Draft 2020-12 schemas, and `../hitl_verifier` validates example instances
against them.
