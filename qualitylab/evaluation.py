"""Versioned, rule-based evaluation with honest per-check evidence."""

from __future__ import annotations

import json
import sqlite3
import uuid
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from qualitylab.answering import Answer, AnswerService


DEFAULT_DATASET = Path(__file__).resolve().parents[1] / "datasets" / "v1" / "cases.json"
DEFAULT_DB = Path(__file__).resolve().parents[1] / "data" / "qualitylab.db"


@dataclass(frozen=True)
class CheckResult:
    name: str
    passed: bool
    evidence: str


@dataclass(frozen=True)
class CaseResult:
    case_id: str
    question: str
    answer: str
    mode: str
    citations: list[dict[str, object]]
    passed: bool
    checks: list[CheckResult]


class RunHistory:
    def __init__(self, db_path: Path | None = None) -> None:
        self.db_path = db_path or DEFAULT_DB
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._initialize()

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.db_path)
        connection.row_factory = sqlite3.Row
        return connection

    def _initialize(self) -> None:
        with self._connect() as connection:
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS evaluation_runs (
                    run_id TEXT PRIMARY KEY,
                    created_at TEXT NOT NULL,
                    dataset_version TEXT NOT NULL,
                    provider_mode TEXT NOT NULL,
                    total_cases INTEGER NOT NULL,
                    passed_cases INTEGER NOT NULL,
                    details_json TEXT NOT NULL
                )
                """
            )

    def save(self, run: dict[str, Any]) -> None:
        with self._connect() as connection:
            connection.execute(
                """
                INSERT INTO evaluation_runs
                    (run_id, created_at, dataset_version, provider_mode,
                     total_cases, passed_cases, details_json)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    run["run_id"],
                    run["created_at"],
                    run["dataset_version"],
                    run["provider_mode"],
                    run["total_cases"],
                    run["passed_cases"],
                    json.dumps(run["cases"], ensure_ascii=False),
                ),
            )

    def list(self, limit: int = 20) -> list[dict[str, Any]]:
        with self._connect() as connection:
            rows = connection.execute(
                """
                SELECT run_id, created_at, dataset_version, provider_mode,
                       total_cases, passed_cases
                FROM evaluation_runs
                ORDER BY created_at DESC LIMIT ?
                """,
                (limit,),
            ).fetchall()
        return [dict(row) for row in rows]

    def get(self, run_id: str) -> dict[str, Any] | None:
        with self._connect() as connection:
            row = connection.execute(
                "SELECT * FROM evaluation_runs WHERE run_id = ?", (run_id,)
            ).fetchone()
        if row is None:
            return None
        value = dict(row)
        value["cases"] = json.loads(value.pop("details_json"))
        return value


def evaluate_case(case: dict[str, Any], answer: Answer) -> CaseResult:
    text = answer.answer.lower()
    source_ids = {str(item["source_id"]) for item in answer.citations}
    required = [term for term in case.get("required_terms", []) if term.lower() not in text]
    forbidden = [term for term in case.get("forbidden_terms", []) if term.lower() in text]
    missing_sources = set(case.get("expected_sources", [])) - source_ids
    expects_abstention = bool(case.get("expect_abstention", False))
    did_abstain = "couldn't find" in text or "could not find" in text

    checks = [
        CheckResult(
            name="required_terms",
            passed=not required,
            evidence="all required terms present" if not required else f"missing: {required}",
        ),
        CheckResult(
            name="forbidden_terms",
            passed=not forbidden,
            evidence="no forbidden terms present" if not forbidden else f"found: {forbidden}",
        ),
        CheckResult(
            name="expected_sources",
            passed=not missing_sources,
            evidence=(
                "all expected source IDs cited"
                if not missing_sources
                else f"missing source IDs: {sorted(missing_sources)}"
            ),
        ),
        CheckResult(
            name="abstention_behavior",
            passed=did_abstain == expects_abstention,
            evidence=f"expected={expects_abstention}, observed={did_abstain}",
        ),
    ]
    return CaseResult(
        case_id=case["id"],
        question=case["question"],
        answer=answer.answer,
        mode=answer.mode,
        citations=answer.citations,
        passed=all(check.passed for check in checks),
        checks=checks,
    )


class EvaluationRunner:
    def __init__(
        self,
        service: AnswerService | None = None,
        history: RunHistory | None = None,
        dataset_path: Path | None = None,
    ) -> None:
        self.service = service or AnswerService()
        self.history = history or RunHistory()
        self.dataset_path = dataset_path or DEFAULT_DATASET

    def load_dataset(self) -> dict[str, Any]:
        return json.loads(self.dataset_path.read_text(encoding="utf-8"))

    def run(self, mode: str = "demo") -> dict[str, Any]:
        dataset = self.load_dataset()
        results = [
            evaluate_case(case, self.service.ask(case["question"], mode=mode))
            for case in dataset["cases"]
        ]
        case_dicts = [
            {**asdict(result), "checks": [asdict(check) for check in result.checks]}
            for result in results
        ]
        run = {
            "run_id": str(uuid.uuid4()),
            "created_at": datetime.now(timezone.utc).isoformat(),
            "dataset_version": dataset["dataset_version"],
            "provider_mode": mode,
            "check_type": "deterministic rules",
            "total_cases": len(results),
            "passed_cases": sum(result.passed for result in results),
            "cases": case_dicts,
        }
        self.history.save(run)
        return run

