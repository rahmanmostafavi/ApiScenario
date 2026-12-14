"""Response assertion evaluation."""

from typing import Any

from .models import AssertionResult


def evaluate_assertions(
    response: Any, expectations: dict[str, Any], duration_ms: float
) -> list[AssertionResult]:
    results: list[AssertionResult] = []

    if "status" in expectations:
        expected = expectations["status"]
        actual = response.status_code
        results.append(AssertionResult("HTTP status", actual == expected, expected, actual))

    for name, rule in expectations.get("headers", {}).items():
        actual = response.headers.get(name)
        if isinstance(rule, dict) and "contains" in rule:
            expected = rule["contains"]
            passed = actual is not None and str(expected) in actual
        else:
            expected = rule
            passed = actual == expected
        results.append(AssertionResult(f"Header: {name}", passed, expected, actual))

    if "json" in expectations:
        try:
            payload = response.json()
            _evaluate_json_rules(payload, expectations["json"], "$", results)
        except ValueError as exc:
            results.append(
                AssertionResult("Response is valid JSON", False, "JSON", str(exc))
            )

    if "max_duration_ms" in expectations:
        maximum = float(expectations["max_duration_ms"])
        results.append(
            AssertionResult(
                "Response time limit",
                duration_ms <= maximum,
                maximum,
                round(duration_ms, 2),
            )
        )
    return results


def _evaluate_json_rules(
    payload: Any, rules: dict[str, Any], path: str, results: list[AssertionResult]
) -> None:
    if not isinstance(rules, dict):
        results.append(AssertionResult(f"JSON rule at {path}", False, "object", rules))
        return

    for key, rule in rules.items():
        current_path = f"{path}.{key}"
        exists = isinstance(payload, dict) and key in payload
        actual = payload.get(key) if exists else None

        if isinstance(rule, dict) and set(rule) == {"exists"}:
            expected = bool(rule["exists"])
            results.append(
                AssertionResult(
                    f"JSON {current_path} exists", exists == expected, expected, exists
                )
            )
        elif isinstance(rule, dict) and set(rule) == {"contains"}:
            expected = rule["contains"]
            passed = (
                exists and expected in actual
                if isinstance(actual, (str, list, dict))
                else False
            )
            results.append(
                AssertionResult(
                    f"JSON {current_path} contains", passed, expected, actual
                )
            )
        elif isinstance(rule, dict) and set(rule) == {"type"}:
            expected = rule["type"]
            actual_type = type(actual).__name__ if exists else "missing"
            results.append(
                AssertionResult(
                    f"JSON {current_path} type",
                    actual_type == expected,
                    expected,
                    actual_type,
                )
            )
        elif isinstance(rule, dict):
            if not exists:
                results.append(
                    AssertionResult(f"JSON {current_path}", False, rule, None)
                )
            else:
                _evaluate_json_rules(actual, rule, current_path, results)
        else:
            results.append(
                AssertionResult(
                    f"JSON {current_path} equals",
                    exists and actual == rule,
                    rule,
                    actual,
                )
            )
