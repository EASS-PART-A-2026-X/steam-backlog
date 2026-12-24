from evals.run_evals import load_dataset, run_task


def test_offline_eval_suite_passes_all_cases() -> None:
    dataset = load_dataset()
    report = dataset.evaluate_sync(run_task)
    assert len(report.cases) == 8
    for case in report.cases:
        for name, result in case.assertions.items():
            assert result.value is True, f"{case.name} failed {name}"
