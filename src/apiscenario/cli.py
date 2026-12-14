"""Command-line interface."""

from pathlib import Path

import typer
from rich.console import Console
from rich.table import Table

from . import __version__
from .environments import EnvironmentError, apply_environment_profile, load_environment_profile
from .reports import write_html_report, write_json_report
from .runner import run_scenario
from .scenario import ScenarioError, load_scenario

app = typer.Typer(help="Scenario-driven API testing and automation.")
console = Console()
JSON_REPORT_OPTION = typer.Option(None, "--json", help="Write a JSON report.")
HTML_REPORT_OPTION = typer.Option(None, "--html", help="Write an HTML report.")
ENVIRONMENT_OPTION = typer.Option(None, "--env", help="Environment profile name.")
ENVIRONMENT_FILE_OPTION = typer.Option(
    None, "--env-file", help="YAML file containing environment profiles."
)


@app.command()
def version() -> None:
    """Show the installed version."""
    console.print(f"ApiScenario {__version__}")


@app.command()
def validate(scenario_file: Path) -> None:
    """Validate a YAML or JSON scenario without sending requests."""
    try:
        scenario = load_scenario(scenario_file)
    except ScenarioError as exc:
        console.print(f"[red]Invalid scenario:[/red] {exc}")
        raise typer.Exit(2) from exc
    console.print(f"[green]Valid:[/green] {scenario['name']} ({len(scenario['steps'])} steps)")


@app.command()
def run(
    scenario_file: Path,
    json_report: Path | None = JSON_REPORT_OPTION,
    html_report: Path | None = HTML_REPORT_OPTION,
    environment: str | None = ENVIRONMENT_OPTION,
    environment_file: Path | None = ENVIRONMENT_FILE_OPTION,
) -> None:
    """Execute a scenario and optionally export reports."""
    try:
        scenario = load_scenario(scenario_file)
        secret_values: list[str] = []
        if environment and not environment_file:
            raise EnvironmentError("--env-file is required when --env is used.")
        if environment_file and not environment:
            raise EnvironmentError("--env is required when --env-file is used.")
        if environment:
            profile = load_environment_profile(environment_file, environment)
            scenario, secret_values = apply_environment_profile(scenario, profile)
        result = run_scenario(scenario, secret_values=secret_values)
    except (ScenarioError, EnvironmentError) as exc:
        console.print(f"[red]Scenario error:[/red] {exc}")
        raise typer.Exit(2) from exc
    table = Table(title=result.scenario_name)
    table.add_column("Step")
    table.add_column("Method")
    table.add_column("Status")
    table.add_column("Duration", justify="right")
    for step in result.steps:
        table.add_row(
            step.name,
            step.method,
            "[green]PASS[/green]" if step.passed else "[red]FAIL[/red]",
            f"{step.duration_ms:.2f} ms",
        )
    console.print(table)
    console.print(f"Passed: {result.passed_count} | Failed: {result.failed_count}")
    if json_report:
        write_json_report(result, json_report)
        console.print(f"JSON report: {json_report}")
    if html_report:
        write_html_report(result, html_report)
        console.print(f"HTML report: {html_report}")
    if not result.passed:
        raise typer.Exit(1)


if __name__ == "__main__":
    app()
