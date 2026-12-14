"""Sequential HTTP scenario runner."""

import time
from datetime import UTC, datetime
from typing import Any
from urllib.parse import urljoin

import httpx

from .assertions import evaluate_assertions
from .models import AssertionResult, ScenarioResult, StepResult
from .variables import VariableError, extract_json_path, resolve_value

_DEFAULT_RETRY_STATUSES = {429, 500, 502, 503, 504}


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


def run_scenario(
    scenario: dict[str, Any], *, client: httpx.Client | None = None
) -> ScenarioResult:
    started = datetime.now(UTC).isoformat()
    result = ScenarioResult(scenario["name"], started, started)
    variables = dict(scenario.get("variables", {}))
    owns_client = client is None
    http = client or httpx.Client(
        timeout=float(scenario.get("timeout", 15)),
        follow_redirects=bool(scenario.get("follow_redirects", True)),
    )
    try:
        for step in scenario["steps"]:
            step_id = step["id"]
            method = step["method"].upper()
            name = step.get("name", step_id)
            started_step = time.perf_counter()
            try:
                request_url = resolve_value(step["url"], variables)
                url = urljoin(
                    scenario["base_url"].rstrip("/") + "/", request_url.lstrip("/")
                )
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

                response = _request_with_retry(
                    http, method, url, kwargs, step.get("retry", {})
                )
                duration_ms = (time.perf_counter() - started_step) * 1000
                assertions = evaluate_assertions(
                    response, step.get("expect", {}), duration_ms
                )
                step_passed = all(item.passed for item in assertions)

                if "extract" in step:
                    try:
                        payload = response.json()
                        for variable_name, json_path in step["extract"].items():
                            variables[variable_name] = extract_json_path(payload, json_path)
                    except (ValueError, VariableError) as exc:
                        assertions.append(_failed_extraction(str(exc)))
                        step_passed = False

                excerpt = response.text[:1000]
                result.steps.append(
                    StepResult(
                        step_id,
                        name,
                        method,
                        str(response.request.url),
                        response.status_code,
                        duration_ms,
                        step_passed,
                        assertions,
                        excerpt,
                    )
                )
            except (httpx.HTTPError, VariableError, ValueError, TypeError) as exc:
                duration_ms = (time.perf_counter() - started_step) * 1000
                result.steps.append(
                    StepResult(
                        step_id,
                        name,
                        method,
                        str(step.get("url", "")),
                        None,
                        duration_ms,
                        False,
                        error=f"{type(exc).__name__}: {exc}",
                    )
                )
    finally:
        if owns_client:
            http.close()

    result.finished_at = datetime.now(UTC).isoformat()
    return result


def _failed_extraction(message: str) -> AssertionResult:
    return AssertionResult("Response extraction", False, "valid extraction", message, message)
