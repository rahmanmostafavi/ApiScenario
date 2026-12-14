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


def test_setup_extracts_values_for_test_steps_and_teardown_runs_last():
    calls = []

    def handler(request):
        calls.append((request.method, request.url.path))
        if request.method == "POST" and request.url.path == "/resources":
            return httpx.Response(201, json={"id": "resource-42"})
        if request.method == "GET" and request.url.path == "/resources/resource-42":
            return httpx.Response(200, json={"id": "resource-42"})
        if request.method == "DELETE" and request.url.path == "/resources/resource-42":
            return httpx.Response(204)
        return httpx.Response(404)

    client = httpx.Client(transport=httpx.MockTransport(handler))
    scenario = {
        "name": "lifecycle",
        "base_url": "https://api.example.test",
        "setup": [
            {
                "id": "create-resource",
                "method": "POST",
                "url": "/resources",
                "body": {"name": "temporary"},
                "expect": {"status": 201},
                "extract": {"resource_id": "$.id"},
            }
        ],
        "steps": [
            {
                "id": "read-resource",
                "method": "GET",
                "url": "/resources/{{resource_id}}",
                "expect": {"status": 200},
            }
        ],
        "teardown": [
            {
                "id": "delete-resource",
                "method": "DELETE",
                "url": "/resources/{{resource_id}}",
                "expect": {"status": 204},
            }
        ],
    }
    result = run_scenario(scenario, client=client)
    client.close()

    assert result.passed
    assert [step.step_id for step in result.steps] == [
        "setup.create-resource",
        "test.read-resource",
        "teardown.delete-resource",
    ]
    assert calls == [
        ("POST", "/resources"),
        ("GET", "/resources/resource-42"),
        ("DELETE", "/resources/resource-42"),
    ]


def test_teardown_runs_even_when_a_test_step_fails():
    calls = []

    def handler(request):
        calls.append(request.url.path)
        if request.url.path == "/broken":
            return httpx.Response(500)
        return httpx.Response(204)

    client = httpx.Client(transport=httpx.MockTransport(handler))
    scenario = {
        "name": "cleanup after failure",
        "base_url": "https://api.example.test",
        "steps": [
            {
                "id": "broken",
                "method": "GET",
                "url": "/broken",
                "expect": {"status": 200},
            }
        ],
        "teardown": [
            {
                "id": "cleanup",
                "method": "DELETE",
                "url": "/temporary",
                "expect": {"status": 204},
            }
        ],
    }
    result = run_scenario(scenario, client=client)
    client.close()

    assert not result.passed
    assert calls == ["/broken", "/temporary"]
    assert result.steps[-1].passed


def test_setup_failure_skips_tests_but_still_runs_teardown():
    calls = []

    def handler(request):
        calls.append(request.url.path)
        if request.url.path == "/setup":
            return httpx.Response(500)
        return httpx.Response(204)

    client = httpx.Client(transport=httpx.MockTransport(handler))
    scenario = {
        "name": "failed setup",
        "base_url": "https://api.example.test",
        "setup": [
            {
                "id": "prepare",
                "method": "POST",
                "url": "/setup",
                "expect": {"status": 201},
            }
        ],
        "steps": [{"id": "main", "method": "GET", "url": "/must-not-run"}],
        "teardown": [
            {
                "id": "cleanup",
                "method": "DELETE",
                "url": "/cleanup",
                "expect": {"status": 204},
            }
        ],
    }
    result = run_scenario(scenario, client=client)
    client.close()

    assert not result.passed
    assert calls == ["/setup", "/cleanup"]
    assert [step.step_id for step in result.steps] == ["setup.prepare", "teardown.cleanup"]



def test_progress_callback_receives_each_completed_step_in_execution_order():
    client = httpx.Client(
        transport=httpx.MockTransport(lambda request: httpx.Response(200))
    )
    scenario = {
        "name": "progress",
        "base_url": "https://api.example.test",
        "setup": [{"id": "prepare", "method": "POST", "url": "/prepare"}],
        "steps": [{"id": "main", "method": "GET", "url": "/"}],
        "teardown": [{"id": "cleanup", "method": "DELETE", "url": "/cleanup"}],
    }
    observed = []
    result = run_scenario(scenario, client=client, progress_callback=observed.append)
    client.close()

    assert result.passed
    assert [step.step_id for step in observed] == [
        "setup.prepare",
        "test.main",
        "teardown.cleanup",
    ]
