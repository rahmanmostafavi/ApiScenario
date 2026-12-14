from types import SimpleNamespace

from apis_cenario.assertions import evaluate_assertions


class FakeResponse:
    status_code = 201
    headers = {"content-type": "application/json"}
    payload = {"data": {"id": 7, "name": "demo"}}

    def json(self):
        return self.payload


def test_assertions_evaluate_status_headers_and_json():
    response = FakeResponse()
    results = evaluate_assertions(
        response,
        {
            "status": 201,
            "headers": {"content-type": {"contains": "json"}},
            "json": {"data": {"id": 7, "name": {"contains": "dem"}}},
        },
        12.5,
    )
    assert all(item.passed for item in results)


def test_assertion_failure_is_reported():
    results = evaluate_assertions(FakeResponse(), {"status": 200}, 1)
    assert len(results) == 1
    assert not results[0].passed
