import httpx

from apiscenario.runner import run_scenario


def test_runner_executes_steps_and_extracts_variables():
    def handler(request):
        if request.url.path == "/users":
            return httpx.Response(200, json={"data": {"id": 123}})
        return httpx.Response(200, json={"received": request.url.path})

    client = httpx.Client(transport=httpx.MockTransport(handler))
    scenario = {
        "name": "workflow",
        "base_url": "https://api.example.test",
        "steps": [
            {
                "id": "create",
                "method": "GET",
                "url": "/users",
                "expect": {"status": 200},
                "extract": {"user_id": "$.data.id"},
            },
            {
                "id": "read",
                "method": "GET",
                "url": "/users/{{user_id}}",
                "expect": {"status": 200},
            },
        ],
    }
    result = run_scenario(scenario, client=client)
    client.close()
    assert result.passed
    assert result.total == 2


def test_runner_marks_assertion_failure():
    client = httpx.Client(transport=httpx.MockTransport(lambda request: httpx.Response(404)))
    scenario = {
        "name": "failure",
        "base_url": "https://api.example.test",
        "steps": [{"id": "missing", "method": "GET", "url": "/missing", "expect": {"status": 200}}],
    }
    result = run_scenario(scenario, client=client)
    client.close()
    assert not result.passed
    assert result.failed_count == 1


def test_runner_retries_transient_status_then_passes():
    calls = 0

    def handler(request):
        nonlocal calls
        calls += 1
        return httpx.Response(503 if calls < 3 else 200)

    client = httpx.Client(transport=httpx.MockTransport(handler))
    scenario = {
        "name": "retry",
        "base_url": "https://api.example.test",
        "steps": [
            {
                "id": "health",
                "method": "GET",
                "url": "/health",
                "retry": {"attempts": 3, "delay_seconds": 0, "statuses": [503]},
                "expect": {"status": 200},
            }
        ],
    }
    result = run_scenario(scenario, client=client)
    client.close()
    assert result.passed
    assert calls == 3


def test_runner_does_not_retry_non_configured_status():
    calls = 0

    def handler(request):
        nonlocal calls
        calls += 1
        return httpx.Response(502)

    client = httpx.Client(transport=httpx.MockTransport(handler))
    scenario = {
        "name": "no retry",
        "base_url": "https://api.example.test",
        "steps": [
            {
                "id": "request",
                "method": "GET",
                "url": "/",
                "retry": {"attempts": 4, "statuses": [503]},
                "expect": {"status": 200},
            }
        ],
    }
    result = run_scenario(scenario, client=client)
    client.close()
    assert not result.passed
    assert calls == 1


def test_runner_redacts_profile_secrets_from_response_and_assertions():
    secret = "sensitive-token-value"
    client = httpx.Client(
        transport=httpx.MockTransport(lambda request: httpx.Response(200, json={"token": secret}))
    )
    scenario = {
        "name": "secret redaction",
        "base_url": "https://api.example.test",
        "steps": [
            {
                "id": "echo",
                "method": "GET",
                "url": "/echo",
                "headers": {"Authorization": "Bearer {{api_token}}"},
                "expect": {"status": 200, "json": {"token": secret}},
            }
        ],
        "variables": {"api_token": secret},
    }
    result = run_scenario(scenario, client=client, secret_values=[secret])
    client.close()
    serialized = str(result.to_dict())
    assert secret not in serialized
    assert "[REDACTED]" in serialized


def test_runner_redacts_direct_environment_variable_references(monkeypatch):
    secret = "legacy-env-secret"
    monkeypatch.setenv("APISCENARIO_TEST_SECRET", secret)
    client = httpx.Client(
        transport=httpx.MockTransport(lambda request: httpx.Response(200, text=secret))
    )
    scenario = {
        "name": "environment secret",
        "base_url": "https://api.example.test",
        "steps": [
            {
                "id": "echo",
                "method": "GET",
                "url": "/echo",
                "headers": {"Authorization": "Bearer {{env:APISCENARIO_TEST_SECRET}}"},
            }
        ],
    }
    result = run_scenario(scenario, client=client)
    client.close()
    assert secret not in str(result.to_dict())
    assert "[REDACTED]" in result.steps[0].response_excerpt
