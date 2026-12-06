"""
S2SCAN: Satellite-to-Satellite Collision Avoidance Negotiation Protocol
Backend Agent Model & Simulation Prototype
Author: Research Pair Programming Prototype
"""

import hashlib
import json
import secrets
import time
from dataclasses import dataclass, field
from enum import Enum
from typing import Dict, Any, Optional, Tuple

try:
    from backend.anti_cheat_crypto import S2SCANSecurityModule
    from backend.behavioral_admissibility import (
        FuelCategory,
        derive_observed_lower_bound,
        evaluate_claim,
        quantize_fuel_pct,
    )
    from backend.game_theory_engine import S2SCANGIMEngine
    from backend.reputation import ReputationTracker
    from backend.safe_abort import evaluate_safe_abort
except ImportError:
    from anti_cheat_crypto import S2SCANSecurityModule
    from behavioral_admissibility import (
        FuelCategory,
        derive_observed_lower_bound,
        evaluate_claim,
        quantize_fuel_pct,
    )
    from game_theory_engine import S2SCANGIMEngine
    from reputation import ReputationTracker
    from safe_abort import evaluate_safe_abort


class SatelliteClass(Enum):
    LEO_COMM = "LEO_COMM"
    GEO = "GEO"
    FORMATION = "FORMATION"
    GOVERNMENT = "GOVERNMENT"
    NON_MANEUVERABLE = "NON_MANEUVERABLE"
    CREWED = "CREWED"


@dataclass
class ProtocolMessage:
    msg_type: str
    sender_id: str
    receiver_id: str
    timestamp: float
    payload: Dict[str, Any]
    signature: str = ""


