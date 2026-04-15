from __future__ import annotations


CLASSIFICATION_TRUTH_STATUS = "operational_ticker_keyed_not_historical"


def classification_truth_is_operational_ticker_keyed_not_historical(
    status: str | None,
) -> bool:
    return status == CLASSIFICATION_TRUTH_STATUS


__all__ = [
    "CLASSIFICATION_TRUTH_STATUS",
    "classification_truth_is_operational_ticker_keyed_not_historical",
]
