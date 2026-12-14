import pytest

from apis_cenario.variables import (
    VariableError,
    extract_json_path,
    resolve_string,
    resolve_value,
)


def test_interpolates_variables():
    assert resolve_string("/users/{{user_id}}", {"user_id": 17}) == "/users/17"


def test_undefined_variable_raises():
    with pytest.raises(VariableError):
        resolve_string("{{missing}}", {})


def test_resolves_nested_values():
    assert resolve_value({"headers": {"X-ID": "{{id}}"}}, {"id": "abc"}) == {
        "headers": {"X-ID": "abc"}
    }


def test_extracts_object_and_array_values():
    payload = {"items": [{"id": 9}]}
    assert extract_json_path(payload, "$.items.0.id") == 9


def test_missing_json_path_raises():
    with pytest.raises(VariableError):
        extract_json_path({}, "$.unknown")
