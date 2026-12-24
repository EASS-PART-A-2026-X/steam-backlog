from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml
from fastapi.testclient import TestClient
from pydantic_evals import Case, Dataset
from pydantic_evals.evaluators import Evaluator, EvaluatorContext

from app.main import app

CASES_PATH = Path(__file__).parent / "cases.yaml"
_client = TestClient(app)


@dataclass
class TitleInBacklog(Evaluator[dict[str, Any], dict[str, Any], dict[str, str]]):
    def evaluate(
        self, ctx: EvaluatorContext[dict[str, Any], dict[str, Any], dict[str, str]]
    ) -> bool:
        allowed = {g["title"] for g in ctx.inputs["games"]}
        return ctx.output["recommended_title"] in allowed


@dataclass
class ValidSessionCategory(Evaluator[dict[str, Any], dict[str, Any], dict[str, str]]):
    def evaluate(
        self, ctx: EvaluatorContext[dict[str, Any], dict[str, Any], dict[str, str]]
    ) -> bool:
        assert ctx.expected_output is not None
        return (
            ctx.output["session_category"] == ctx.expected_output["expected_category"]
        )


@dataclass
class ExpectedTopPick(Evaluator[dict[str, Any], dict[str, Any], dict[str, str]]):
    def evaluate(
        self, ctx: EvaluatorContext[dict[str, Any], dict[str, Any], dict[str, str]]
    ) -> bool:
        assert ctx.expected_output is not None
        return ctx.output["recommended_title"] == ctx.expected_output["expected_title"]


@dataclass
class ConfidenceInRange(Evaluator[dict[str, Any], dict[str, Any], dict[str, str]]):
    def evaluate(
        self, ctx: EvaluatorContext[dict[str, Any], dict[str, Any], dict[str, str]]
    ) -> bool:
        return 0.0 <= float(ctx.output["confidence"]) <= 1.0


def run_task(inputs: dict[str, Any]) -> dict[str, Any]:
    resp = _client.post("/recommend", json=inputs)
    resp.raise_for_status()
    return resp.json()


def load_dataset() -> Dataset[dict[str, Any], dict[str, Any], dict[str, str]]:
    raw = yaml.safe_load(CASES_PATH.read_text(encoding="utf-8"))
    cases = [
        Case(
            name=item["name"],
            inputs=item["inputs"],
            expected_output={
                "expected_title": item["expected_title"],
                "expected_category": item["expected_category"],
            },
            metadata=item.get("metadata", {}),
        )
        for item in raw["cases"]
    ]
    return Dataset(
        name="steam_backlog_evals",
        cases=cases,
        evaluators=[
            TitleInBacklog(),
            ValidSessionCategory(),
            ExpectedTopPick(),
            ConfidenceInRange(),
        ],
    )


def main() -> None:
    dataset = load_dataset()
    report = dataset.evaluate_sync(run_task)
    report.print(include_input=False, include_output=False)


if __name__ == "__main__":
    main()
