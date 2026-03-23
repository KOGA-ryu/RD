from __future__ import annotations


def build_run_summary(
    files_discovered: int,
    rows_parsed: int,
    rows_valid: int,
    rows_invalid: int,
    rows_inserted: int,
    rows_duplicates_skipped: int,
) -> dict[str, int]:
    return {
        "files_discovered": files_discovered,
        "rows_parsed": rows_parsed,
        "rows_valid": rows_valid,
        "rows_invalid": rows_invalid,
        "rows_inserted": rows_inserted,
        "rows_duplicates_skipped": rows_duplicates_skipped,
    }


def print_run_summary(summary: dict[str, int]) -> None:
    print(summary)


__all__ = ["build_run_summary", "print_run_summary"]
