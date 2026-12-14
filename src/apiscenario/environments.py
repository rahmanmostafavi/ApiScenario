"""Environment profile loading and safe scenario overrides."""

import os
from pathlib import Path
from typing import Any

import yaml


class EnvironmentError(ValueError):
    """Raised when an environment profile is missing or invalid."""


def load_environment_profile(path: str | Path, name: str) -> dict[str, Any]:
    profile_path = Path(path)
    if not profile_path.is_file():
        raise EnvironmentError(f"Environment file not found: {profile_path}")
    try:
        document = yaml.safe_load(profile_path.read_text(encoding="utf-8"))
    except (OSError, yaml.YAMLError) as exc:
        raise EnvironmentError("Could not read environment file.") from exc
    if not isinstance(document, dict) or not isinstance(document.get("environments"), dict):
        raise EnvironmentError("Environment file must contain an 'environments' object.")
    profiles = document["environments"]
    if name not in profiles:
        raise EnvironmentError(f"Environment profile not found: {name}")
    profile = profiles[name]
    if not isinstance(profile, dict):
        raise EnvironmentError(f"Environment profile '{name}' must be an object.")
    unknown = set(profile) - {"base_url", "variables", "secrets"}
    if unknown:
        raise EnvironmentError(f"Unknown environment options: {', '.join(sorted(unknown))}.")
    base_url = profile.get("base_url")
    if base_url is not None and (
        not isinstance(base_url, str) or not base_url.startswith(("http://", "https://"))
    ):
        raise EnvironmentError("Environment 'base_url' must be an absolute HTTP or HTTPS URL.")
    variables = profile.get("variables", {})
    if not isinstance(variables, dict) or any(
        not isinstance(key, str) or not key for key in variables
    ):
        raise EnvironmentError("Environment 'variables' must be an object with string keys.")
    secret_map = profile.get("secrets", {})
    if not isinstance(secret_map, dict) or any(
        not isinstance(k, str) or not k or not isinstance(v, str) or not v
        for k, v in secret_map.items()
    ):
        raise EnvironmentError("'secrets' must map variable names to environment variable names.")
    resolved = {}
    for variable, env_name in secret_map.items():
        value = os.environ.get(env_name)
        if value is None:
            raise EnvironmentError(f"Required secret environment variable is not set: {env_name}")
        resolved[variable] = value
    return {
        "base_url": base_url,
        "variables": {**variables, **resolved},
        "secret_values": list(resolved.values()),
    }


def apply_environment_profile(
    scenario: dict[str, Any], profile: dict[str, Any]
) -> tuple[dict[str, Any], list[str]]:
    configured = dict(scenario)
    if profile["base_url"] is not None:
        configured["base_url"] = profile["base_url"]
    configured["variables"] = {**scenario.get("variables", {}), **profile["variables"]}
    return configured, profile["secret_values"]
