import pytest

from apiscenario.scenario import ScenarioError, validate_scenario


def valid_scenario():
    return {
        "name": "sample",
        "base_url": "https://example.com",
        "steps": [{"id": "get-home", "method": "GET", "url": "/"}],
    }


def test_valid_scenario_passes():
    validate_scenario(valid_scenario())


@pytest.mark.parametrize(
    "change",
    [
        {"name": ""},
        {"base_url": "ftp://example.com"},
        {"steps": []},
        {"steps": [{"id": "bad id", "method": "GET", "url": "/"}]},
        {
            "steps": [
                {"id": "same", "method": "GET", "url": "/"},
                {"id": "same", "method": "POST", "url": "/"},
            ]
        },
        {"timeout": 0},
        {"timeout": float("inf")},
        {"follow_redirects": "yes"},
        {"variables": []},
        {"steps": [{"id": "one", "method": "GET", "url": "/", "headers": []}]},
        {"steps": [{"id": "one", "method": "GET", "url": "/", "body_type": "xml"}]},
    ],
)
def test_invalid_scenarios_are_rejected(change):
    scenario = valid_scenario()
    scenario.update(change)
    with pytest.raises(ScenarioError):
        validate_scenario(scenario)


@pytest.mark.parametrize(
    "retry",
    [
        {"attempts": 0},
        {"attempts": 11},
        {"attempts": True},
        {"delay_seconds": -1},
        {"delay_seconds": float("inf")},
        {"statuses": []},
        {"statuses": [99]},
        {"statuses": [200, 200]},
        {"unexpected": True},
    ],
)
def test_invalid_retry_configuration_is_rejected(retry):
    scenario = valid_scenario()
    scenario["steps"][0]["retry"] = retry
    with pytest.raises(ScenarioError):
        validate_scenario(scenario)


def test_valid_retry_configuration_passes():
    scenario = valid_scenario()
    scenario["steps"][0]["retry"] = {
        "attempts": 3,
        "delay_seconds": 0.1,
        "statuses": [429, 503],
    }
    validate_scenario(scenario)


@pytest.mark.parametrize(
    "phase",
    ["setup", "teardown"],
)
def test_valid_lifecycle_steps_are_accepted(phase):
    scenario = valid_scenario()
    scenario[phase] = [{"id": "prepare", "method": "POST", "url": "/resource"}]
    validate_scenario(scenario)


@pytest.mark.parametrize(
    "phase, invalid_steps",
    [
        ("setup", "not-a-list"),
        ("teardown", [{"id": "bad id", "method": "DELETE", "url": "/resource"}]),
        (
            "setup",
            [
                {"id": "duplicate", "method": "POST", "url": "/a"},
                {"id": "duplicate", "method": "POST", "url": "/b"},
            ],
        ),
    ],
)
def test_invalid_lifecycle_steps_are_rejected(phase, invalid_steps):
    scenario = valid_scenario()
    scenario[phase] = invalid_steps
    with pytest.raises(ScenarioError):
        validate_scenario(scenario)
