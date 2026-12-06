"""
Unit & Integration Tests for S2SCAN Phase-2 Report Implementation.

Covers:
  - Stage-3 sealed SHA-256 commitments (zero plaintext fuel leak)
  - Stage-4 SHA-256 tamper detection + BAA under-claim detection
  - Section 5.7.1 categorical fairness weights, hard overrides & reputation penalties
  - Section 5.7.4 reputation strike flagging and fuel-drain defense
  - Section 5.7.3 Safe-Abort Cases 1-4 vs legacy inclination loophole
  - Live UDP loopback socket negotiation with drop injection
  - Section 5.9 reproducibility & known-boundary checks
"""

import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from backend.anti_cheat_crypto import S2SCANSecurityModule
from backend.behavioral_admissibility import FuelCategory, evaluate_claim, quantize_fuel_pct
from backend.game_theory_engine import S2SCANGIMEngine
from backend.p2p_socket_node import run_socket_exchange_simulation
from backend.reputation import ReputationTracker
from backend.safe_abort import evaluate_safe_abort
from backend.satellite_agent import SatelliteAgent, SatelliteClass, run_s2scan_negotiation
from backend.verify_simulations import run_verification_suite


def test_stage3_hides_plaintext_fuel_category():
    sat_a = SatelliteAgent("STARLINK-3104", "SpaceX", fuel_remaining_pct=85.0)
    sat_b = SatelliteAgent("ONEWEB-0412", "OneWeb", fuel_remaining_pct=20.0)

    commit_a, _ = sat_a.create_commitment(sat_a.fuel_category.value)
    pkt = sat_a.export_state_packet(commit_a)
    assert pkt["sealed_commitment_only"] is True
    assert pkt["fuel_category"] == "[SEALED_SHA256_COMMITMENT]"
    assert "HIGH" not in str(pkt["fuel_category"])

    res = run_s2scan_negotiation(sat_a, sat_b)
    assert res["status"] == "CONVERGED_SAFE"
    assert res["stage3_packets"]["sat_a"]["fuel_category"] == "[SEALED_SHA256_COMMITMENT]"
    assert res["stage3_packets"]["sat_b"]["fuel_category"] == "[SEALED_SHA256_COMMITMENT]"


def test_stage4_tamper_and_baa_rejection():
    sec = S2SCANSecurityModule("ONEWEB-0412", "OneWeb")
    commit, salt = sec.generate_commitment("HIGH")

    tamper = sec.audit_negotiation_claim(
        claimed_category="LOW",
        revealed_salt_hex=salt,
        original_commit_hash=commit,
        true_internal_fuel_pct=85.0,
    )
    assert tamper["is_consistent"] is False
    assert tamper["verdict"] == "REJECT_BYZANTINE"

    commit_lie, salt_lie = sec.generate_commitment("LOW")
    baa_caught = sec.audit_negotiation_claim(
        claimed_category="LOW",
        revealed_salt_hex=salt_lie,
        original_commit_hash=commit_lie,
        true_internal_fuel_pct=85.0,
        observed_lower_bound="HIGH",
    )
    assert baa_caught["is_consistent"] is True
    assert baa_caught["baa_admissible"] is False
    assert baa_caught["verdict"] == "FRAUDULENT_MANEUVER_EVASION"

    # Unobserved lie lies in Residual Lie Space R(O)
    baa_unobs = sec.audit_negotiation_claim(
        claimed_category="LOW",
        revealed_salt_hex=salt_lie,
        original_commit_hash=commit_lie,
        true_internal_fuel_pct=85.0,
        observed_lower_bound=None,
    )
    assert baa_unobs["baa_admissible"] is True
    assert baa_unobs["verdict"] == "UNDETECTED_RESIDUAL_LIE_SPACE"


