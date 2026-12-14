"""Variable interpolation and JSON value extraction."""

import os
import re
from typing import Any

_TOKEN = re.compile(r"{{\s*([^{}]+?)\s*}}")


class VariableError(ValueError):
    """Raised when a scenario references an undefined variable."""


def resolve_string(value: str, variables: dict[str, Any]) -> str:
    def replace(match: re.Match[str]) -> str:
        key = match.group(1)
        if key.startswith("env:"):
            env_name = key[4:]
            if env_name not in os.environ:
                raise VariableError(f"Environment variable is not set: {env_name}")
            return os.environ[env_name]
        if key not in variables:
            raise VariableError(f"Undefined scenario variable: {key}")
        resolved = variables[key]
        if isinstance(resolved, (dict, list)):
            raise VariableError(f"Variable '{key}' is not a scalar value.")
        return str(resolved)

    return _TOKEN.sub(replace, value)


def resolve_value(value: Any, variables: dict[str, Any]) -> Any:
    if isinstance(value, str):
        return resolve_string(value, variables)
    if isinstance(value, list):
        return [resolve_value(item, variables) for item in value]
    if isinstance(value, dict):
        return {key: resolve_value(item, variables) for key, item in value.items()}
    return value


def extract_json_path(document: Any, path: str) -> Any:
    """Read a simple JSON path such as '$.data.id' or '$.items.0.name'."""
    if path == "$":
        return document
    if not path.startswith("$."):
        raise VariableError(f"Unsupported JSON path: {path}")
    current = document
    for part in path[2:].split("."):
        if isinstance(current, dict) and part in current:
            current = current[part]
        elif isinstance(current, list) and part.isdigit() and int(part) < len(current):
            current = current[int(part)]
        else:
            raise VariableError(f"JSON path not found: {path}")
    return current
