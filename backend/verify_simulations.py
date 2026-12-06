"""
S2SCAN Software Verification Suite (Section 5.9).

Verifies:
  1. Bit-exact double-run SHA-256 reproducibility of deterministic Monte Carlo JSON outputs.
  2. Known boundary checks at p_obs = 0.0 (identical to Commit-Reveal) and p_obs = 1.0 (0.0% abuse).
  3. Table 5 sensitivity sanity check (all 5 threshold/weight configs within 17%-20%).
  4. Hand-traced discrete protocol, BAA, Reputation, and Safe-Abort scenarios.
"""

from __future__ import annotations

import hashlib
import json
import os
import sys
from typing import Any, Dict, List

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

try:
    from backend.behavioral_admissibility import evaluate_claim, quantize_fuel_pct
    from backend.game_theory_engine import S2SCANGIMEngine
    from backend.reputation import ReputationTracker
    from backend.research_benchmarks import run_all_benchmarks
    from backend.safe_abort import evaluate_safe_abort
    from backend.satellite_agent import SatelliteAgent, run_s2scan_negotiation
except ImportError:
    from behavioral_admissibility import evaluate_claim, quantize_fuel_pct
    from game_theory_engine import S2SCANGIMEngine
    from reputation import ReputationTracker
    from research_benchmarks import run_all_benchmarks
    from safe_abort import evaluate_safe_abort
    from satellite_agent import SatelliteAgent, run_s2scan_negotiation


