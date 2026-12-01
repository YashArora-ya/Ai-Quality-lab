import json

from qualitylab.evaluation import EvaluationRunner, RunHistory


def test_versioned_dataset_has_unique_case_ids():
    dataset = EvaluationRunner.__new__(EvaluationRunner)
    # Use the normal loader without creating the default database.
    from qualitylab.evaluation import DEFAULT_DATASET

    content = json.loads(DEFAULT_DATASET.read_text(encoding="utf-8"))
    case_ids = [case["id"] for case in content["cases"]]
    assert content["dataset_version"] == "1.0.0"
    assert len(case_ids) == len(set(case_ids))


def test_demo_evaluation_executes_and_is_saved(tmp_path):
    history = RunHistory(tmp_path / "runs.db")
    run = EvaluationRunner(history=history).run(mode="demo")

    assert run["check_type"] == "deterministic rules"
    assert run["provider_mode"] == "demo"
    assert run["total_cases"] == 6
    # This is a measured assertion from the current implementation, not a claimed result.
    assert run["passed_cases"] == run["total_cases"]
    assert all(case["checks"] for case in run["cases"])

    saved = history.get(run["run_id"])
    assert saved is not None
    assert saved["passed_cases"] == 6
    assert history.list()[0]["run_id"] == run["run_id"]