def test_fairness_weights_overrides_and_reputation_penalty():
    assert quantize_fuel_pct(20.0) == FuelCategory.LOW
    assert quantize_fuel_pct(50.0) == FuelCategory.MEDIUM
    assert quantize_fuel_pct(85.0) == FuelCategory.HIGH

    # Hard overrides
    crewed = S2SCANGIMEngine.calculate_fairness_weight(is_crewed=True, fuel_remaining_pct=90.0)
    debris = S2SCANGIMEngine.calculate_fairness_weight(is_defunct=True, has_propulsion=False)
    geo = S2SCANGIMEngine.calculate_fairness_weight(is_geo=True, has_itu_constraint=True)
    assert crewed["total_weight"] == float("inf")
    assert debris["total_weight"] == float("inf")
    assert geo["total_weight"] == float("inf")

    dual = S2SCANGIMEngine.resolve_fairness_comparison("CREW-1", "DEBRIS-2", crewed, debris)
    assert dual["dual_override"] is True
    assert dual["assigned_mover"] == "ESCALATE_GROUND_OPS"

    # Low reputation reduces shielding weight, forcing prior liar to take avoidance burn
    sat_low_honest = S2SCANGIMEngine.calculate_fairness_weight(fuel_remaining_pct=25.0, reputation_score=1.0)
    sat_med_dishonest = S2SCANGIMEngine.calculate_fairness_weight(fuel_remaining_pct=50.0, reputation_score=0.2)
    assert sat_med_dishonest["rep_penalty"] > 0.4
    res = S2SCANGIMEngine.resolve_fairness_comparison("HONEST-LOW", "REPEAT-LIAR", sat_low_honest, sat_med_dishonest)
    assert res["assigned_mover"] == "REPEAT-LIAR"


def test_reputation_strike_flagging():
    tracker = ReputationTracker(strikes_threshold=5)
    for i in range(4):
        rec = tracker.record_outcome("LIAR-SAT", admissible=False, encounter_id=f"E{i}")
        assert rec.flagged is False
    rec5 = tracker.record_outcome("LIAR-SAT", admissible=False, encounter_id="E4")
    assert rec5.strikes == 5
    assert rec5.flagged is True
    assert rec5.trust_score == 0.0


def test_safe_abort_cases_1_to_4_and_inclination():
    # Case 1: Dual signed lock exists -> execute signed mover
    c1 = evaluate_safe_abort(5, True, "SAT_A", signed_agreement_mover="SAT_A")
    assert c1.case_id == "CASE_1_SIGNED_AGREEMENT"
    assert c1.exploitable is False
    assert c1.burn_a == 1.0 and c1.burn_b == 0.0

    # Case 2: Stage 4 committed statements -> matches honest mover
    c2 = evaluate_safe_abort(4, True, "SAT_A", committed_mover="SAT_A")
    assert c2.case_id == "CASE_2_COMMITTED_STATE_FALLBACK"
    assert c2.advantage_gained_by_dropper == 0.0

    # Case 3 Pre-commit: m=0.5 exploitable, m=1.0 incentive-safe at 2.0x fuel
    c3_weak = evaluate_safe_abort(3, True, "SAT_A", fallback_mode="safe_abort", mutual_burn_m=0.5)
    assert c3_weak.exploitable is True
    assert c3_weak.total_cost_vs_honest == 1.0

    c3_safe = evaluate_safe_abort(3, True, "SAT_A", fallback_mode="safe_abort", mutual_burn_m=1.0)
    assert c3_safe.exploitable is False
    assert c3_safe.total_cost_vs_honest == 2.0

    # Case 3 Legacy Inclination: SAT_A has higher inclination (87.9 > 53.0), so SAT_B moves -> SAT_A exploits!
    c3_inc = evaluate_safe_abort(
        3, True, "SAT_A", fallback_mode="inclination", inclination_a_deg=87.9, inclination_b_deg=53.0
    )
    assert c3_inc.exploitable is True
    assert c3_inc.mover == "SAT_B"

    # Case 4 Deadline T-guard near TCA
    c4 = evaluate_safe_abort(2, False, "SAT_A", fallback_mode="safe_abort", mutual_burn_m=1.0, tca_remaining_s=10.0)
    assert c4.case_id == "CASE_4_DEADLINE_EMERGENCY_BURN"
    assert c4.physical_safety_guaranteed is True


