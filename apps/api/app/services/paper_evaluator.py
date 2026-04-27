def evaluate_paper_run(
    return_rate: float,
    rejected_order_count: int,
    *,
    min_return_rate: float = 0.0,
    max_rejected_orders: int = 0,
) -> tuple[str, str]:
    if rejected_order_count > max_rejected_orders:
        return "fail", "rejected_orders"
    if return_rate < min_return_rate:
        return "fail", "negative_return"
    return "pass", "return_threshold_and_rejection_limit_met"
