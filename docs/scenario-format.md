# Scenario file format

ApiScenario accepts YAML (`.yaml`, `.yml`) and JSON (`.json`) files.

## Top-level properties

| Property | Required | Description |
|---|---:|---|
| `name` | Yes | Human-readable scenario name |
| `base_url` | Yes | Absolute HTTP or HTTPS base URL |
| `steps` | Yes | Ordered, non-empty list of requests |
| `variables` | No | Initial key/value variables |
| `timeout` | No | Default request timeout in seconds (15) |
| `follow_redirects` | No | Follow redirects (true) |

## Step properties

- `id`: unique identifier using letters, numbers, underscore, dot, or hyphen.
- `name`: optional display name.
- `method`: GET, POST, PUT, PATCH, DELETE, HEAD, or OPTIONS.
- `url`: absolute URL or path relative to `base_url`.
- `headers`, `query`: optional mappings.
- `body`: optional JSON value or string.
- `body_type`: `json` (default) or `content`.
- `timeout`: optional per-request timeout in seconds.
- `retry`: optional retry policy for transient HTTP statuses and transport errors.
- `expect`: response assertions.
- `extract`: mapping of variable names to simple JSON paths.

## Variables

Use `{{name}}` in string values. Environment variables can be referenced as `{{env:API_TOKEN}}`. Undefined variables cause the step to fail; they are never silently replaced.

After a response, values can be extracted for later steps:

```yaml
extract:
  created_id: $.data.id
```

JSON paths currently support object properties and numeric array indexes, such as `$.items.0.id`.

## Retry policy

Retry is disabled by default (one attempt). Configure it per step:

```yaml
retry:
  attempts: 3
  delay_seconds: 0.5
  statuses: [429, 500, 502, 503, 504]
```

- `attempts`: total request attempts, from 1 to 10.
- `delay_seconds`: initial delay between attempts, from 0 to 60 seconds. The delay doubles after each retry and is capped at 30 seconds.
- `statuses`: HTTP response codes that should be retried. Defaults to 429, 500, 502, 503, and 504.
- Transport errors (including timeouts) are retried as well.
- Only the final response is evaluated and included in the report. Retry is opt-in; consider whether repeating a non-idempotent request such as POST is safe for the target API.

## Assertions

```yaml
expect:
  status: 200
  max_duration_ms: 500
  headers:
    content-type:
      contains: application/json
  json:
    data:
      id: 42
      name:
        contains: sample
      optional_field:
        exists: false
      active:
        type: bool
```

- `status`: exact HTTP status code.
- `headers`: exact value or `contains` rule.
- `json`: recursively checks object properties; leaf values use equality. Special rules: `contains`, `exists`, and `type`.
- `max_duration_ms`: upper response-time bound.

The current JSON assertion implementation is object-oriented: nested JSON rules address object properties. Array selection is supported by extraction paths, not yet by assertion rules.

## Execution behavior

Steps run sequentially. A failed request or assertion does not prevent later steps from running. The overall run fails if any step fails. Extracted variables are available to subsequent steps only.
