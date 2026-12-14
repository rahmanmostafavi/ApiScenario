from pathlib import Path

from typer.testing import CliRunner

from apiscenario import cli
from apiscenario.models import ScenarioResult, StepResult

runner = CliRunner()

VALID_SCENARIO = """name: CLI smoke test
base_url: https://api.example.test
steps:
  - id: health
    method: GET
    url: /health
    expect:
      status: 200
"""


def _write_scenario(tmp_path: Path, content: str = VALID_SCENARIO) -> Path:
    path = tmp_path / "scenario.yaml"
    path.write_text(content, encoding="utf-8")
    return path


def _successful_result() -> ScenarioResult:
    return ScenarioResult(
        scenario_name="CLI smoke test",
        started_at="2026-01-01T00:00:00Z",
        finished_at="2026-01-01T00:00:01Z",
        steps=[
            StepResult(
                step_id="test.health",
                name="Health check",
                method="GET",
                url="https://api.example.test/health",
                status_code=200,
                duration_ms=12.5,
                passed=True,
            )
        ],
    )


def test_version_command_displays_package_version():
    result = runner.invoke(cli.app, ["version"])

    assert result.exit_code == 0
    assert "ApiScenario" in result.stdout


def test_validate_command_accepts_valid_scenario(tmp_path):
    scenario_path = _write_scenario(tmp_path)

    result = runner.invoke(cli.app, ["validate", str(scenario_path)])

    assert result.exit_code == 0
    assert "Valid:" in result.stdout
    assert "CLI smoke test" in result.stdout


def test_validate_command_returns_exit_code_two_for_invalid_scenario(tmp_path):
    scenario_path = _write_scenario(tmp_path, "name: invalid\nsteps: []\n")

    result = runner.invoke(cli.app, ["validate", str(scenario_path)])

    assert result.exit_code == 2
    assert "Invalid scenario:" in result.stdout


def test_run_command_writes_json_and_html_reports(tmp_path, monkeypatch):
    scenario_path = _write_scenario(tmp_path)
    json_path = tmp_path / "report.json"
    html_path = tmp_path / "report.html"
    monkeypatch.setattr(cli, "run_scenario", lambda scenario, secret_values: _successful_result())

    result = runner.invoke(
        cli.app,
        [
            "run",
            str(scenario_path),
            "--json",
            str(json_path),
            "--html",
            str(html_path),
        ],
    )

    assert result.exit_code == 0
    assert "Passed: 1 | Failed: 0" in result.stdout
    assert json_path.is_file()
    assert html_path.is_file()
    assert '"passed": true' in json_path.read_text(encoding="utf-8")
    assert "CLI smoke test" in html_path.read_text(encoding="utf-8")


def test_run_command_returns_exit_code_one_when_a_step_fails(tmp_path, monkeypatch):
    scenario_path = _write_scenario(tmp_path)
    failed_result = _successful_result()
    failed_result.steps[0].passed = False
    monkeypatch.setattr(cli, "run_scenario", lambda scenario, secret_values: failed_result)

    result = runner.invoke(cli.app, ["run", str(scenario_path)])

    assert result.exit_code == 1
    assert "Passed: 0 | Failed: 1" in result.stdout


def test_run_command_requires_environment_file_when_profile_is_selected(tmp_path, monkeypatch):
    scenario_path = _write_scenario(tmp_path)
    run_called = False

    def unexpected_run(*args, **kwargs):
        nonlocal run_called
        run_called = True
        raise AssertionError("Runner must not execute when environment arguments are incomplete.")

    monkeypatch.setattr(cli, "run_scenario", unexpected_run)

    result = runner.invoke(cli.app, ["run", str(scenario_path), "--env", "staging"])

    assert result.exit_code == 2
    assert "--env-file is required" in result.stdout
    assert not run_called


def test_run_command_rejects_environment_file_without_profile(tmp_path):
    scenario_path = _write_scenario(tmp_path)
    environment_path = tmp_path / "environments.yaml"
    environment_path.write_text("staging: {}\n", encoding="utf-8")

    result = runner.invoke(
        cli.app,
        ["run", str(scenario_path), "--env-file", str(environment_path)],
    )

    assert result.exit_code == 2
    assert "--env is required" in result.stdout
