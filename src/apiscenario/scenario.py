"""Scenario file loading and structural validation."""

import json
import math
import re
from pathlib import Path
from typing import Any

import yaml

_ALLOWED_METHODS = {"GET", "POST", "PUT", "PATCH", "DELETE", "HEAD", "OPTIONS"}
_ALLOWED_BODY_TYPES = {"json", "content"}
_ID_PATTERN = re.compile(r"^[A-Za-z0-9_.-]+$")
_DEFAULT_RETRY_STATUSES = {429, 500, 502, 503, 504}


class ScenarioError(ValueError):
    """Raised when a scenario file cannot be loaded or validated."""


def load_scenario(path: str | Path) -> dict[str, Any]:
    file_path = Path(path)
    if not file_path.is_file():
        raise ScenarioError(f"Scenario file not found: {file_path}")
    try:
        raw = file_path.read_text(encoding="utf-8")
        if file_path.suffix.lower() == ".json":
            data = json.loads(raw)
        elif file_path.suffix.lower() in {".yaml", ".yml"}:
            data = yaml.safe_load(raw)
        else:
            raise ScenarioError("Scenario extension must be .yaml, .yml, or .json.")
    except (OSError, json.JSONDecodeError, yaml.YAMLError) as exc:
        raise ScenarioError(f"Could not read scenario: {exc}") from exc
    validate_scenario(data)
    return data


def _positive_number(value: Any, label: str) -> None:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ScenarioError(f"{label} must be a positive number.")
    if not math.isfinite(value) or value <= 0:
        raise ScenarioError(f"{label} must be a positive finite number.")


def _validate_retry(retry: Any, prefix: str) -> None:
    if not isinstance(retry, dict):
        raise ScenarioError(f"{prefix} 'retry' must be an object.")
    unknown = set(retry) - {"attempts", "delay_seconds", "statuses"}
    if unknown:
        raise ScenarioError(f"{prefix} 'retry' has unknown options: {', '.join(sorted(unknown))}.")
    attempts = retry.get("attempts", 1)
    if isinstance(attempts, bool) or not isinstance(attempts, int) or not 1 <= attempts <= 10:
        raise ScenarioError(f"{prefix} retry attempts must be an integer from 1 to 10.")
    delay = retry.get("delay_seconds", 0)
    if isinstance(delay, bool) or not isinstance(delay, (int, float)):
        raise ScenarioError(f"{prefix} retry delay_seconds must be a non-negative number.")
    if not math.isfinite(delay) or not 0 <= delay <= 60:
        raise ScenarioError(f"{prefix} retry delay_seconds must be between 0 and 60.")
    statuses = retry.get("statuses", sorted(_DEFAULT_RETRY_STATUSES))
    if not isinstance(statuses, list) or not statuses:
        raise ScenarioError(f"{prefix} retry statuses must be a non-empty list.")
    if any(
        isinstance(status, bool) or not isinstance(status, int) or not 100 <= status <= 599
        for status in statuses
    ):
        raise ScenarioError(f"{prefix} retry statuses must contain HTTP status codes.")
    if len(statuses) != len(set(statuses)):
        raise ScenarioError(f"{prefix} retry statuses must not contain duplicates.")


def _validate_step_list(steps: Any, label: str, *, required: bool = False) -> None:
    if not isinstance(steps, list) or (required and not steps):
        requirement = "a non-empty list" if required else "a list"
        raise ScenarioError(f"'{label}' must be {requirement}.")
    seen_ids: set[str] = set()
    for index, step in enumerate(steps, start=1):
        prefix = f"{label.capitalize()} step {index}"
        if not isinstance(step, dict):
            raise ScenarioError(f"{prefix} must be an object.")
        step_id = step.get("id")
        if not isinstance(step_id, str) or not _ID_PATTERN.fullmatch(step_id):
            raise ScenarioError(f"{prefix} requires a valid 'id'.")
        if step_id in seen_ids:
            raise ScenarioError(f"Duplicate {label} step id: {step_id}")
        seen_ids.add(step_id)
        method = step.get("method")
        if not isinstance(method, str) or method.upper() not in _ALLOWED_METHODS:
            raise ScenarioError(f"{prefix} has an unsupported HTTP method.")
        if not isinstance(step.get("url"), str) or not step["url"].strip():
            raise ScenarioError(f"{prefix} requires a non-empty 'url'.")
        if "name" in step and (not isinstance(step["name"], str) or not step["name"].strip()):
            raise ScenarioError(f"{prefix} 'name' must be a non-empty string.")
        for field in ("headers", "query", "expect", "extract"):
            if field in step and not isinstance(step[field], dict):
                raise ScenarioError(f"{prefix} '{field}' must be an object.")
        if "timeout" in step:
            _positive_number(step["timeout"], f"{prefix} timeout")
        if "body_type" in step and step["body_type"] not in _ALLOWED_BODY_TYPES:
            raise ScenarioError(f"{prefix} 'body_type' must be 'json' or 'content'.")
        if "retry" in step:
            _validate_retry(step["retry"], prefix)


def validate_scenario(data: Any) -> None:
    if not isinstance(data, dict):
        raise ScenarioError("Scenario root must be an object.")
    if not isinstance(data.get("name"), str) or not data["name"].strip():
        raise ScenarioError("Scenario requires a non-empty 'name'.")
    base_url = data.get("base_url")
    if not isinstance(base_url, str) or not base_url.startswith(("http://", "https://")):
        raise ScenarioError("'base_url' must be an absolute HTTP or HTTPS URL.")
    _validate_step_list(data.get("steps"), "steps", required=True)
    for phase in ("setup", "teardown"):
        if phase in data:
            _validate_step_list(data[phase], phase)
    if "timeout" in data:
        _positive_number(data["timeout"], "Scenario timeout")
    if "follow_redirects" in data and not isinstance(data["follow_redirects"], bool):
        raise ScenarioError("'follow_redirects' must be a boolean.")
    if "variables" in data and not isinstance(data["variables"], dict):
        raise ScenarioError("'variables' must be an object.")
