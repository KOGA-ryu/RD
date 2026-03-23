from __future__ import annotations

from uuid import uuid4

from app.market_data.ids import sha256_json


def build_simulation_spec_id(simulation_spec_payload: dict[str, object]) -> str:
    return f"sspec_{sha256_json(simulation_spec_payload)}"


def build_simulation_run_id() -> str:
    return f"srun_{uuid4().hex}"


def _validate_prefixed_id(typed_id: str, prefix: str, field_name: str) -> None:
    if not isinstance(typed_id, str) or not typed_id.startswith(prefix):
        raise ValueError(f"{field_name} is required")


__all__ = [
    "build_simulation_run_id",
    "build_simulation_spec_id",
]
