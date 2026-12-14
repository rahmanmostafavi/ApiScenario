# Scenario file format

ApiScenario accepts YAML (`.yaml`, `.yml`) and JSON (`.json`) files.

## Top-level properties

| Property | Required | Description |
|---|---:|---|
| `name` | Yes | Human-readable scenario name |
| `base_url` | Yes | Absolute HTTP or HTTPS base URL; can be overridden by an environment profile |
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

Use `{{name}}` in string values. Environment variables can also be referenced directly as `{{env:VARIABLE_NAME}}`. Undefined variables cause the step to fail; they are never silently replaced.

After a response, values can be extracted for later steps:

```yaml
extract:
  created_id: $.data.id
```

JSON paths currently support object properties and numeric array indexes, such as `$.items.0.id`.

## Environment profiles

Keep environment-specific URLs and non-secret overrides outside the scenario file. Create a YAML file with an `environments` mapping:

```yaml
environments:
  staging:
    base_url: https://staging-api.example.com
    variables:
      api_version: v1
    secrets:
      api_token: APISCENARIO_STAGING_TOKEN
```

The `secrets` mapping connects a scenario variable name to an operating-system environment variable. The secret value is read at runtime and must not be written into the profile file.

Run the scenario with:

```bash
# Set the secret in the current shell/session first.
apiscenario run examples/basic.yaml --env staging --env-file examples/environments.yaml
```

The same options work with `uv run apiscenario`. `--env` and `--env-file` must be supplied together. A missing profile or secret environment variable stops execution before any HTTP request is sent.

Precedence is: scenario variables, then profile variables/secrets, then values extracted from responses during execution. The profile's `base_url` overrides the scenario's base URL when provided.

Values declared under `secrets` and values referenced through `{{env:VARIABLE_NAME}}` are redacted from response excerpts, assertion values, request URLs, and step errors in generated reports. Secret values are not persisted by ApiScenario. Avoid placing secrets in ordinary scenario variables, assertion literals, or response data unless they are configured through the profile's `secrets` mapping.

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

## Setup and teardown

Optional `setup` and `teardown` arrays use the same request-step format as the main `steps` array.

- `setup` runs before the main test steps. Extracted variables are available to later setup steps, tests, and teardown.
- If a setup step fails, remaining setup steps and all main test steps are skipped.
- `teardown` runs after the main test phase, including when setup or a test step fails. It is intended for deleting temporary resources and restoring test data.
- Teardown steps run sequentially. A teardown failure marks the overall scenario as failed.
- Lifecycle results appear in reports with `setup.`, `test.`, and `teardown.` step ID prefixes.

Example:

```yaml
name: Temporary resource lifecycle
base_url: https://api.example.com
setup:
  - id: create-resource
    method: POST
    url: /resources
    body:
      name: temporary
    expect:
      status: 201
    extract:
      resource_id: $.id
steps:
  - id: read-resource
    method: GET
    url: /resources/{{resource_id}}
    expect:
      status: 200
teardown:
  - id: delete-resource
    method: DELETE
    url: /resources/{{resource_id}}
    expect:
      status: 204
```

Treat teardown as cleanup logic: design it to be safe and repeatable, and avoid using production data for destructive tests.

## Execution behavior

Steps within each phase run sequentially. A failed main test does not prevent later main tests from running. A failed setup step stops the setup and skips main tests. Teardown is still attempted. The overall run fails if any executed step fails.
