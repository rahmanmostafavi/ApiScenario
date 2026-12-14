"""Scenario file loading and structural validation."""

import json
import re
from pathlib import Path
from typing import Any

import yaml

_ALLOWED_METHODS = {"GET", "POST", "PUT", "PATCH", "DELETE", "HEAD", "OPTIONS"}
_ID_PATTERN = re.compile(r"^[A-Za-z0-9_.-]+$")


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


def validate_scenario(data: Any) -> None:
    if not isinstance(data, dict):
        raise ScenarioError("Scenario root must be an object.")
    if not isinstance(data.get("name"), str) or not data["name"].strip():
        raise ScenarioError("Scenario requires a non-empty 'name'.")
    if not isinstance(data.get("base_url"), str) or not data["base_url"].startswith(
        ("http://", "https://")
    ):
        raise ScenarioError("'base_url' must be an absolute HTTP or HTTPS URL.")
    steps = data.get("steps")
    if not isinstance(steps, list) or not steps:
        raise ScenarioError("Scenario requires a non-empty 'steps' list.")

    seen_ids: set[str] = set()
    for index, step in enumerate(steps, start=1):
        prefix = f"Step {index}"
        if not isinstance(step, dict):
            raise ScenarioError(f"{prefix} must be an object.")
        step_id = step.get("id")
        if not isinstance(step_id, str) or not _ID_PATTERN.fullmatch(step_id):
            raise ScenarioError(f"{prefix} requires a valid 'id'.")
        if step_id in seen_ids:
            raise ScenarioError(f"Duplicate step id: {step_id}")
        seen_ids.add(step_id)
        method = step.get("method")
        if not isinstance(method, str) or method.upper() not in _ALLOWED_METHODS:
            raise ScenarioError(f"{prefix} has an unsupported HTTP method.")
        if not isinstance(step.get("url"), str) or not step["url"].strip():
            raise ScenarioError(f"{prefix} requires a non-empty 'url'.")
        if "expect" in step and not isinstance(step["expect"], dict):
            raise ScenarioError(f"{prefix} 'expect' must be an object.")
        if "extract" in step and not isinstance(step["extract"], dict):
            raise ScenarioError(f"{prefix} 'extract' must be an object.")
