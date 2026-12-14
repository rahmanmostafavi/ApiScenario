import os
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication

from apiscenario import gui
from apiscenario.models import ScenarioResult, StepResult


def _result(passed: bool = True) -> ScenarioResult:
    return ScenarioResult(
        scenario_name="GUI test",
        started_at="2026-01-01T00:00:00Z",
        finished_at="2026-01-01T00:00:01Z",
        steps=[
            StepResult(
                step_id="test.health",
                name="Health check",
                method="GET",
                url="https://api.example.test/health",
                status_code=200,
                duration_ms=10.0,
                passed=passed,
                response_excerpt='{"status": "ok"}',
            )
        ],
    )


def test_app(qapp):
    return qapp


import pytest


@pytest.fixture
def qapp():
    return QApplication.instance() or QApplication([])


@pytest.fixture
def window(qapp):
    instance = gui.MainWindow()
    yield instance
    instance.close()


def test_main_window_initial_state(window):
    assert window.windowTitle() == "ApiScenario"
    assert window.run_button.isEnabled()
    assert not window.json_button.isEnabled()
    assert not window.html_button.isEnabled()
    assert window.steps_table.rowCount() == 0
    assert window.environment_combo.currentData() == ""


def test_on_step_completed_adds_row_and_execution_details(window):
    step = _result().steps[0]

    window.on_step_completed(step)

    assert window.steps_table.rowCount() == 1
    assert window.steps_table.item(0, 0).text() == "Health check"
    assert window.steps_table.item(0, 1).text() == "GET"
    assert window.steps_table.item(0, 2).text() == "200"
    assert window.steps_table.item(0, 4).text() == "PASS"
    assert "test.health" in window.output.toPlainText()


def test_on_completed_updates_status_and_enables_report_buttons(window):
    window.on_completed(_result())

    assert window.status.text() == "PASSED — 1/1 steps passed"
    assert window.progress.value() == 100
    assert window.run_button.isEnabled()
    assert window.json_button.isEnabled()
    assert window.html_button.isEnabled()


def test_on_failed_restores_run_button_and_displays_error(window):
    window.run_button.setEnabled(False)

    window.on_failed("ScenarioError: Invalid scenario")

    assert window.status.text() == "Execution could not be completed."
    assert "ScenarioError: Invalid scenario" in window.output.toPlainText()
    assert window.run_button.isEnabled()
    assert window.progress.value() == 0


def test_save_json_report_writes_result(window, tmp_path, monkeypatch):
    window.result = _result()
    report_path = tmp_path / "gui-report.json"
    monkeypatch.setattr(
        gui.QFileDialog,
        "getSaveFileName",
        lambda *args, **kwargs: (str(report_path), "JSON (*.json)"),
    )

    window.save_json()

    assert report_path.is_file()
    assert '"scenario_name": "GUI test"' in report_path.read_text(encoding="utf-8")
    assert "JSON report saved" in window.status.text()


def test_save_html_report_writes_result(window, tmp_path, monkeypatch):
    window.result = _result()
    report_path = tmp_path / "gui-report.html"
    monkeypatch.setattr(
        gui.QFileDialog,
        "getSaveFileName",
        lambda *args, **kwargs: (str(report_path), "HTML (*.html)"),
    )

    window.save_html()

    assert report_path.is_file()
    assert "GUI test" in report_path.read_text(encoding="utf-8")
    assert "HTML report saved" in window.status.text()


def test_worker_emits_progress_and_completed_signals(monkeypatch):
    step = _result().steps[0]
    expected_result = _result()
    monkeypatch.setattr(gui, "load_scenario", lambda path: {"name": "GUI test"})
    
    def fake_run_scenario(scenario, secret_values, progress_callback):
        progress_callback(step)
        return expected_result

    monkeypatch.setattr(gui, "run_scenario", fake_run_scenario)
    worker = gui.ScenarioWorker("scenario.yaml", None, None)
    observed_steps = []
    completed_results = []
    failures = []
    worker.step_completed.connect(observed_steps.append)
    worker.completed.connect(completed_results.append)
    worker.failed.connect(failures.append)

    worker.run()

    assert observed_steps == [step]
    assert completed_results == [expected_result]
    assert failures == []


def test_worker_emits_failure_when_scenario_loading_fails(monkeypatch):
    def fail_loading(path):
        raise ValueError("Invalid scenario file")

    monkeypatch.setattr(gui, "load_scenario", fail_loading)
    worker = gui.ScenarioWorker("missing.yaml", None, None)
    failures = []
    worker.failed.connect(failures.append)

    worker.run()

    assert failures == ["ValueError: Invalid scenario file"]
