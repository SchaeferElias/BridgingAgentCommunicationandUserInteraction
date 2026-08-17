# HITL Protocol Example Instances

Example instances of the HITL protocol that validate against the schemas in
`../2_01_hitlSchemaDefinitions`.

- `request.example.json` — a request that exercises all five argument variants,
  namely a plain string, a number with a minimum and maximum, a boolean, a
  single-select enumeration, and a multi-select enumeration.
- `response.example.json` — a corresponding `edit` response that returns only
  the modified arguments as a value delta, echoing the `correlationData` of the
  request unchanged.

Both instances are validated against the schemas by the verifiers in
`../hitl_verifier` (`validate_request.py` and `validate_response.py`).
