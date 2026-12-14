# ApiScenario

**API Scenario Testing and Automation** — a scenario-driven HTTP API testing tool with a CLI-first workflow and a Windows desktop application roadmap.

ApiScenario lets you describe multi-step API workflows in YAML or JSON, execute them in order, pass values between steps, validate responses, and export machine-readable or HTML reports.

> Current status: early development (0.x). The first release focuses on a reliable CLI engine. The desktop interface and Windows packaging will follow after the execution model is validated.

## Features

- YAML and JSON scenario files.
- HTTP methods, URL parameters, headers, query parameters, JSON bodies, and per-step timeouts.
- Variable interpolation with `{{variable_name}}`.
- Extract values from JSON responses and reuse them in later requests.
- Assertions for status codes, response headers, JSON values, and response time.
- Configurable retry policy for transient HTTP statuses and transport errors.
- Continue-on-failure execution so one run can report multiple failures.
- JSON and standalone HTML reports.
- Readable terminal output and non-zero exit code when a scenario fails.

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

See [docs/scenario-format.md](docs/scenario-format.md) for the complete format and [examples](examples/).

## CLI

```bash
apiscenario validate path/to/scenario.yaml
apiscenario run path/to/scenario.yaml
apiscenario run path/to/scenario.yaml --json result.json
apiscenario run path/to/scenario.yaml --html result.html
```

## Security

- Do not commit credentials, tokens, private URLs, or production data.
- Prefer environment variables for secrets. Scenario variables support `{{env:VARIABLE_NAME}}` expansion.
- ApiScenario does not disable TLS certificate verification by default.
- Requests are sent to the URLs specified by the scenario. Review scenario files before running them.
- Reports may contain response data and headers. Treat them as potentially sensitive.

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
- [ ] Environment profiles and secret management improvements
- [x] Configurable per-step retry policies
- [ ] Setup/teardown hooks
- [ ] Windows desktop UI
- [ ] Windows executable build

## License

MIT. See [LICENSE](LICENSE).
