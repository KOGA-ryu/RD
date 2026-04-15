from __future__ import annotations

from dataclasses import dataclass

from app.market_data.classification_registry import (
    resolve_classification_registry_provenance,
    resolve_registry_instrument_classification,
)


MIN_CLOSE = 5.0
MIN_TRAILING_MEDIAN_DOLLAR_VOLUME_60 = 10_000_000.0
MIN_PRIOR_BAR_COUNT = 252
MIN_TRAILING_COVERAGE_RATIO = 0.95
ACTIVE_CANDIDATE_GRACE_TRADING_DAYS = 20
ANOMALY_COOLDOWN_TRADING_DAYS = 20
INCIDENT_DAY_MIN_PRIOR_ELIGIBLE_COVERAGE_RATIO = 0.90

COMMON_STOCK_CLASSIFICATIONS = frozenset(
    {
        "common_stock",
    }
)
EXCLUDED_INSTRUMENT_CLASSIFICATIONS = {
    "otc": "instrument_class_excluded_otc",
    "preferred": "instrument_class_excluded_preferred",
    "warrant": "instrument_class_excluded_warrant",
    "rights": "instrument_class_excluded_rights",
    "unit": "instrument_class_excluded_unit",
    "leveraged_etf": "instrument_class_excluded_leveraged_etf",
    "inverse_etf": "instrument_class_excluded_inverse_etf",
}
BENCHMARK_ONLY_CLASSIFICATIONS = frozenset({"benchmark_etf"})


@dataclass(frozen=True)
class CostScenario:
    scenario_name: str
    half_spread_floor_bps: float
    adv_participation_reference: float
    volatility_impact_multiplier: float

    def as_dict(self) -> dict[str, float | str]:
        return {
            "scenario_name": self.scenario_name,
            "half_spread_floor_bps": self.half_spread_floor_bps,
            "adv_participation_reference": self.adv_participation_reference,
            "volatility_impact_multiplier": self.volatility_impact_multiplier,
        }


DEFAULT_COST_SCENARIOS: tuple[CostScenario, ...] = (
    CostScenario(
        scenario_name="low",
        half_spread_floor_bps=5.0,
        adv_participation_reference=0.01,
        volatility_impact_multiplier=1.0,
    ),
    CostScenario(
        scenario_name="baseline",
        half_spread_floor_bps=10.0,
        adv_participation_reference=0.05,
        volatility_impact_multiplier=1.5,
    ),
    CostScenario(
        scenario_name="stress",
        half_spread_floor_bps=25.0,
        adv_participation_reference=0.10,
        volatility_impact_multiplier=2.0,
    ),
)


def get_default_classification_overlay(
    *,
    classification_registry_path: str | None = None,
) -> dict[str, str]:
    return {}


def get_effective_classification_overlay(
    *,
    classification_registry_path: str | None = None,
    classification_overrides: dict[str, str] | None = None,
) -> dict[str, str]:
    overlay = get_default_classification_overlay(
        classification_registry_path=classification_registry_path,
    )
    if classification_overrides:
        overlay.update({key.upper(): value for key, value in classification_overrides.items()})
    return overlay


def classify_classification_overlay_status(
    *,
    classification_registry_path: str | None = None,
    classification_overrides: dict[str, str] | None = None,
) -> str:
    provenance = resolve_classification_registry_provenance(
        registry_path=classification_registry_path,
    )
    return "configured" if provenance["classification_registry_hash"] else "blocking_unconfigured_overlay"


def get_classification_registry_provenance(
    *,
    classification_registry_path: str | None = None,
) -> dict[str, str]:
    return resolve_classification_registry_provenance(
        registry_path=classification_registry_path,
    )


def resolve_instrument_classification(
    ticker: str,
    *,
    classification_registry_path: str | None = None,
    classification_overrides: dict[str, str] | None = None,
) -> str | None:
    if classification_overrides and ticker.upper() in {key.upper() for key in classification_overrides}:
        overlay = get_effective_classification_overlay(
            classification_registry_path=classification_registry_path,
            classification_overrides=classification_overrides,
        )
        return overlay.get(ticker.upper())
    registry_classification = resolve_registry_instrument_classification(
        ticker,
        registry_path=classification_registry_path,
    )
    if registry_classification is not None:
        return registry_classification
    overlay = get_effective_classification_overlay(
        classification_registry_path=classification_registry_path,
        classification_overrides=classification_overrides,
    )
    return overlay.get(ticker.upper())


def classify_instrument_eligibility_reason(classification: str | None) -> str | None:
    if classification is None:
        return "classification_unresolved"
    if classification in COMMON_STOCK_CLASSIFICATIONS:
        return None
    if classification in BENCHMARK_ONLY_CLASSIFICATIONS:
        return f"instrument_class_excluded_{classification}"
    return EXCLUDED_INSTRUMENT_CLASSIFICATIONS.get(
        classification,
        f"instrument_class_excluded_{classification}",
    )


__all__ = [
    "ACTIVE_CANDIDATE_GRACE_TRADING_DAYS",
    "ANOMALY_COOLDOWN_TRADING_DAYS",
    "COMMON_STOCK_CLASSIFICATIONS",
    "CostScenario",
    "DEFAULT_COST_SCENARIOS",
    "EXCLUDED_INSTRUMENT_CLASSIFICATIONS",
    "INCIDENT_DAY_MIN_PRIOR_ELIGIBLE_COVERAGE_RATIO",
    "MIN_CLOSE",
    "MIN_PRIOR_BAR_COUNT",
    "MIN_TRAILING_COVERAGE_RATIO",
    "MIN_TRAILING_MEDIAN_DOLLAR_VOLUME_60",
    "BENCHMARK_ONLY_CLASSIFICATIONS",
    "classify_classification_overlay_status",
    "classify_instrument_eligibility_reason",
    "get_classification_registry_provenance",
    "get_effective_classification_overlay",
    "get_default_classification_overlay",
    "resolve_instrument_classification",
]
