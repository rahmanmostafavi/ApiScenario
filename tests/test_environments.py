import pytest

from apiscenario.environments import (
    EnvironmentError,
    apply_environment_profile,
    load_environment_profile,
)


def test_loads_profile_and_resolves_secret_from_process_environment(tmp_path, monkeypatch):
    monkeypatch.setenv("STAGING_TOKEN", "top-secret")
    path = tmp_path / "environments.yaml"
    path.write_text(
        "environments:\n  staging:\n    base_url: https://staging.example.test\n"
        "    variables:\n      region: eu\n    secrets:\n      api_token: STAGING_TOKEN\n",
        encoding="utf-8",
    )
    profile = load_environment_profile(path, "staging")
    scenario, secrets = apply_environment_profile(
        {"base_url": "https://dev.example.test", "variables": {"region": "local", "id": 3}},
        profile,
    )
    assert scenario["base_url"] == "https://staging.example.test"
    assert scenario["variables"] == {"region": "eu", "id": 3, "api_token": "top-secret"}
    assert secrets == ["top-secret"]


def test_missing_secret_fails_without_exposing_a_value(tmp_path, monkeypatch):
    monkeypatch.delenv("MISSING_TOKEN", raising=False)
    path = tmp_path / "environments.yaml"
    path.write_text(
        "environments:\n  test:\n    secrets:\n      token: MISSING_TOKEN\n",
        encoding="utf-8",
    )
    with pytest.raises(EnvironmentError, match="MISSING_TOKEN"):
        load_environment_profile(path, "test")


def test_unknown_profile_fails(tmp_path):
    path = tmp_path / "environments.yaml"
    path.write_text("environments: {}\n", encoding="utf-8")
    with pytest.raises(EnvironmentError, match="not found"):
        load_environment_profile(path, "production")
