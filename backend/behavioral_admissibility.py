"""
S2SCAN Behavioral Admissibility Attestation (BAA) Engine (Section 5.7.2 & 6.1).

Maps raw fuel telemetry into uniform 3-tier propellant categories (LOW, MEDIUM, HIGH),
derives physical lower bounds from independently observed recent manoeuvres, detects
fuel under-reporting, and computes the theoretical and empirical Residual Lie Space R(O).
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import Any, Dict, Optional, Tuple, Union
import numpy as np


class FuelCategory(str, Enum):
    LOW = "LOW"
    MEDIUM = "MEDIUM"
    HIGH = "HIGH"


CATEGORY_ORDER: Dict[str, int] = {
    "LOW": 0,
    "MEDIUM": 1,
    "HIGH": 2,
}

ORDER_TO_CATEGORY: Tuple[str, ...] = ("LOW", "MEDIUM", "HIGH")

# Report default thresholds (even thirds: 1/3, 2/3) and scarcity weights W_CAT
DEFAULT_THRESHOLDS: Tuple[float, float] = (1.0 / 3.0, 2.0 / 3.0)
DEFAULT_SCARCITY_WEIGHTS: Tuple[float, float, float] = (0.9, 0.5, 0.1)


def normalize_fuel_category(category: Union[str, FuelCategory]) -> FuelCategory:
    """Normalizes category strings (including legacy Phase-1 labels) into 3-tier FuelCategory."""
    if isinstance(category, FuelCategory):
        return category
    raw = str(category).strip().upper()
    aliases = {
        "LOW": FuelCategory.LOW,
        "CRITICAL": FuelCategory.LOW,
        "MEDIUM": FuelCategory.MEDIUM,
        "NOMINAL": FuelCategory.MEDIUM,
        "HIGH": FuelCategory.HIGH,
    }
    if raw not in aliases:
        raise ValueError(f"Unsupported fuel category '{category}'. Expected LOW, MEDIUM, or HIGH.")
    return aliases[raw]


def quantize_fuel_fraction(
    fuel_fraction: float,
    thresholds: Tuple[float, float] = DEFAULT_THRESHOLDS,
) -> FuelCategory:
    """Quantizes a [0, 1] fuel fraction into LOW (<t1), MEDIUM (<t2), or HIGH (>=t2)."""
    t1, t2 = thresholds
    f = float(fuel_fraction)
    if f < t1:
        return FuelCategory.LOW
    if f < t2:
        return FuelCategory.MEDIUM
    return FuelCategory.HIGH


def quantize_fuel_pct(
    fuel_pct: float,
    thresholds: Tuple[float, float] = DEFAULT_THRESHOLDS,
) -> FuelCategory:
    """Quantizes a [0, 100] fuel percentage into LOW, MEDIUM, or HIGH."""
    return quantize_fuel_fraction(float(fuel_pct) / 100.0, thresholds=thresholds)


def quantize_array(
    fuel_fractions: np.ndarray,
    thresholds: Tuple[float, float] = DEFAULT_THRESHOLDS,
) -> np.ndarray:
    """Vectorized 3-tier quantization returning integer tiers 0 (LOW), 1 (MEDIUM), 2 (HIGH)."""
    t1, t2 = thresholds
    return np.where(fuel_fractions < t1, 0, np.where(fuel_fractions < t2, 1, 2)).astype(np.int8)


def category_scarcity_weight(
    category: Union[str, FuelCategory, int],
    weights: Tuple[float, float, float] = DEFAULT_SCARCITY_WEIGHTS,
) -> float:
    """Returns the fairness scarcity weight w_fuel(category)."""
    if isinstance(category, (int, np.integer)):
        idx = int(category)
        if idx not in (0, 1, 2):
            raise ValueError(f"Category index {idx} out of range 0..2")
        return float(weights[idx])
    norm = normalize_fuel_category(category)
    return float(weights[CATEGORY_ORDER[norm.value]])


def derive_observed_lower_bound(
    true_fuel_pct: float,
    observed_recent_burn: bool = False,
    observed_burn_dv: float = 0.0,
    p_obs: float = 0.5,
    noise_eps: float = 0.0,
    explicit_lower_bound: Optional[str] = None,
    rng: Optional[np.random.Generator] = None,
) -> Optional[FuelCategory]:
    """
    Derives an independent lower bound on fuel capability from observed behaviour.

    If `explicit_lower_bound` is specified, it is returned directly.
    Otherwise an independent observation exists if `observed_recent_burn` is True,
    or stochastically with probability `p_obs` when `rng` is supplied.
    """
    if explicit_lower_bound is not None and str(explicit_lower_bound).strip().upper() not in ("", "NONE", "NULL"):
        return normalize_fuel_category(explicit_lower_bound)

    was_observed = bool(observed_recent_burn)
    if not was_observed and rng is not None and float(p_obs) > 0.0:
        was_observed = bool(rng.random() < float(p_obs))

    if not was_observed:
        return None

    true_cat = quantize_fuel_pct(true_fuel_pct)
    lb_idx = CATEGORY_ORDER[true_cat.value]

    # Major observed burns independently establish higher minimum propellant floors
    if observed_burn_dv >= 0.85:
        lb_idx = max(lb_idx, 2)
    elif observed_burn_dv >= 0.45:
        lb_idx = max(lb_idx, 1)

    # Sensor noise (epsilon) can shift an observed estimate upward by 1 tier (~2% FP model)
    if rng is not None and float(noise_eps) > 0.0 and rng.random() < float(noise_eps):
        lb_idx = min(2, lb_idx + 1)

    return FuelCategory(ORDER_TO_CATEGORY[lb_idx])


def residual_lie_space_theoretical(p_obs: float) -> float:
    """Returns baseline theoretical Residual Lie Space R(O) = (1/3) * (1 - p_obs)."""
    p = max(0.0, min(1.0, float(p_obs)))
    return (1.0 / 3.0) * (1.0 - p)


@dataclass
class BAACheckResult:
    admissible: bool
    flagged: bool
    claimed_category: str
    true_category: str
    observed_lower_bound: Optional[str]
    effective_category: str
    is_lie: bool
    is_underclaim: bool
    false_accusation: bool
    p_obs: float
    residual_lie_space_r_o: float
    reason: str

    def to_dict(self) -> Dict[str, Any]:
        return {
            "admissible": self.admissible,
            "flagged": self.flagged,
            "claimed_category": self.claimed_category,
            "true_category": self.true_category,
            "observed_lower_bound": self.observed_lower_bound,
            "effective_category": self.effective_category,
            "is_lie": self.is_lie,
            "is_underclaim": self.is_underclaim,
            "false_accusation": self.false_accusation,
            "p_obs": round(self.p_obs, 4),
            "residual_lie_space_r_o": round(self.residual_lie_space_r_o, 6),
            "reason": self.reason,
        }


def evaluate_claim(
    claimed_category: Union[str, FuelCategory],
    true_fuel_pct: float,
    observed_lower_bound: Optional[Union[str, FuelCategory]] = None,
    p_obs: float = 0.5,
    thresholds: Tuple[float, float] = DEFAULT_THRESHOLDS,
) -> BAACheckResult:
    """
    Checks whether a revealed fuel claim is behaviorally admissible given observed history.

    A claim is rejected (`admissible=False`, `flagged=True`) iff an independent lower
    bound exists and `claimed_category < observed_lower_bound`.
    """
    claimed = normalize_fuel_category(claimed_category)
    true_cat = quantize_fuel_pct(true_fuel_pct, thresholds=thresholds)
    claimed_idx = CATEGORY_ORDER[claimed.value]
    true_idx = CATEGORY_ORDER[true_cat.value]

    is_lie = claimed_idx != true_idx
    is_underclaim = claimed_idx < true_idx
    r_o = residual_lie_space_theoretical(p_obs)

    if observed_lower_bound is None:
        return BAACheckResult(
            admissible=True,
            flagged=False,
            claimed_category=claimed.value,
            true_category=true_cat.value,
            observed_lower_bound=None,
            effective_category=claimed.value,
            is_lie=is_lie,
            is_underclaim=is_underclaim,
            false_accusation=False,
            p_obs=float(p_obs),
            residual_lie_space_r_o=r_o,
            reason=(
                "No independent observation recorded (falls inside Residual Lie Space R(O)); "
                f"claim {claimed.value} accepted as uncontradicted."
            ),
        )

    lb_cat = normalize_fuel_category(observed_lower_bound)
    lb_idx = CATEGORY_ORDER[lb_cat.value]
    admissible = claimed_idx >= lb_idx
    flagged = not admissible
    false_accusation = bool(flagged and not is_underclaim)

    if flagged:
        effective = lb_cat.value
        reason = (
            f"BAA REJECTION: claimed {claimed.value} contradicts observed physical lower bound "
            f"{lb_cat.value}; clamping effective evaluation category to {effective}."
        )
    else:
        effective = claimed.value
        reason = (
            f"BAA ADMISSIBLE: claimed {claimed.value} satisfies observed physical lower bound "
            f"{lb_cat.value}."
        )

    return BAACheckResult(
        admissible=admissible,
        flagged=flagged,
        claimed_category=claimed.value,
        true_category=true_cat.value,
        observed_lower_bound=lb_cat.value,
        effective_category=effective,
        is_lie=is_lie,
        is_underclaim=is_underclaim,
        false_accusation=false_accusation,
        p_obs=float(p_obs),
        residual_lie_space_r_o=r_o,
        reason=reason,
    )