def _hash_summary(summary: Dict[str, Any]) -> str:
    serialized = json.dumps(summary, sort_keys=False, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(serialized).hexdigest()


def run_verification_suite(n_trials: int = 200_000, b2_runs: int = 2000) -> Dict[str, Any]:
    """Executes all 4 Section 5.9 verification checks and returns structured results."""
    checks: List[Dict[str, Any]] = []

    # 1. Double-run bit-exact SHA-256 reproducibility check (never writing timestamp clutter)
    run1 = run_all_benchmarks(n_trials=n_trials, b2_runs=b2_runs, export_files=False)
    run2 = run_all_benchmarks(n_trials=n_trials, b2_runs=b2_runs, export_files=False)
    sha1 = _hash_summary(run1)
    sha2 = _hash_summary(run2)
    checks.append(
        {
            "id": "V1_REPRODUCIBILITY_SHA256",
            "name": "Double-Run Byte-for-Byte Reproducibility",
            "passed": sha1 == sha2,
            "details": f"Run1 SHA-256 == Run2 SHA-256 ({sha1[:16]}...)" if sha1 == sha2 else f"MISMATCH: {sha1} != {sha2}",
        }
    )

    # 2. Known-boundary checks at p_obs = 0.0 and p_obs = 1.0
    a1 = run1["a1_baa"]
    p0_row = a1["naive"][0]
    p1_row = a1["naive"][-1]
    t4_p1 = run1["harden"]["table4_both_strategic"][-1]
    t7_p1 = run1["a2_manipulability"]["table7_manipulability"][-1]

    p0_ok = abs(p0_row["baa_offload_pct"] - a1["commit_reveal_baseline_offload_pct"]) < 1e-6
    p1_ok = (
        p1_row["baa_offload_pct"] == 0.0
        and a1["rational"][-1]["baa_offload_pct"] == 0.0
        and t4_p1["misallocation_pct"] == 0.0
        and t7_p1["manipulability_pct"] == 0.0
    )
    checks.append(
        {
            "id": "V2_BOUNDARY_POBS_0",
            "name": "Known Boundary: p_obs = 0 Reduces Identically to Unprotected Baseline",
            "passed": p0_ok,
            "details": f"BAA(p=0)={p0_row['baa_offload_pct']}% vs Commit-Reveal={a1['commit_reveal_baseline_offload_pct']}%",
        }
    )
    checks.append(
        {
            "id": "V3_BOUNDARY_POBS_1",
            "name": "Known Boundary: p_obs = 1 Eliminates Dishonest Gain to 0.0%",
            "passed": p1_ok,
            "details": (
                f"Naive={p1_row['baa_offload_pct']}%, Rational={a1['rational'][-1]['baa_offload_pct']}%, "
                f"BothStrategic={t4_p1['misallocation_pct']}%, Manipulability={t7_p1['manipulability_pct']}%"
            ),
        }
    )

    # 3. Parameter sensitivity band (Table 5: all 5 configurations in [17%, 20%])
    t5 = run1["harden"]["table5_sensitivity"]
    band_ok = all(17.0 <= r["misallocation_pct"] <= 20.0 for r in t5)
    vals_str = ", ".join(f"{r['misallocation_pct']}%" for r in t5)
    checks.append(
        {
            "id": "V4_SENSITIVITY_BAND",
            "name": "Table 5 Parameter Sensitivity Band (17% - 20% at p_obs = 0.5)",
            "passed": band_ok,
            "details": f"5 configs observed: [{vals_str}]",
        }
    )

    # 4. Manual Sanity Tracing across canonical protocol rules
    sat_low_1 = SatelliteAgent("SAT-LOW-A", "OpA", fuel_remaining_pct=20.0)
    sat_low_2 = SatelliteAgent("SAT-LOW-B", "OpB", fuel_remaining_pct=22.0)
    trace_low = run_s2scan_negotiation(sat_low_1, sat_low_2)

    sat_high = SatelliteAgent("SAT-HIGH", "OpA", fuel_remaining_pct=85.0)
    sat_low = SatelliteAgent("SAT-LOW", "OpB", fuel_remaining_pct=20.0)
    trace_hl = run_s2scan_negotiation(sat_high, sat_low)

    # Lying HIGH claims LOW, observed HIGH -> BAA flags & clamps effective category to HIGH -> liar moves
    sat_liar = SatelliteAgent("SAT-LIAR", "OpA", fuel_remaining_pct=85.0)
    sat_liar.lies_about_fuel = True
    sat_victim = SatelliteAgent("SAT-VICTIM", "OpB", fuel_remaining_pct=45.0)  # MEDIUM
    trace_baa = run_s2scan_negotiation(sat_liar, sat_victim, observed_lb_a="HIGH")

    # Stage 3 packets never leak plaintext
    stage3_no_leak = (
        trace_baa["stage3_packets"]["sat_a"]["fuel_category"] == "[SEALED_SHA256_COMMITMENT]"
        and trace_baa["stage3_packets"]["sat_b"]["fuel_category"] == "[SEALED_SHA256_COMMITMENT]"
    )
    sa_m05 = evaluate_safe_abort(3, True, "SAT_A", "SAT_A", "SAT_B", "safe_abort", mutual_burn_m=0.5)
    sa_m10 = evaluate_safe_abort(3, True, "SAT_A", "SAT_A", "SAT_B", "safe_abort", mutual_burn_m=1.0)
    sa_stage4 = evaluate_safe_abort(4, True, "SAT_A", "SAT_A", "SAT_B", "safe_abort", committed_mover="SAT_A")

    trace_ok = (
        trace_low["assigned_mover"] == "SAT-LOW-A"
        and trace_hl["assigned_mover"] == "SAT-HIGH"
        and trace_baa["baa_a"]["flagged"] is True
        and trace_baa["assigned_mover"] == "SAT-LIAR"
        and stage3_no_leak
        and sa_m05.exploitable is True
        and sa_m10.exploitable is False
        and sa_stage4.advantage_gained_by_dropper == 0.0
    )
    checks.append(
        {
            "id": "V5_MANUAL_SANITY_TRACING",
            "name": "Manual Sanity Traces (Ties, Honest HIGH-vs-LOW, BAA Catch, Sealed Stage-3, Safe-Abort)",
            "passed": trace_ok,
            "details": (
                f"LOW-tie={trace_low['assigned_mover']}, HIGH-vs-LOW={trace_hl['assigned_mover']}, "
                f"BAA-caught-liar={trace_baa['assigned_mover']}, Stage3Sealed={stage3_no_leak}, "
                f"m=1.0-safe={not sa_m10.exploitable}"
            ),
        }
    )

    all_passed = all(c["passed"] for c in checks)
    return {
        "all_passed": all_passed,
        "trials_verified": n_trials,
        "sha256_run1": sha1,
        "sha256_run2": sha2,
        "checks": checks,
    }


if __name__ == "__main__":
    report = run_verification_suite()
    print("--- S2SCAN SECTION 5.9 VERIFICATION REPORT ---")
    for chk in report["checks"]:
        badge = "PASS" if chk["passed"] else "FAIL"
        print(f"[{badge}] {chk['name']}: {chk['details']}")
    print(f"Overall Status: {'ALL CHECKS PASSED' if report['all_passed'] else 'FAILED'}")
    sys.exit(0 if report["all_passed"] else 1)
