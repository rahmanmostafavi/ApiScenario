"""Typed runtime models for scenario execution and reporting."""

from dataclasses import asdict, dataclass, field
from typing import Any


@dataclass(slots=True)
class AssertionResult:
    description: str
    passed: bool
    expected: Any = None
    actual: Any = None
    error: str | None = None


@dataclass(slots=True)
class StepResult:
    step_id: str
    name: str
    method: str
    url: str
    status_code: int | None
    duration_ms: float
    passed: bool
    assertions: list[AssertionResult] = field(default_factory=list)
    response_excerpt: str = ""
    error: str | None = None


@dataclass(slots=True)
class ScenarioResult:
    scenario_name: str
    started_at: str
    finished_at: str
    steps: list[StepResult] = field(default_factory=list)

    @property
    def passed(self) -> bool:
        return bool(self.steps) and all(step.passed for step in self.steps)

    @property
    def total(self) -> int:
        return len(self.steps)

    @property
    def passed_count(self) -> int:
        return sum(step.passed for step in self.steps)

    @property
    def failed_count(self) -> int:
        return self.total - self.passed_count

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["passed"] = self.passed
        data["total"] = self.total
        data["passed_count"] = self.passed_count
        data["failed_count"] = self.failed_count
        return data
