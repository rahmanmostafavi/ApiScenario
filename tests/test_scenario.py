import pytest

from apis_cenario.scenario import ScenarioError, validate_scenario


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
    ],
)
def test_invalid_scenarios_are_rejected(change):
    scenario = valid_scenario()
    scenario.update(change)
    with pytest.raises(ScenarioError):
        validate_scenario(scenario)
