"""
S2SCAN Safe-Abort Safety Supervisor (Section 5.7.3 & Section 6.3).

Closes the naive inclination fallback loophole (50.2% profitable breakdown evasion)
by binding abort actions strictly to protocol progress:
  Case 1 (Signed Agreement, Stage >= 5): Execute dual-signed decision.
  Case 2 (Binding Prior Statements, Stage == 4): Derive fallback deterministically
          from committed statements (0% exploitable gain).
  Case 3 (Pre-Commit Breakdown, Stage <= 3): In `safe_abort` mode, both satellites
          execute a symmetric mutual burn `m` (incentive-safe at `m = 1.0`, cost 2.0x).
          In legacy `inclination` mode, compares orbital inclination (50.2% loophole).
  Case 4 (Deadline T-guard near TCA): Enforces mandatory collision-free fallback burn
          regardless of benign drop vs active jamming (Attribution-Independence).
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import Any, Dict, Optional


class FallbackMode(str, Enum):
    SAFE_ABORT = "safe_abort"
    INCLINATION = "inclination"


@dataclass
class SafeAbortDecision:
    case_id: str
    fallback_mode: str
    triggered: bool
    physical_safety_guaranteed: bool
    exploitable: bool
    mover: str
    burn_a: float
    burn_b: float
    total_cost_vs_honest: float
    advantage_gained_by_dropper: float
    post_hoc_log_event: str
    explanation: str

    def to_dict(self) -> Dict[str, Any]:
        return {
            "case_id": self.case_id,
            "fallback_mode": self.fallback_mode,
            "triggered": self.triggered,
            "physical_safety_guaranteed": self.physical_safety_guaranteed,
            "exploitable": self.exploitable,
            "mover": self.mover,
            "burn_a": round(self.burn_a, 4),
            "burn_b": round(self.burn_b, 4),
            "total_cost_vs_honest": round(self.total_cost_vs_honest, 4),
            "advantage_gained_by_dropper": round(self.advantage_gained_by_dropper, 4),
            "post_hoc_log_event": self.post_hoc_log_event,
            "explanation": self.explanation,
        }


def _inclination_fallback_mover(
    inclination_a_deg: float,
    inclination_b_deg: float,
    sat_a_id: str = "SAT_A",
    sat_b_id: str = "SAT_B",
) -> str:
    """Legacy naive inclination tie-breaker: lower inclination manoeuvres."""
    if abs(inclination_a_deg - inclination_b_deg) > 1e-6:
        return sat_a_id if inclination_a_deg < inclination_b_deg else sat_b_id
    return sat_a_id if sat_a_id < sat_b_id else sat_b_id


def evaluate_safe_abort(
    stage_reached: int,
    comms_dropped: bool,
    honest_mover: str,
    sat_a_id: str = "SAT_A",
    sat_b_id: str = "SAT_B",
    fallback_mode: str = FallbackMode.SAFE_ABORT.value,
    mutual_burn_m: float = 1.0,
    signed_agreement_mover: Optional[str] = None,
    committed_mover: Optional[str] = None,
    inclination_a_deg: float = 53.0,
    inclination_b_deg: float = 87.9,
    tca_remaining_s: float = 180.0,
    deadline_threshold_s: float = 15.0,
    signer: Any = None,
) -> SafeAbortDecision:
    """
    Computes the Safety Supervisor's fallback decision under comms loss or deadline expiry.

    Note: Attribution-Independence (AI) guarantees the same physical reaction whether a
    comms failure was benign interference or intentional jamming.
    """
    mode = FallbackMode(str(fallback_mode).lower().strip())
    stage = int(stage_reached)
    m = max(0.0, min(1.5, float(mutual_burn_m)))
    deadline_hit = float(tca_remaining_s) <= float(deadline_threshold_s)

    honest_burn_a = 1.0 if honest_mover == sat_a_id else 0.0
    honest_burn_b = 1.0 if honest_mover == sat_b_id else 0.0

    # Case 1: Dual-signed decision already locked (Stage 5+)
    if signed_agreement_mover and stage >= 5:
        mover = signed_agreement_mover
        burn_a = 1.0 if mover == sat_a_id else 0.0
        burn_b = 1.0 if mover == sat_b_id else 0.0
        return SafeAbortDecision(
            case_id="CASE_1_SIGNED_AGREEMENT",
            fallback_mode=mode.value,
            triggered=comms_dropped or deadline_hit,
            physical_safety_guaranteed=True,
            exploitable=False,
            mover=mover,
            burn_a=burn_a,
            burn_b=burn_b,
            total_cost_vs_honest=burn_a + burn_b,
            advantage_gained_by_dropper=0.0,
            post_hoc_log_event="EXECUTED_SIGNED_COMMITMENT",
            explanation=(
                f"Case 1 (Signed Agreement): executing dual-signed decision ({mover} burns). "
                "Zero incentive to drop communications."
            ),
        )

    # Normal execution if no drop and no deadline timeout
    if not comms_dropped and not deadline_hit:
        return SafeAbortDecision(
            case_id="NOMINAL_ACTIVE",
            fallback_mode=mode.value,
            triggered=False,
            physical_safety_guaranteed=True,
            exploitable=False,
            mover=honest_mover,
            burn_a=honest_burn_a,
            burn_b=honest_burn_b,
            total_cost_vs_honest=honest_burn_a + honest_burn_b,
            advantage_gained_by_dropper=0.0,
            post_hoc_log_event="NONE",
            explanation="Nominal link active; negotiation proceeds toward dual-signed commit.",
        )

    # Case 2: Post-commit fallback (Stage 4: bindings revealed & verified, Stage 5 signature interrupted)
    if committed_mover and stage >= 4:
        mover = committed_mover
        burn_a = 1.0 if mover == sat_a_id else 0.0
        burn_b = 1.0 if mover == sat_b_id else 0.0
        gain = max(honest_burn_a - burn_a, honest_burn_b - burn_b, 0.0)
        return SafeAbortDecision(
            case_id="CASE_2_COMMITTED_STATE_FALLBACK",
            fallback_mode=mode.value,
            triggered=True,
            physical_safety_guaranteed=True,
            exploitable=False,
            mover=mover,
            burn_a=burn_a,
            burn_b=burn_b,
            total_cost_vs_honest=burn_a + burn_b,
            advantage_gained_by_dropper=gain,
            post_hoc_log_event="STATE_DEPENDENT_COMMIT_RECOVERY",
            explanation=(
                f"Case 2 (Binding Statements Present): Stage 4 verified commitments force deterministic "
                f"fallback ({mover} moves), matching the honest outcome with 0% break-off gain."
            ),
        )

    # Case 4: Deadline guard before binding commitments — forces pre-commit mutual defense or legacy rule
    if deadline_hit and stage < 4:
        if mode == FallbackMode.INCLINATION:
            mover = _inclination_fallback_mover(inclination_a_deg, inclination_b_deg, sat_a_id, sat_b_id)
            burn_a = 1.0 if mover == sat_a_id else 0.0
            burn_b = 1.0 if mover == sat_b_id else 0.0
            gain = max(honest_burn_a - burn_a, honest_burn_b - burn_b, 0.0)
            return SafeAbortDecision(
                case_id="CASE_4_DEADLINE_LEGACY_INCLINATION",
                fallback_mode=mode.value,
                triggered=True,
                physical_safety_guaranteed=True,
                exploitable=gain > 0.0,
                mover=mover,
                burn_a=burn_a,
                burn_b=burn_b,
                total_cost_vs_honest=burn_a + burn_b,
                advantage_gained_by_dropper=gain,
                post_hoc_log_event="DEADLINE_EXPIRED_INCLINATION_FALLBACK",
                explanation=(
                    f"Case 4 under naive inclination rule: {mover} burns due to orbital inclination; "
                    f"vulnerable if peer intentionally stalls past T-guard."
                ),
            )
        return SafeAbortDecision(
            case_id="CASE_4_DEADLINE_EMERGENCY_BURN",
            fallback_mode=mode.value,
            triggered=True,
            physical_safety_guaranteed=True,
            exploitable=m < 1.0,
            mover="BOTH_SYMMETRIC",
            burn_a=m,
            burn_b=m,
            total_cost_vs_honest=2.0 * m,
            advantage_gained_by_dropper=max(0.0, 1.0 - m),
            post_hoc_log_event="DEADLINE_EMERGENCY_SAFE_ABORT",
            explanation=(
                f"Case 4 (Deadline T-guard at {tca_remaining_s:.1f}s <= {deadline_threshold_s:.1f}s): "
                f"Safety Supervisor forces symmetric emergency burn m={m:.2f} on both satellites."
            ),
        )

    # Case 3: Pre-commit communication disruption (Stage <= 3)
    if mode == FallbackMode.INCLINATION:
        mover = _inclination_fallback_mover(inclination_a_deg, inclination_b_deg, sat_a_id, sat_b_id)
        burn_a = 1.0 if mover == sat_a_id else 0.0
        burn_b = 1.0 if mover == sat_b_id else 0.0
        gain = max(honest_burn_a - burn_a, honest_burn_b - burn_b, 0.0)
        return SafeAbortDecision(
            case_id="CASE_3_LEGACY_INCLINATION_LOOPHOLE",
            fallback_mode=mode.value,
            triggered=True,
            physical_safety_guaranteed=True,
            exploitable=gain > 0.0,
            mover=mover,
            burn_a=burn_a,
            burn_b=burn_b,
            total_cost_vs_honest=burn_a + burn_b,
            advantage_gained_by_dropper=gain,
            post_hoc_log_event="COMMS_LOSS_INCLINATION_RULE",
            explanation=(
                f"Case 3 Legacy Inclination Rule: {mover} burns based solely on inclination "
                f"({inclination_a_deg:.1f}° vs {inclination_b_deg:.1f}°). Honest mover was {honest_mover}; "
                + ("EXPLOITABLE LOOPHOLE: honest mover escaped cost!" if gain > 0.0 else "no saving this pairing.")
            ),
        )

    # Fixed Safe-Abort symmetric pre-commit burn m
    gain = max(0.0, 1.0 - m)
    return SafeAbortDecision(
        case_id="CASE_3_PRE_COMMIT_MUTUAL_BURN",
        fallback_mode=mode.value,
        triggered=True,
        physical_safety_guaranteed=True,
        exploitable=m < 1.0,
        mover="BOTH_SYMMETRIC",
        burn_a=m,
        burn_b=m,
        total_cost_vs_honest=2.0 * m,
        advantage_gained_by_dropper=gain,
        post_hoc_log_event="COMMS_LOSS_SYMMETRIC_MUTUAL_BURN",
        explanation=(
            f"Case 3 (Pre-Commit Mutual Burn m={m:.2f}): no binding statements exist, so both satellites "
            f"burn {m:.2f}x delta-v (total {2.0*m:.2f}x honest cost). "
            + (
                "Fully incentive-safe (0% exploitable advantage)."
                if m >= 1.0
                else f"Still exploitable: honest mover saves {1.0 - m:.2f} delta-v by dropping early."
            )
        ),
    )
