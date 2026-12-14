# ApiScenario

**API Scenario Testing and Automation** — a scenario-driven HTTP API testing tool with a CLI and Windows desktop workflows.

ApiScenario lets you describe multi-step API workflows in YAML or JSON, execute them in order, pass values between steps, validate responses, and export machine-readable or HTML reports.

> Current status: early development (0.x). The CLI engine and initial PySide6 desktop interface are available; Windows packaging is in progress.

## Features

- YAML and JSON scenario files.
- HTTP methods, URL parameters, headers, query parameters, JSON bodies, and per-step timeouts.
- Variable interpolation with `{{variable_name}}`.
- Environment profiles for Development, Test, Staging, and Production configurations.
- Secret values loaded from operating-system environment variables and redacted from generated reports.
- Setup and teardown hooks for creating and cleaning temporary test resources.\n- Extract values from JSON responses and reuse them in later requests.
- Assertions for status codes, response headers, JSON values, and response time.
- Configurable retry policy for transient HTTP statuses and transport errors.
- Continue-on-failure execution so one run can report multiple failures.
- JSON and standalone HTML reports.
- Readable terminal output and non-zero exit code when a run fails.
- Initial PySide6 desktop interface with background execution and live step results.

## Requirements

- Python 3.12+
- [uv](https://docs.astral.sh/uv/)
- Network access to the target API.

## Quick start

```bash
uv sync
uv run apiscenario validate examples/basic.yaml
uv run apiscenario run examples/basic.yaml
uv run apiscenario run examples/basic.yaml --json report.json --html report.html
```

## Scenario example

```yaml
name: Example API workflow
base_url: https://httpbin.org
variables:
  request_id: demo-001
steps:
  - id: inspect
    name: Inspect request
    method: GET
    url: /anything/{{request_id}}
    expect:
      status: 200
      json:
        url:
          contains: demo-001
  - id: check-status
    name: Check status endpoint
    method: GET
    url: /status/204
    expect:
      status: 204
```

## Environment profiles

Keep environment-specific values in a separate YAML file. Secret values are referenced by environment-variable name, never stored in the profile:

```yaml
environments:
  staging:
    base_url: https://staging-api.example.com
    variables:
      api_version: v1
    secrets:
      api_token: APISCENARIO_STAGING_TOKEN
```

Set `APISCENARIO_STAGING_TOKEN` in the operating system environment, then run:

```bash
apiscenario run examples/basic.yaml --env staging --env-file examples/environments.yaml
```

See [docs/scenario-format.md](docs/scenario-format.md) for profile structure, precedence, secret handling, and the complete scenario format.

## Desktop application

Install the desktop dependency and launch the GUI:

```bash
uv sync --extra desktop
uv run apiscenario-gui
```

The desktop interface supports scenario selection, environment profiles, background execution, live step results, and JSON/HTML report export. Install the `desktop` extra on Windows as well.

## CLI

```bash
apiscenario validate path/to/scenario.yaml
apiscenario run path/to/scenario.yaml
apiscenario run path/to/scenario.yaml --json result.json
apiscenario run path/to/scenario.yaml --html result.html
apiscenario run path/to/scenario.yaml --env staging --env-file environments.yaml
```

## Security

- Do not commit credentials, tokens, private URLs, or production data.
- Prefer environment profiles and operating-system environment variables for secrets.
- Secret values configured through a profile are redacted from generated report fields.
- ApiScenario does not disable TLS certificate verification by default.
- Requests are sent to the URLs specified by the scenario. Review scenario files before running them.
- Reports may contain response data and non-secret headers. Treat them as potentially sensitive.

## Development

```bash
uv sync --extra dev
uv run pytest
uv run ruff check .
uv run ruff format --check .
```

## Roadmap

- [x] Initial scenario schema and validation
- [x] Sequential HTTP execution and response assertions
- [x] Variable extraction and interpolation
- [x] JSON and HTML reports
- [x] CLI and automated tests
- [x] Environment profiles and secret redaction
- [x] Configurable per-step retry policies
- [x] Setup/teardown hooks
- [x] Initial Windows desktop UI (PySide6)
- [ ] Windows executable build

## License

MIT. See [LICENSE](LICENSE).