def test_udp_socket_sealed_commit_and_drop_fallback():
    clean = run_socket_exchange_simulation(drop_rate=0.0, drop_stage=None, observed_burn_b=True, b_lies=False)
    assert clean["protocol_status"] == "CONVERGED_SAFE"
    assert clean["stage3_plaintext_leaked"] is False
    assert clean["total_frames_exchanged"] >= 10

    dropped = run_socket_exchange_simulation(drop_stage=3, fallback_mode="safe_abort", mutual_burn_m=1.0)
    assert dropped["protocol_status"] == "SAFE_ABORT_FALLBACK"
    assert dropped["safe_abort"]["case_id"] == "CASE_3_PRE_COMMIT_MUTUAL_BURN"
    assert dropped["safe_abort"]["exploitable"] is False
    assert dropped["safe_abort"]["total_cost_vs_honest"] == 2.0


def test_reproducibility_and_boundary_suite():
    report = run_verification_suite(n_trials=20_000, b2_runs=500)
    assert report["all_passed"] is True


def test_fastapi_endpoints():
    import asyncio
    import httpx
    from backend.server import app

    async def _run_checks():
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as client:
            st = (await client.get("/api/status")).json()
            assert st["active_scenarios_count"] == 8
            assert st["modules"]["behavioral_admissibility_baa"] == "ACTIVE"

            s3 = (
                await client.post(
                    "/api/protocol/step",
                    json={"scenario_id": "scen_leo_standard", "current_stage": 2, "p_obs": 0.6},
                )
            ).json()
            assert s3["stage"] == 3
            assert s3["telemetry"]["stage3_sealed_only"] is True
            assert s3["telemetry"]["secret_salt"] == "[SEALED_UNTIL_STAGE_4]"

            s4 = (
                await client.post(
                    "/api/protocol/step",
                    json={
                        "scenario_id": "scen_byzantine_liar",
                        "current_stage": 3,
                        "byzantine_injected": True,
                        "observed_burn_b": True,
                        "p_obs": 0.6,
                    },
                )
            ).json()
            assert s4["stage"] == 4
            assert s4["telemetry"]["byzantine_caught"] is True

            gt = (
                await client.post(
                    "/api/game_theory/solve",
                    json={"fuel_a": 80.0, "fuel_b": 20.0, "alpha": 0.25, "beta": 0.30, "reputation_b": 0.2},
                )
            ).json()
            assert "fairness_a" in gt and "fairness_b" in gt
            assert gt["mover"] == "SATELLITE_B"

            sock_res = (
                await client.post(
                    "/api/socket/run_exchange",
                    json={"drop_stage": 3, "fallback_mode": "safe_abort", "mutual_burn_m": 1.0},
                )
            ).json()
            assert sock_res["stage3_plaintext_leaked"] is False
            assert sock_res["safe_abort"]["case_id"] == "CASE_3_PRE_COMMIT_MUTUAL_BURN"
            assert sock_res["safe_abort"]["exploitable"] is False

            bench = (await client.get("/api/research/benchmarks")).json()
            assert bench["benchmarks"]["trials_per_experiment"] == 200000
            assert len(bench["benchmarks"]["table9_summary"]) == 6

            ver = (await client.post("/api/research/verify")).json()
            assert ver["all_passed"] is True
            assert ver["sha256_run1"] == ver["sha256_run2"]

            home = await client.get("/")
            assert home.status_code == 200
            assert "tab_benchmarks" in home.text

            fig4 = await client.get("/assets/figure4_baa_results.png")
            assert fig4.status_code == 200
            assert len(fig4.content) > 50000

            conj = (await client.get("/api/orbital/conjunctions")).json()
            assert conj["count"] == 24
            assert "conjunction_id" in conj["events"][0]

            c_ver = (
                await client.post(
                    "/api/crypto/verify",
                    json={"category": "LOW", "true_fuel_pct": 85.0, "observed_lower_bound": "HIGH"},
                )
            ).json()
            assert c_ver["baa_admissible"] is False
            assert c_ver["audit_verdict"] == "FRAUDULENT_MANEUVER_EVASION"
            assert c_ver["zkp_range_proof"]["verified_cryptographically"] is True

            traj = (
                await client.post(
                    "/api/orbital/trajectory",
                    json={"sat_a_name": "STARLINK-1008", "delta_v_m_s": 1.5, "burn_direction": "radial"},
                )
            ).json()
            assert len(traj["frames"]) == 61
            assert traj["post_burn_miss_m"] > traj["pre_burn_miss_m"]

            rep_stat = (await client.get("/api/reputation/status")).json()
            assert rep_stat["persistent_sqlite"] is True

            snap = (await client.post("/api/reputation/sync")).json()
            assert "signature_hex" in snap and "public_key_hex" in snap

            spoof_gt = (
                await client.post(
                    "/api/game_theory/solve",
                    json={"fuel_a": 75.0, "fuel_b": 75.0, "priority_b": 3, "claimed_priority_b": 10},
                )
            ).json()
            assert spoof_gt["registry_attestation_b"]["tamper_detected"] is True

    asyncio.run(_run_checks())


