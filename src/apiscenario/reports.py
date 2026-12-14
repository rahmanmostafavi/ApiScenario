"""JSON and self-contained HTML report exporters."""

import html
import json
from pathlib import Path

from .models import ScenarioResult


def write_json_report(result: ScenarioResult, path: str | Path) -> None:
    Path(path).write_text(
        json.dumps(result.to_dict(), indent=2, ensure_ascii=False), encoding="utf-8"
    )


def write_html_report(result: ScenarioResult, path: str | Path) -> None:
    rows: list[str] = []
    for step in result.steps:
        status = "PASSED" if step.passed else "FAILED"
        assertions = "".join(
            "<li>"
            + html.escape(item.description)
            + ": "
            + ("PASS" if item.passed else "FAIL")
            + " — expected "
            + html.escape(str(item.expected))
            + ", actual "
            + html.escape(str(item.actual))
            + "</li>"
            for item in step.assertions
        )
        error = f"<p>{html.escape(step.error)}</p>" if step.error else ""
        rows.append(
            f"<section><h2>{html.escape(step.name)} — {status}</h2>"
            f"<p>{html.escape(step.method)} {html.escape(step.url)} | "
            f"HTTP {step.status_code} | {step.duration_ms:.2f} ms</p>"
            f"{error}<ul>{assertions}</ul></section>"
        )

    page = f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>ApiScenario report</title>
<style>
body {{
    font: 15px system-ui, sans-serif;
    max-width: 1000px;
    margin: 2rem auto;
    padding: 0 1rem;
    color: #20242a;
}}
section {{
    border: 1px solid #ddd;
    border-radius: 8px;
    padding: 1rem;
    margin: 1rem 0;
}}
</style>
</head>
<body>
<h1>{html.escape(result.scenario_name)}</h1>
<p>Result: {"PASSED" if result.passed else "FAILED"} |
{result.passed_count}/{result.total} steps passed</p>
{''.join(rows)}
</body>
</html>"""
    Path(path).write_text(page, encoding="utf-8")
