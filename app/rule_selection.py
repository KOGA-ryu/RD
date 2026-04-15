from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class RankedBasketSelection:
    selected_rows: tuple[Any, ...]
    selected_keys: tuple[tuple[str, str], ...]
    prior_selected_count: int
    retained_count: int
    dropped_count: int
    new_entry_count: int
    suppressed_swap_count: int
    selected_name_count: int
    selected_name_shortfall_count: int
    cash_only_state: bool


def resolve_ranked_basket_selection(
    *,
    ranked_rows: list[Any],
    prior_selected_keys: set[tuple[str, str]],
    basket_target_count: int,
    turnover_policy_family: str,
    entry_rank_threshold: int | None,
    exit_rank_threshold: int | None,
    gate_value: int,
    gate_off_behavior: str | None,
    ranking_column: str = "rank__momentum_score",
) -> RankedBasketSelection:
    ranked_rows = sorted(
        ranked_rows,
        key=lambda row: (
            float("-inf") if getattr(row, ranking_column, None) is None else -float(getattr(row, ranking_column)),
            str(row.ticker),
            str(getattr(row, "observation_id", "")),
        ),
    )
    prior_selected_keys = set(prior_selected_keys)
    if gate_value == 0 and gate_off_behavior == "hold_cash":
        return RankedBasketSelection(
            selected_rows=(),
            selected_keys=(),
            prior_selected_count=len(prior_selected_keys),
            retained_count=0,
            dropped_count=len(prior_selected_keys),
            new_entry_count=0,
            suppressed_swap_count=0,
            selected_name_count=0,
            selected_name_shortfall_count=basket_target_count,
            cash_only_state=True,
        )

    if turnover_policy_family == "rank_hysteresis":
        if entry_rank_threshold is None or exit_rank_threshold is None:
            raise ValueError("rank_hysteresis selection requires both entry and exit thresholds")
        ranked_items = [
            (index + 1, row, (str(row.ticker), str(row.timeframe)))
            for index, row in enumerate(ranked_rows)
        ]
        retained_items = [
            (rank, row, key)
            for rank, row, key in ranked_items
            if key in prior_selected_keys and rank <= exit_rank_threshold
        ]
        available_slots = max(0, basket_target_count - len(retained_items))
        entrant_candidates = [
            (rank, row, key)
            for rank, row, key in ranked_items
            if key not in prior_selected_keys and rank <= entry_rank_threshold
        ]
        new_entries = entrant_candidates[:available_slots]
        suppressed_swap_count = max(0, len(entrant_candidates) - len(new_entries))
        selected_items = sorted(
            (*retained_items, *new_entries),
            key=lambda item: (item[0], str(item[1].ticker), str(getattr(item[1], "observation_id", ""))),
        )
        selected_rows = tuple(item[1] for item in selected_items)
        selected_keys = tuple(item[2] for item in selected_items)
        selected_key_set = {item[2] for item in selected_items}
        return RankedBasketSelection(
            selected_rows=selected_rows,
            selected_keys=selected_keys,
            prior_selected_count=len(prior_selected_keys),
            retained_count=len(retained_items),
            dropped_count=len(prior_selected_keys - selected_key_set),
            new_entry_count=len(new_entries),
            suppressed_swap_count=suppressed_swap_count,
            selected_name_count=len(selected_rows),
            selected_name_shortfall_count=max(0, basket_target_count - len(selected_rows)),
            cash_only_state=len(selected_rows) == 0,
        )

    selected_rows = tuple(ranked_rows[:basket_target_count])
    selected_keys = tuple((str(row.ticker), str(row.timeframe)) for row in selected_rows)
    selected_key_set = set(selected_keys)
    retained_count = len(prior_selected_keys & selected_key_set)
    return RankedBasketSelection(
        selected_rows=selected_rows,
        selected_keys=selected_keys,
        prior_selected_count=len(prior_selected_keys),
        retained_count=retained_count,
        dropped_count=len(prior_selected_keys - selected_key_set),
        new_entry_count=len(selected_key_set - prior_selected_keys),
        suppressed_swap_count=0,
        selected_name_count=len(selected_rows),
        selected_name_shortfall_count=max(0, basket_target_count - len(selected_rows)),
        cash_only_state=len(selected_rows) == 0,
    )


__all__ = ["RankedBasketSelection", "resolve_ranked_basket_selection"]
