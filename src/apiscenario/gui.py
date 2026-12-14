"""PySide6 desktop interface for ApiScenario."""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Any

import yaml
from PySide6.QtCore import QThread, Signal
from PySide6.QtWidgets import (
    QApplication,
    QComboBox,
    QFileDialog,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMessageBox,
    QPlainTextEdit,
    QProgressBar,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from .environments import apply_environment_profile, load_environment_profile
from .reports import write_html_report, write_json_report
from .runner import run_scenario
from .scenario import load_scenario


class ScenarioWorker(QThread):
    step_completed = Signal(object)
    completed = Signal(object)
    failed = Signal(str)

    def __init__(
        self,
        scenario_path: str,
        environment: str | None,
        environment_file: str | None,
    ) -> None:
        super().__init__()
        self.scenario_path = scenario_path
        self.environment = environment
        self.environment_file = environment_file

    def run(self) -> None:
        try:
            scenario = load_scenario(self.scenario_path)
            secret_values: list[str] = []
            if self.environment:
                if not self.environment_file:
                    raise ValueError("Select an environment profile file.")
                profile = load_environment_profile(self.environment_file, self.environment)
                scenario, secret_values = apply_environment_profile(scenario, profile)
            elif self.environment_file:
                raise ValueError("Select an environment profile.")
            result = run_scenario(
                scenario,
                secret_values=secret_values,
                progress_callback=self.step_completed.emit,
            )
            self.completed.emit(result)
        except Exception as exc:
            self.failed.emit(f"{type(exc).__name__}: {exc}")


class MainWindow(QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("ApiScenario")
        self.resize(1100, 720)
        self.worker: ScenarioWorker | None = None
        self.result: Any = None
        self.scenario_path = QLineEdit()
        self.scenario_path.setReadOnly(True)
        self.environment_path = QLineEdit()
        self.environment_path.setReadOnly(True)
        self.environment_combo = QComboBox()
        self.environment_combo.addItem("No environment", "")
        self.run_button = QPushButton("Run scenario")
        self.run_button.clicked.connect(self.run_scenario)
        self.steps_table = QTableWidget(0, 5)
        self.steps_table.setHorizontalHeaderLabels(
            ["Step", "Method", "HTTP", "Duration", "Result"]
        )
        self.steps_table.horizontalHeader().setStretchLastSection(True)
        self.output = QPlainTextEdit()
        self.output.setReadOnly(True)
        self.progress = QProgressBar()
        self.progress.setRange(0, 100)
        self.status = QLabel("Select a scenario file to begin.")
        self._build_ui()

    def _build_ui(self) -> None:
        central = QWidget()
        layout = QVBoxLayout(central)
        grid = QGridLayout()
        scenario_button = QPushButton("Browse…")
        scenario_button.clicked.connect(self.choose_scenario)
        env_button = QPushButton("Environment file…")
        env_button.clicked.connect(self.choose_environment_file)
        grid.addWidget(QLabel("Scenario"), 0, 0)
        grid.addWidget(self.scenario_path, 0, 1)
        grid.addWidget(scenario_button, 0, 2)
        grid.addWidget(QLabel("Environment file"), 1, 0)
        grid.addWidget(self.environment_path, 1, 1)
        grid.addWidget(env_button, 1, 2)
        grid.addWidget(QLabel("Profile"), 2, 0)
        grid.addWidget(self.environment_combo, 2, 1)
        layout.addLayout(grid)
        actions = QHBoxLayout()
        actions.addWidget(self.run_button)
        self.json_button = QPushButton("Save JSON report")
        self.html_button = QPushButton("Save HTML report")
        self.json_button.clicked.connect(self.save_json)
        self.html_button.clicked.connect(self.save_html)
        self.json_button.setEnabled(False)
        self.html_button.setEnabled(False)
        actions.addWidget(self.json_button)
        actions.addWidget(self.html_button)
        layout.addLayout(actions)
        layout.addWidget(self.progress)
        layout.addWidget(self.status)
        layout.addWidget(self.steps_table, 3)
        layout.addWidget(QLabel("Execution details"))
        layout.addWidget(self.output, 2)
        self.setCentralWidget(central)

    def choose_scenario(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self, "Select scenario", "", "Scenario files (*.yaml *.yml *.json)"
        )
        if path:
            self.scenario_path.setText(path)

    def choose_environment_file(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self, "Select environment profiles", "", "YAML files (*.yaml *.yml)"
        )
        if not path:
            return
        self.environment_path.setText(path)
        self.environment_combo.clear()
        self.environment_combo.addItem("No environment", "")
        try:
            document = yaml.safe_load(Path(path).read_text(encoding="utf-8"))
            profiles = document.get("environments", {}) if isinstance(document, dict) else {}
            if not isinstance(profiles, dict):
                raise ValueError("The environments section must be an object.")
            for name in profiles:
                self.environment_combo.addItem(str(name), str(name))
        except Exception as exc:
            self.environment_path.clear()
            QMessageBox.critical(self, "Invalid environment file", str(exc))

    def run_scenario(self) -> None:
        scenario_path = self.scenario_path.text().strip()
        if not scenario_path:
            QMessageBox.warning(self, "Scenario required", "Select a scenario file.")
            return
        env_name = self.environment_combo.currentData() or None
        env_path = self.environment_path.text().strip() or None
        if bool(env_name) != bool(env_path):
            QMessageBox.warning(
                self, "Environment configuration", "Select both a profile and its YAML file."
            )
            return
        self.steps_table.setRowCount(0)
        self.output.clear()
        self.result = None
        self.progress.setValue(0)
        self.status.setText("Running…")
        self.run_button.setEnabled(False)
        self.json_button.setEnabled(False)
        self.html_button.setEnabled(False)
        self.worker = ScenarioWorker(scenario_path, env_name, env_path)
        self.worker.step_completed.connect(self.on_step_completed)
        self.worker.completed.connect(self.on_completed)
        self.worker.failed.connect(self.on_failed)
        self.worker.start()

    def on_step_completed(self, step: Any) -> None:
        row = self.steps_table.rowCount()
        self.steps_table.insertRow(row)
        values = [
            step.name,
            step.method,
            str(step.status_code if step.status_code is not None else "ERROR"),
            f"{step.duration_ms:.1f} ms",
            "PASS" if step.passed else "FAIL",
        ]
        for column, value in enumerate(values):
            self.steps_table.setItem(row, column, QTableWidgetItem(value))
        self.progress.setRange(0, 0)
        details = step.error or step.response_excerpt
        self.output.appendPlainText(f"{step.step_id}: {details}" if details else step.step_id)

    def on_completed(self, result: Any) -> None:
        self.result = result
        self.progress.setRange(0, 100)
        self.progress.setValue(100)
        self.status.setText(
            f"{'PASSED' if result.passed else 'FAILED'} — "
            f"{result.passed_count}/{result.total} steps passed"
        )
        self.run_button.setEnabled(True)
        self.json_button.setEnabled(True)
        self.html_button.setEnabled(True)

    def on_failed(self, message: str) -> None:
        self.progress.setRange(0, 100)
        self.progress.setValue(0)
        self.status.setText("Execution could not be completed.")
        self.output.appendPlainText(message)
        self.run_button.setEnabled(True)

    def save_json(self) -> None:
        if self.result is None:
            return
        path, _ = QFileDialog.getSaveFileName(
            self, "Save JSON report", "report.json", "JSON (*.json)"
        )
        if path:
            write_json_report(self.result, path)
            self.status.setText(f"JSON report saved: {path}")

    def save_html(self) -> None:
        if self.result is None:
            return
        path, _ = QFileDialog.getSaveFileName(
            self, "Save HTML report", "report.html", "HTML (*.html)"
        )
        if path:
            write_html_report(self.result, path)
            self.status.setText(f"HTML report saved: {path}")


def main() -> None:
    app = QApplication(sys.argv)
    window = MainWindow()
    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
