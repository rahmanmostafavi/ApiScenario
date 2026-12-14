import json

from apis_cenario.models import ScenarioResult, StepResult
from apis_cenario.reports import write_html_report, write_json_report


def sample_result():
    return ScenarioResult(
        "report <test>",
        "2026-01-01T00:00:00+00:00",
        "2026-01-01T00:00:01+00:00",
        [StepResult("s1", "<script>", "GET", "https://example.test", 200, 1.2, True)],
    )


def test_json_report_is_written(tmp_path):
    target = tmp_path / "report.json"
    write_json_report(sample_result(), target)
    data = json.loads(target.read_text(encoding="utf-8"))
    assert data["passed"] is True


def test_html_report_escapes_untrusted_text(tmp_path):
    target = tmp_path / "report.html"
    write_html_report(sample_result(), target)
    content = target.read_text(encoding="utf-8")
    assert "&lt;script&gt;" in content
    assert "<script>" not in content