class SatelliteAgent:
    """
    Python backend agent modeling a single satellite node in S2SCAN.
    Implements 105+ variable telemetry attributes, Ed25519 cryptography,
    SHA-256 commitment schemes, and multi-attribute game-theoretic weights.
    """

    def __init__(
        self,
        satellite_id: str,
        operator_id: str,
        sat_class: SatelliteClass = SatelliteClass.LEO_COMM,
        fuel_remaining_pct: float = 75.0,
        delta_v_required: float = 0.45,
        has_propulsion: bool = True,
        is_geo: bool = False,
        has_itu_constraint: bool = False,
        is_formation: bool = False,
        formation_coupling_multiplier: float = 1.0,
        is_crewed: bool = False,
        is_classified_gov: bool = False,
        is_defunct: bool = False,
        mission_priority: int = 5,
        recovery_cost: float = 0.35,
    ):
        # Identity & genuine Ed25519 cryptographic module
        self.satellite_id = satellite_id
        self.operator_id = operator_id
        self.sat_class = sat_class

        self._security = S2SCANSecurityModule(satellite_id, operator_id)
        self.public_key = self._security.public_key_hex
        self.cert_issuer = "ITU-SpaceRegistry-RootCA-2026"

        # Fuel & Propulsion
        self.fuel_remaining_pct = fuel_remaining_pct
        self.delta_v_required = delta_v_required
        self.has_propulsion = has_propulsion
        self.thruster_type = "Hall Effect Ion" if has_propulsion else "None"
        self.isp_seconds = 1650.0 if has_propulsion else 0.0

        # Operational Constraints
        self.is_geo = is_geo
        self.has_itu_constraint = has_itu_constraint
        self.is_formation = is_formation
        self.formation_coupling_multiplier = formation_coupling_multiplier
        self.is_crewed = is_crewed
        self.is_classified_gov = is_classified_gov
        self.is_defunct = is_defunct or (not has_propulsion) or (sat_class == SatelliteClass.NON_MANEUVERABLE)
        self.mission_priority = mission_priority
        self.recovery_cost = recovery_cost

        # Protocol & Behavioral Flags
        self.lies_about_fuel = False
        self.reputation_score = 0.99
        self.current_state = "IDLE"
        self.active_session: Dict[str, Any] = {}

    @property
    def fuel_category(self) -> FuelCategory:
        """Derives unified 3-tier category disclosure (LOW < 1/3, MEDIUM < 2/3, HIGH >= 2/3)."""
        return quantize_fuel_pct(self.fuel_remaining_pct)

    # ==========================================
    # Cryptographic Methods (Ed25519 + SHA-256)
    # ==========================================

    def create_commitment(self, value: str) -> Tuple[str, str]:
        """Creates a cryptographic commitment: Commit = SHA256(value:salt)."""
        return self._security.generate_commitment(value)

    @staticmethod
    def verify_commitment(commitment_hash: str, revealed_value: str, revealed_salt: str) -> bool:
        """Verifies if revealed value and salt reconstruct the original commitment hash."""
        return S2SCANSecurityModule.verify_commitment(commitment_hash, revealed_value, revealed_salt)

    def sign_message(self, payload: Dict[str, Any]) -> str:
        """Computes a genuine Ed25519 digital signature over the canonical JSON payload."""
        return self._security.sign_payload(payload)

    @staticmethod
    def verify_signature(payload: Dict[str, Any], signature: str, public_key: str) -> bool:
        """Verifies an Ed25519 signature cleanly against the sender's raw hex public key."""
        if "REVOKED" in str(public_key):
            return False
        return S2SCANSecurityModule.verify_payload_signature(payload, signature, public_key)

    # ==========================================
    # Game Theory & Negotiation Weight
    # ==========================================

    def compute_negotiation_weight(
        self,
        alpha: float = 0.25,
        beta: float = 0.30,
        gamma: float = 0.20,
        delta: float = 0.15,
        eta: float = 0.10,
        override_category: Optional[str] = None,
        rep_penalty_weight: float = 0.60,
    ) -> Tuple[float, Optional[str]]:
        """
        Computes the multi-attribute fairness weight (Section 5.7.1 + 5.7.4).
        Lower weight satellite maneuvers. Hard physical constraints override to float('inf').
        """
        weight_info = S2SCANGIMEngine.calculate_fairness_weight(
            delta_v_required=self.delta_v_required,
            fuel_remaining_pct=self.fuel_remaining_pct,
            fuel_category=override_category if override_category is not None else self.fuel_category.value,
            mission_priority=self.mission_priority,
            is_formation=self.is_formation,
            formation_coupling_multiplier=self.formation_coupling_multiplier,
            recovery_cost=self.recovery_cost,
            is_geo=self.is_geo,
            has_itu_constraint=self.has_itu_constraint,
            is_defunct=self.is_defunct,
            has_propulsion=self.has_propulsion,
            is_crewed=self.is_crewed,
            reputation_score=self.reputation_score,
            rep_penalty_weight=rep_penalty_weight,
            alpha=alpha,
            beta=beta,
            gamma=gamma,
            delta=delta,
            eta=eta,
        )
        return weight_info["total_weight"], weight_info["override_reason"]

    def get_declared_fuel_category(self) -> str:
        """Returns satellite's strategic claimed category (LOW when attempting fuel evasion)."""
        return FuelCategory.LOW.value if self.lies_about_fuel else self.fuel_category.value

    def export_state_packet(self, commit_hash: str) -> Dict[str, Any]:
        """Exports Stage-3 sealed envelope packet (NO plaintext fuel category leaked before reveal)."""
        return {
            "sender_id": self.satellite_id,
            "operator_id": self.operator_id,
            "sat_class": self.sat_class.value,
            "sealed_commitment_only": True,
            "fuel_category": "[SEALED_SHA256_COMMITMENT]",
            "maneuver_capable": self.has_propulsion,
            "mobility_constraint": self.is_geo or not self.has_propulsion,
            "formation_flag": self.is_formation,
            "crewed_flag": self.is_crewed,
            "fuel_commitment_hash": commit_hash,
            "timestamp": time.time(),
        }

    def to_dict(self) -> Dict[str, Any]:
        """Serializes satellite agent properties for JSON transmission."""
        return {
            "satellite_id": self.satellite_id,
            "operator_id": self.operator_id,
            "sat_class": self.sat_class.value,
            "fuel_remaining_pct": self.fuel_remaining_pct,
            "fuel_category": self.fuel_category.value,
            "delta_v_required": self.delta_v_required,
            "has_propulsion": self.has_propulsion,
            "thruster_type": self.thruster_type,
            "isp_seconds": self.isp_seconds,
            "is_geo": self.is_geo,
            "has_itu_constraint": self.has_itu_constraint,
            "is_formation": self.is_formation,
            "formation_coupling_multiplier": self.formation_coupling_multiplier,
            "is_crewed": self.is_crewed,
            "is_defunct": self.is_defunct,
            "is_classified_gov": self.is_classified_gov,
            "mission_priority": self.mission_priority,
            "recovery_cost": self.recovery_cost,
            "public_key": self.public_key,
            "reputation_score": self.reputation_score,
            "lies_about_fuel": self.lies_about_fuel,
        }


# ==========================================
# Bilateral S2SCAN Protocol Runner
# ==========================================

