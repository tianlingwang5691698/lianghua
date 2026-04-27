from app.services.paper_evaluator import evaluate_paper_run


def test_paper_run_passes_with_non_negative_return_and_no_rejections() -> None:
    assert evaluate_paper_run(0.01, 0) == ("pass", "return_non_negative_and_no_rejections")


def test_paper_run_fails_with_rejections() -> None:
    assert evaluate_paper_run(0.01, 1) == ("fail", "rejected_orders")


def test_paper_run_fails_with_negative_return() -> None:
    assert evaluate_paper_run(-0.01, 0) == ("fail", "negative_return")
