import httpx

from apis_cenario.runner import run_scenario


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
    client = httpx.Client(
        transport=httpx.MockTransport(lambda request: httpx.Response(404))
    )
    scenario = {
        "name": "failure",
        "base_url": "https://api.example.test",
        "steps": [{"id": "missing", "method": "GET", "url": "/missing", "expect": {"status": 200}}],
    }
    result = run_scenario(scenario, client=client)
    client.close()
    assert not result.passed
    assert result.failed_count == 1