def test_sgp4_trajectory_and_thrust_physics():
    from backend.orbital_pipeline import compute_sgp4_encounter_trajectory

    res = compute_sgp4_encounter_trajectory(
        sat_a_name="STARLINK-1008",
        sat_b_name="ONEWEB-0412",
        delta_v_m_s=1.5,
        burn_direction="radial",
        mover="satA",
        tca_seconds=94.0,
        miss_distance_m=142.0,
    )
    assert len(res["frames"]) == 61
    assert res["post_burn_miss_m"] > res["pre_burn_miss_m"]


def test_pedersen_fiat_shamir_nizkp():
    proof = S2SCANSecurityModule.generate_zkp_range_proof(85.0, 15.0, "salt123")
    assert proof["verified_cryptographically"] is True
    assert proof["disclosed_secret"] is None
    assert S2SCANSecurityModule.verify_zkp_range_proof(proof) is True

    proof["bit_proofs"][0]["z0"] = hex(12345)
    assert S2SCANSecurityModule.verify_zkp_range_proof(proof) is False

    under = S2SCANSecurityModule.generate_zkp_range_proof(10.0, 15.0, "salt123")
    assert under["is_valid"] is False


def test_sqlite_reputation_persistence_and_gossip_sync(tmp_path):
    db_file = str(tmp_path / "rep_test.db")
    t1 = ReputationTracker(strikes_threshold=5, persist_path=db_file)
    t1.record_outcome("ROGUE-1", admissible=False, encounter_id="E1")
    t1.record_outcome("ROGUE-1", admissible=False, encounter_id="E2")

    t2 = ReputationTracker(strikes_threshold=5, persist_path=db_file)
    assert t2.get_peer("ROGUE-1").strikes == 2

    sec = S2SCANSecurityModule("NODE-2", "Op2")
    snap = t2.export_signed_snapshot(sec, node_id="NODE-2")
    t3 = ReputationTracker(strikes_threshold=5)
    merged = t3.merge_peer_snapshot(snap)
    assert merged["merged"] is True
    assert t3.get_peer("ROGUE-1").strikes == 2

    snap["payload"]["peers"]["ROGUE-1"]["strikes"] = 99
    rejected = t3.merge_peer_snapshot(snap)
    assert rejected["merged"] is False


def test_signed_registry_attestation():
    from backend.registry_attestation import RegistryAttestationAuthority

    reg = RegistryAttestationAuthority()
    cert = reg.issue_certificate("SAT-B", mission_priority=3, is_formation=False)
    verified = RegistryAttestationAuthority.verify_certificate(
        cert,
        expected_authority_pk=reg.public_key_hex,
        claimed_overrides={"mission_priority": 10, "is_formation": True},
    )
    assert verified["attested"] is True
    assert verified["tamper_detected"] is True
    assert verified["attributes"]["mission_priority"] == 3
    assert verified["attributes"]["is_formation"] is False
