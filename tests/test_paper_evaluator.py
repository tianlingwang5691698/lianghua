from app.services.paper_evaluator import evaluate_paper_run


def test_paper_run_passes_with_non_negative_return_and_no_rejections() -> None:
    assert evaluate_paper_run(0.01, 0) == ("pass", "return_threshold_and_rejection_limit_met")


def test_paper_run_fails_with_rejections() -> None:
    assert evaluate_paper_run(0.01, 1) == ("fail", "rejected_orders")


def test_paper_run_fails_with_negative_return() -> None:
    assert evaluate_paper_run(-0.01, 0) == ("fail", "negative_return")


def test_paper_run_uses_configurable_thresholds() -> None:
    assert evaluate_paper_run(0.01, 1, min_return_rate=0.01, max_rejected_orders=1)[0] == "pass"
    assert evaluate_paper_run(0.005, 0, min_return_rate=0.01, max_rejected_orders=0) == (
        "fail",
        "negative_return",
    )
