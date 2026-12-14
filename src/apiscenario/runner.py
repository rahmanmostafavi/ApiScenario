"""Sequential HTTP scenario runner with lifecycle hooks."""

import os
import re
import time
from collections.abc import Callable
from datetime import UTC, datetime
from typing import Any
from urllib.parse import urljoin

import httpx

from .assertions import evaluate_assertions
from .models import AssertionResult, ScenarioResult, StepResult
from .variables import VariableError, extract_json_path, resolve_value

_DEFAULT_RETRY_STATUSES = {429, 500, 502, 503, 504}
_ENV_TOKEN = re.compile(r"{{\s*env:([A-Za-z_][A-Za-z0-9_]*)\s*}}")


def _redact(value: Any, secrets: list[str]) -> Any:
    if isinstance(value, str):
        for secret in secrets:
            if secret:
                value = value.replace(secret, "[REDACTED]")
        return value
    if isinstance(value, list):
        return [_redact(item, secrets) for item in value]
    if isinstance(value, dict):
        return {key: _redact(item, secrets) for key, item in value.items()}
    return value


def _request_with_retry(
    client: httpx.Client, method: str, url: str, kwargs: dict[str, Any], retry: dict[str, Any]
) -> httpx.Response:
    attempts = int(retry.get("attempts", 1))
    delay = float(retry.get("delay_seconds", 0))
    statuses = set(retry.get("statuses", _DEFAULT_RETRY_STATUSES))
    for attempt in range(attempts):
        try:
            response = client.request(method, url, **kwargs)
            if response.status_code not in statuses or attempt == attempts - 1:
                return response
            response.close()
        except httpx.TransportError:
            if attempt == attempts - 1:
                raise
        if delay:
            time.sleep(min(delay * (2**attempt), 30))
    raise RuntimeError("Retry loop ended without a response.")


def _environment_secrets(value: Any) -> list[str]:
    found: set[str] = set()
    if isinstance(value, str):
        for match in _ENV_TOKEN.finditer(value):
            secret = os.environ.get(match.group(1))
            if secret:
                found.add(secret)
    elif isinstance(value, list):
        for item in value:
            found.update(_environment_secrets(item))
    elif isinstance(value, dict):
        for item in value.values():
            found.update(_environment_secrets(item))
    return list(found)


def _failed_extraction(message: str) -> AssertionResult:
    return AssertionResult("Response extraction", False, "valid extraction", message, message)


def _execute_step(
    client: httpx.Client,
    scenario: dict[str, Any],
    step: dict[str, Any],
    variables: dict[str, Any],
    secrets: list[str],
    phase: str,
) -> StepResult:
    step_id = step["id"]
    method = step["method"].upper()
    name = step.get("name", step_id)
    started_step = time.perf_counter()
    try:
        request_url = resolve_value(step["url"], variables)
        url = urljoin(scenario["base_url"].rstrip("/") + "/", request_url.lstrip("/"))
        kwargs = {
            "headers": resolve_value(step.get("headers", {}), variables),
            "params": resolve_value(step.get("query", {}), variables),
            "timeout": float(step.get("timeout", scenario.get("timeout", 15))),
        }
        if "body" in step:
            body = resolve_value(step["body"], variables)
            if step.get("body_type", "json") == "json":
                kwargs["json"] = body
            else:
                kwargs["content"] = body
        response = _request_with_retry(client, method, url, kwargs, step.get("retry", {}))
        duration_ms = (time.perf_counter() - started_step) * 1000
        assertions = evaluate_assertions(response, step.get("expect", {}), duration_ms)
        step_passed = all(item.passed for item in assertions)
        if "extract" in step:
            try:
                payload = response.json()
                for variable_name, json_path in step["extract"].items():
                    variables[variable_name] = extract_json_path(payload, json_path)
            except (ValueError, VariableError) as exc:
                assertions.append(_failed_extraction(str(exc)))
                step_passed = False
        excerpt = _redact(response.text[:1000], secrets)
        for assertion in assertions:
            assertion.expected = _redact(assertion.expected, secrets)
            assertion.actual = _redact(assertion.actual, secrets)
            assertion.error = _redact(assertion.error, secrets)
        return StepResult(
            f"{phase}.{step_id}",
            f"[{phase.upper()}] {name}",
            method,
            _redact(str(response.request.url), secrets),
            response.status_code,
            duration_ms,
            step_passed,
            assertions,
            excerpt,
        )
    except (httpx.HTTPError, VariableError, ValueError, TypeError) as exc:
        duration_ms = (time.perf_counter() - started_step) * 1000
        return StepResult(
            f"{phase}.{step_id}",
            f"[{phase.upper()}] {name}",
            method,
            _redact(str(step.get("url", "")), secrets),
            None,
            duration_ms,
            False,
            error=_redact(f"{type(exc).__name__}: {exc}", secrets),
        )


def run_scenario(
    scenario: dict[str, Any],
    *,
    client: httpx.Client | None = None,
    secret_values: list[str] | None = None,
    progress_callback: Callable[[StepResult], None] | None = None,
) -> ScenarioResult:
    started = datetime.now(UTC).isoformat()
    result = ScenarioResult(scenario["name"], started, started)
    variables = dict(scenario.get("variables", {}))
    secrets = [value for value in (secret_values or []) if value]
    secrets.extend(value for value in _environment_secrets(scenario) if value not in secrets)
    owns_client = client is None
    http = client or httpx.Client(
        timeout=float(scenario.get("timeout", 15)),
        follow_redirects=bool(scenario.get("follow_redirects", True)),
    )
    try:
        setup_passed = True
        for step in scenario.get("setup", []):
            step_result = _execute_step(http, scenario, step, variables, secrets, "setup")
            result.steps.append(step_result)
            if progress_callback is not None:
                progress_callback(step_result)
            if not step_result.passed:
                setup_passed = False
                break

        if setup_passed:
            for step in scenario["steps"]:
                step_result = _execute_step(http, scenario, step, variables, secrets, "test")
                result.steps.append(step_result)
                if progress_callback is not None:
                    progress_callback(step_result)

        for step in scenario.get("teardown", []):
            step_result = _execute_step(http, scenario, step, variables, secrets, "teardown")
            result.steps.append(step_result)
            if progress_callback is not None:
                progress_callback(step_result)
    finally:
        if owns_client:
            http.close()
    result.finished_at = datetime.now(UTC).isoformat()
    return result
