def evaluate_paper_run(return_rate: float, rejected_order_count: int) -> tuple[str, str]:
    if rejected_order_count > 0:
        return "fail", "rejected_orders"
    if return_rate < 0:
        return "fail", "negative_return"
    return "pass", "return_non_negative_and_no_rejections"