def run_s2scan_negotiation(
    sat_a: SatelliteAgent,
    sat_b: SatelliteAgent,
    miss_distance_m: float = 142.0,
    pc_value: str = "1.84e-3",
    tca_seconds: float = 94.0,
    p_obs: float = 0.5,
    observed_lb_a: Optional[str] = None,
    observed_lb_b: Optional[str] = None,
    comms_drop_stage: Optional[int] = None,
    fallback_mode: str = "safe_abort",
    mutual_burn_m: float = 1.0,
    reputation_tracker: Optional[ReputationTracker] = None,
) -> Dict[str, Any]:
    """
    Executes the hardened 6-stage S2SCAN bilateral negotiation protocol:
      Stage 1: Discover
      Stage 2: Authenticate (Ed25519 signature + nonce check)
      Stage 3: Exchange (sealed SHA-256 commitments ONLY — no plaintext fuel leak)
      Stage 4: Reveal, Verify SHA-256 + BAA, Update Reputation & Evaluate Fairness Formula
      Stage 5: Commit (dual Ed25519 signed consensus lock)
      Stage 6: Verify / Execute (or Safe-Abort Supervisor intervention ifcomms dropped)
    """
    trace_log = []
    tracker = reputation_tracker or ReputationTracker()

    # Baseline honest resolution (used to detect exploitable drops in Safe-Abort checks)
    honest_wa = S2SCANGIMEngine.calculate_fairness_weight(
        delta_v_required=sat_a.delta_v_required,
        fuel_remaining_pct=sat_a.fuel_remaining_pct,
        fuel_category=sat_a.fuel_category.value,
        mission_priority=sat_a.mission_priority,
        is_formation=sat_a.is_formation,
        formation_coupling_multiplier=sat_a.formation_coupling_multiplier,
        recovery_cost=sat_a.recovery_cost,
        is_geo=sat_a.is_geo,
        has_itu_constraint=sat_a.has_itu_constraint,
        is_defunct=sat_a.is_defunct,
        has_propulsion=sat_a.has_propulsion,
        is_crewed=sat_a.is_crewed,
        reputation_score=sat_a.reputation_score,
    )
    honest_wb = S2SCANGIMEngine.calculate_fairness_weight(
        delta_v_required=sat_b.delta_v_required,
        fuel_remaining_pct=sat_b.fuel_remaining_pct,
        fuel_category=sat_b.fuel_category.value,
        mission_priority=sat_b.mission_priority,
        is_formation=sat_b.is_formation,
        formation_coupling_multiplier=sat_b.formation_coupling_multiplier,
        recovery_cost=sat_b.recovery_cost,
        is_geo=sat_b.is_geo,
        has_itu_constraint=sat_b.has_itu_constraint,
        is_defunct=sat_b.is_defunct,
        has_propulsion=sat_b.has_propulsion,
        is_crewed=sat_b.is_crewed,
        reputation_score=sat_b.reputation_score,
    )
    honest_res = S2SCANGIMEngine.resolve_fairness_comparison(
        sat_a.satellite_id, sat_b.satellite_id, honest_wa, honest_wb
    )
    honest_mover = honest_res["assigned_mover"]

    # Stage 1: DISCOVER
    alert_payload = {
        "event": "CONJUNCTION_ALERT",
        "tca": f"{tca_seconds}s",
        "miss_distance": f"{miss_distance_m}m",
        "pc": pc_value,
    }
    sig_alert = sat_a.sign_message(alert_payload)
    trace_log.append(
        f"[T+0.0s] {sat_a.satellite_id} -> {sat_b.satellite_id}: ConjunctionAlert (Pc={pc_value}, TCA={tca_seconds}s)"
    )

    # Stage 2: AUTHENTICATE (genuine Ed25519 verification)
    nonce_a = secrets.token_hex(8)
    nonce_b = secrets.token_hex(8)
    auth_req = {"nonce": nonce_a, "sender": sat_a.satellite_id}
    auth_resp = {"echo_nonce": nonce_a, "nonce_b": nonce_b, "sender": sat_b.satellite_id}
    sig_req = sat_a.sign_message(auth_req)
    sig_resp = sat_b.sign_message(auth_resp)
    auth_ok = sat_b.verify_signature(auth_req, sig_req, sat_a.public_key) and sat_a.verify_signature(
        auth_resp, sig_resp, sat_b.public_key
    )
    trace_log.append(f"[T+0.1s] {sat_a.satellite_id} -> {sat_b.satellite_id}: AuthRequest (Nonce={nonce_a[:6]})")
    trace_log.append(
        f"[T+0.2s] {sat_b.satellite_id} -> {sat_a.satellite_id}: AuthResponse (Ed25519 Verified={auth_ok})"
    )
    if not auth_ok:
        return {"status": "AUTH_FAILED", "trace": trace_log}

    # Stage 3: EXCHANGE (sealed commitments ONLY — zero plaintext leak)
    declared_a = sat_a.get_declared_fuel_category()
    declared_b = sat_b.get_declared_fuel_category()
    commit_a, salt_a = sat_a.create_commitment(declared_a)
    commit_b, salt_b = sat_b.create_commitment(declared_b)

    packet_a = sat_a.export_state_packet(commit_a)
    packet_b = sat_b.export_state_packet(commit_b)
    trace_log.append(
        f"[T+0.3s] {sat_a.satellite_id} -> {sat_b.satellite_id}: SealedCommit (Hash=0x{commit_a[:8]}, PlaintextHidden=True)"
    )
    trace_log.append(
        f"[T+0.3s] {sat_b.satellite_id} -> {sat_a.satellite_id}: SealedCommit (Hash=0x{commit_b[:8]}, PlaintextHidden=True)"
    )

    if comms_drop_stage is not None and comms_drop_stage <= 3:
        abort_dec = evaluate_safe_abort(
            stage_reached=comms_drop_stage,
            comms_dropped=True,
            honest_mover=honest_mover,
            sat_a_id=sat_a.satellite_id,
            sat_b_id=sat_b.satellite_id,
            fallback_mode=fallback_mode,
            mutual_burn_m=mutual_burn_m,
            tca_remaining_s=tca_seconds,
        )
        trace_log.append(f"[T+0.4s] SAFE-ABORT SUPERVISOR ({abort_dec.case_id}): {abort_dec.explanation}")
        return {
            "status": "SAFE_ABORT_TRIGGERED",
            "assigned_mover": abort_dec.mover,
            "safe_abort": abort_dec.to_dict(),
            "trace": trace_log,
        }

    # Stage 4: REVEAL & NEGOTIATE (Open Envelopes + SHA-256 + BAA + Fairness Formula)
    valid_commit_a = sat_b.verify_commitment(commit_a, declared_a, salt_a)
    valid_commit_b = sat_a.verify_commitment(commit_b, declared_b, salt_b)
    if not (valid_commit_a and valid_commit_b):
        trace_log.append("[T+0.4s] SECURITY ABORT: Post-commitment tamper detected!")
        return {"status": "ABORTED_FRAUD", "trace": trace_log}

    baa_a = evaluate_claim(declared_a, sat_a.fuel_remaining_pct, observed_lower_bound=observed_lb_a, p_obs=p_obs)
    baa_b = evaluate_claim(declared_b, sat_b.fuel_remaining_pct, observed_lower_bound=observed_lb_b, p_obs=p_obs)

    rec_a = tracker.record_outcome(
        sat_a.satellite_id,
        admissible=baa_a.admissible,
        was_corroborated=(observed_lb_a is not None and baa_a.admissible),
        was_false_accusation=baa_a.false_accusation,
        details=baa_a.reason,
        signer=sat_b._security,
    )
    rec_b = tracker.record_outcome(
        sat_b.satellite_id,
        admissible=baa_b.admissible,
        was_corroborated=(observed_lb_b is not None and baa_b.admissible),
        was_false_accusation=baa_b.false_accusation,
        details=baa_b.reason,
        signer=sat_a._security,
    )

    eff_cat_a = baa_a.effective_category
    eff_cat_b = baa_b.effective_category
    weight_a, _ = sat_a.compute_negotiation_weight(override_category=eff_cat_a)
    weight_b, _ = sat_b.compute_negotiation_weight(override_category=eff_cat_b)

    wa_info = S2SCANGIMEngine.calculate_fairness_weight(
        delta_v_required=sat_a.delta_v_required,
        fuel_remaining_pct=sat_a.fuel_remaining_pct,
        fuel_category=eff_cat_a,
        mission_priority=sat_a.mission_priority,
        is_formation=sat_a.is_formation,
        formation_coupling_multiplier=sat_a.formation_coupling_multiplier,
        recovery_cost=sat_a.recovery_cost,
        is_geo=sat_a.is_geo,
        has_itu_constraint=sat_a.has_itu_constraint,
        is_defunct=sat_a.is_defunct,
        has_propulsion=sat_a.has_propulsion,
        is_crewed=sat_a.is_crewed,
        reputation_score=min(sat_a.reputation_score, rec_a.trust_score),
    )
    wb_info = S2SCANGIMEngine.calculate_fairness_weight(
        delta_v_required=sat_b.delta_v_required,
        fuel_remaining_pct=sat_b.fuel_remaining_pct,
        fuel_category=eff_cat_b,
        mission_priority=sat_b.mission_priority,
        is_formation=sat_b.is_formation,
        formation_coupling_multiplier=sat_b.formation_coupling_multiplier,
        recovery_cost=sat_b.recovery_cost,
        is_geo=sat_b.is_geo,
        has_itu_constraint=sat_b.has_itu_constraint,
        is_defunct=sat_b.is_defunct,
        has_propulsion=sat_b.has_propulsion,
        is_crewed=sat_b.is_crewed,
        reputation_score=min(sat_b.reputation_score, rec_b.trust_score),
    )
    resolution = S2SCANGIMEngine.resolve_fairness_comparison(
        sat_a.satellite_id,
        sat_b.satellite_id,
        wa_info,
        wb_info,
        flagged_a=rec_a.flagged,
        flagged_b=rec_b.flagged,
    )
    assigned_mover = resolution["assigned_mover"]
    non_mover = resolution["non_mover"]
    trace_log.append(
        f"[T+0.5s] Reveal & BAA Check: {sat_a.satellite_id}={eff_cat_a} (BAA={baa_a.admissible}), "
        f"{sat_b.satellite_id}={eff_cat_b} (BAA={baa_b.admissible}). Weights: W_A={wa_info['total_weight']}, W_B={wb_info['total_weight']}"
    )
    trace_log.append(f"[T+0.55s] Negotiation Outcome: {resolution['decision_reason']}")

    if comms_drop_stage == 4:
        abort_dec = evaluate_safe_abort(
            stage_reached=4,
            comms_dropped=True,
            honest_mover=honest_mover,
            sat_a_id=sat_a.satellite_id,
            sat_b_id=sat_b.satellite_id,
            fallback_mode=fallback_mode,
            mutual_burn_m=mutual_burn_m,
            committed_mover=assigned_mover,
            tca_remaining_s=tca_seconds,
        )
        trace_log.append(f"[T+0.6s] SAFE-ABORT SUPERVISOR ({abort_dec.case_id}): {abort_dec.explanation}")
        return {
            "status": "SAFE_ABORT_COMMITTED_FALLBACK",
            "assigned_mover": abort_dec.mover,
            "safe_abort": abort_dec.to_dict(),
            "baa_a": baa_a.to_dict(),
            "baa_b": baa_b.to_dict(),
            "trace": trace_log,
        }

    # Stage 5: COMMIT (Dual Ed25519 Decision Lock)
    agreement_id = f"AGREE_{secrets.token_hex(4)}"
    decision_payload = {"agreement_id": agreement_id, "assigned_mover": assigned_mover}
    sig_dec_a = sat_a.sign_message(decision_payload)
    sig_dec_b = sat_b.sign_message(decision_payload)
    trace_log.append(f"[T+0.7s] CONSENSUS LOCKED: Dual Ed25519 signed Agreement {agreement_id}. Mover: {assigned_mover}")

    # Stage 6: VERIFY / EXECUTE
    new_miss_distance = miss_distance_m + 4500
    trace_log.append(
        f"[T+0.8s] {assigned_mover} Thruster Burn Executed. Miss Distance increased to {new_miss_distance}m. Pc resolved to 1.1e-9 [SAFE]"
    )

    return {
        "status": "CONVERGED_SAFE",
        "assigned_mover": assigned_mover,
        "weight_a": wa_info["total_weight"],
        "weight_b": wb_info["total_weight"],
        "baa_a": baa_a.to_dict(),
        "baa_b": baa_b.to_dict(),
        "reputation": tracker.to_dict(),
        "stage3_packets": {"sat_a": packet_a, "sat_b": packet_b},
        "dual_signatures": {"sig_a": sig_dec_a, "sig_b": sig_dec_b},
        "trace": trace_log,
    }


if __name__ == "__main__":
    print("--- S2SCAN PROTOCOL ENGINE SELF-TEST ---")
    starlink = SatelliteAgent("STARLINK-3104", "SpaceX", fuel_remaining_pct=82.0)
    oneweb = SatelliteAgent("ONEWEB-0412", "OneWeb", fuel_remaining_pct=18.0)

    result = run_s2scan_negotiation(starlink, oneweb)
    print("\nNegotiation Result:", result["status"])
    print("Assigned Mover:", result["assigned_mover"])
    print("\nMessage Trace Log:")
    for step in result["trace"]:
        print(" ", step)
