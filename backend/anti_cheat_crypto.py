"""
S2SCAN: Anti-Cheat & Cryptographic Verification Architecture
Implements the 3-layer security model:
1. Ed25519 digital signatures (identity & tampering protection)
2. SHA-256 commitment schemes with 16-byte cryptographically secure salts (binding property)
3. Zero-Knowledge Range Proofs and Hardware-Attested Telemetry (factual integrity verification)
"""

import hashlib
import json
import secrets
from typing import Dict, Any, Tuple, Optional
from cryptography.hazmat.primitives.asymmetric import ed25519
from cryptography.hazmat.primitives import serialization

try:
    from backend.behavioral_admissibility import (
        quantize_fuel_pct,
        normalize_fuel_category,
        evaluate_claim,
    )
except ImportError:
    from behavioral_admissibility import (
        quantize_fuel_pct,
        normalize_fuel_category,
        evaluate_claim,
    )


class S2SCANSecurityModule:
    """
    Cryptographic and anti-cheat module for S2SCAN.
    Enforces identity, post-commitment immutability, and telemetry attestation.
    """

    def __init__(self, satellite_id: str, operator_id: str):
        self.satellite_id = satellite_id
        self.operator_id = operator_id

        # Generate genuine Ed25519 keypair
        self._private_key = ed25519.Ed25519PrivateKey.generate()
        self._public_key = self._private_key.public_key()

        # Simulated Onboard Hardware Security Module (HSM) attestation key
        self._hsm_key = ed25519.Ed25519PrivateKey.generate()

    @property
    def public_key_hex(self) -> str:
        raw_bytes = self._public_key.public_bytes(
            encoding=serialization.Encoding.Raw,
            format=serialization.PublicFormat.Raw
        )
        return raw_bytes.hex()

    # ==========================================
    # Layer 1: Ed25519 Message Authentication
    # ==========================================

    def sign_payload(self, payload: Dict[str, Any]) -> str:
        """
        Signs a structured JSON payload using the satellite's private Ed25519 key.
        Guarantees authenticity and transit integrity.
        """
        canonical_bytes = json.dumps(payload, sort_keys=True).encode("utf-8")
        signature_bytes = self._private_key.sign(canonical_bytes)
        return signature_bytes.hex()

    @staticmethod
    def verify_payload_signature(payload: Dict[str, Any], signature_hex: str, public_key_hex: str) -> bool:
        """
        Verifies that the payload was genuinely signed by the owner of the public key.
        """
        try:
            pub_bytes = bytes.fromhex(public_key_hex)
            sig_bytes = bytes.fromhex(signature_hex)
            pub_key = ed25519.Ed25519PublicKey.from_public_bytes(pub_bytes)
            canonical_bytes = json.dumps(payload, sort_keys=True).encode("utf-8")
            pub_key.verify(sig_bytes, canonical_bytes)
            return True
        except Exception:
            return False

    # ==========================================
    # Layer 2: SHA-256 Commitment Scheme (Binding Property)
    # ==========================================

    @staticmethod
    def generate_commitment(claim: str, salt_bytes: Optional[bytes] = None) -> Tuple[str, str]:
        """
        Generates a SHA-256 cryptographic commitment.
        salt_bytes: 16 cryptographically secure random bytes (32 hex characters).
        Returns: (commitment_hash, salt_hex)
        """
        if salt_bytes is None:
            salt_bytes = secrets.token_bytes(16)  # True 16 bytes = 128 bits of entropy
        salt_hex = salt_bytes.hex()
        payload = f"{claim}:{salt_hex}".encode("utf-8")
        commit_hash = hashlib.sha256(payload).hexdigest()
        return commit_hash, salt_hex

    @staticmethod
    def verify_commitment(commitment_hash: str, revealed_claim: str, revealed_salt_hex: str) -> bool:
        """
        Evaluates the binding property: checks if H(revealed_claim || salt) == commitment_hash.
        Note: This proves CONSISTENCY (no post-commitment alteration), not factual truth!
        """
        payload = f"{revealed_claim}:{revealed_salt_hex}".encode("utf-8")
        reconstructed_hash = hashlib.sha256(payload).hexdigest()
        return reconstructed_hash.lower() == commitment_hash.lower()

    # ==========================================
    # Layer 3: Factual Telemetry Attestation & ZKP Range Proof
    # ==========================================

    def generate_hardware_attested_telemetry(self, true_propellant_kg: float, timestamp: float) -> Dict[str, Any]:
        """
        Simulates an onboard Hardware Security Module (HSM) measuring the fuel gauge.
        The measurement is signed directly by the secure enclave at physical sensor time.
        """
        telemetry_record = {
            "sat_id": self.satellite_id,
            "measured_fuel_kg": round(true_propellant_kg, 3),
            "timestamp": timestamp,
            "nonce": secrets.token_hex(8)
        }
        canonical = json.dumps(telemetry_record, sort_keys=True).encode("utf-8")
        hsm_sig = self._hsm_key.sign(canonical).hex()
        return {
            "record": telemetry_record,
            "hsm_signature": hsm_sig,
            "hsm_public_key": self._hsm_key.public_key().public_bytes(
                encoding=serialization.Encoding.Raw,
                format=serialization.PublicFormat.Raw
            ).hex()
        }

    # RFC 2409 Section 6.2 1024-bit MODP Group 2 Safe Prime (p = 2q + 1) for fast Pedersen + Sigma NIZKP
    _MODP_1024_HEX = (
        "FFFFFFFFFFFFFFFFC90FDAA22168C234C4C6628B80DC1CD1"
        "29024E088A67CC74020BBEA63B139B22514A08798E3404DD"
        "EF9519B3CD3A431B302B0A6DF25F14374FE1356D6D51C245"
        "E485B576625E7EC6F44C42E9A637ED6B0BFF5CB6F406B7ED"
        "EE386BFB5A899FA5AE9F24117C4B1FE649286651ECE65381"
        "FFFFFFFFFFFFFFFF"
    )
    _P = int(_MODP_1024_HEX, 16)
    _Q = (_P - 1) // 2
    _G = 2
    _H = pow(int(hashlib.sha256(b"S2SCAN_PEDERSEN_H_GENERATOR_2026").hexdigest(), 16), 2, _P)
    _G_INV = pow(_G, _P - 2, _P)

    @classmethod
    def _fs_challenge(cls, *ints_or_strs: Any) -> int:
        h = hashlib.sha256()
        for item in ints_or_strs:
            h.update(str(item).encode("utf-8"))
            h.update(b"|")
        return int.from_bytes(h.digest(), "big") % cls._Q

    @classmethod
    def generate_zkp_range_proof(
        cls,
        true_fuel_pct: float,
        threshold_pct: float,
        salt_hex: str = "",
        n_bits: int = 7,
    ) -> Dict[str, Any]:
        """Real Pedersen Bit-Decomposition + Fiat-Shamir 1-out-of-2 CDS OR-Sigma NIZKP."""
        delta_int = int(round(float(true_fuel_pct) - float(threshold_pct)))
        max_val = (1 << n_bits) - 1
        if delta_int < 0 or delta_int > max_val:
            return {
                "scheme": "Pedersen-BitDecomposition + Fiat-Shamir CDS OR-Sigma NIZKP (RFC-2409 1024-bit)",
                "statement": f"AvailableFuel_pct >= {threshold_pct}%",
                "threshold_pct": float(threshold_pct),
                "n_bits": n_bits,
                "is_valid": False,
                "verified_cryptographically": False,
                "delta_commitment_hex": None,
                "bit_proofs": [],
                "disclosed_secret": None,
            }

        p, q, g, h, g_inv = cls._P, cls._Q, cls._G, cls._H, cls._G_INV
        context = f"S2SCAN_ZKP:{threshold_pct}:{salt_hex[:16]}"
        bit_proofs = []
        c_delta = 1

        for i in range(n_bits):
            b_i = (delta_int >> i) & 1
            r_i = secrets.randbelow(q - 1) + 1
            c_i = (pow(g, b_i, p) * pow(h, r_i, p)) % p
            c_delta = (c_delta * pow(c_i, 1 << i, p)) % p

            if b_i == 0:
                c1 = secrets.randbelow(q)
                z1 = secrets.randbelow(q)
                k0 = secrets.randbelow(q)
                c_i_minus1 = (c_i * g_inv) % p
                a0 = pow(h, k0, p)
                a1 = (pow(h, z1, p) * pow(c_i_minus1, q - c1, p)) % p
                c = cls._fs_challenge(context, i, c_i, a0, a1)
                c0 = (c - c1) % q
                z0 = (k0 + c0 * r_i) % q
            else:
                c0 = secrets.randbelow(q)
                z0 = secrets.randbelow(q)
                k1 = secrets.randbelow(q)
                a0 = (pow(h, z0, p) * pow(c_i, q - c0, p)) % p
                a1 = pow(h, k1, p)
                c = cls._fs_challenge(context, i, c_i, a0, a1)
                c1 = (c - c0) % q
                z1 = (k1 + c1 * r_i) % q

            bit_proofs.append(
                {
                    "bit_index": i,
                    "c_i": hex(c_i),
                    "a0": hex(a0),
                    "a1": hex(a1),
                    "c0": hex(c0),
                    "c1": hex(c1),
                    "z0": hex(z0),
                    "z1": hex(z1),
                }
            )

        proof = {
            "scheme": "Pedersen-BitDecomposition + Fiat-Shamir CDS OR-Sigma NIZKP (RFC-2409 1024-bit)",
            "statement": f"AvailableFuel_pct >= {threshold_pct}%",
            "threshold_pct": float(threshold_pct),
            "context": context,
            "n_bits": n_bits,
            "delta_commitment_hex": hex(c_delta),
            "bit_proofs": bit_proofs,
            "proof_signature": f"pedersen_fs_{hashlib.sha256(hex(c_delta).encode()).hexdigest()[:24]}",
            "disclosed_secret": None,
        }
        verified = cls.verify_zkp_range_proof(proof)
        proof["is_valid"] = verified
        proof["verified_cryptographically"] = verified
        return proof

    @classmethod
    def verify_zkp_range_proof(cls, proof: Dict[str, Any]) -> bool:
        """Independently verifies homomorphic bit-sum and every CDS OR-Sigma equation."""
        try:
            bit_proofs = proof.get("bit_proofs", [])
            n_bits = int(proof.get("n_bits", 0))
            delta_hex = proof.get("delta_commitment_hex")
            context = proof.get("context", "")
            if not delta_hex or len(bit_proofs) != n_bits or n_bits <= 0:
                return False

            p, q, h, g_inv = cls._P, cls._Q, cls._H, cls._G_INV
            c_delta_expected = int(delta_hex, 16)
            c_delta_recon = 1

            for bp in bit_proofs:
                i = int(bp["bit_index"])
                c_i = int(bp["c_i"], 16)
                a0 = int(bp["a0"], 16)
                a1 = int(bp["a1"], 16)
                c0 = int(bp["c0"], 16)
                c1 = int(bp["c1"], 16)
                z0 = int(bp["z0"], 16)
                z1 = int(bp["z1"], 16)

                c = cls._fs_challenge(context, i, c_i, a0, a1)
                if (c0 + c1) % q != c:
                    return False

                if pow(h, z0, p) != (a0 * pow(c_i, c0, p)) % p:
                    return False

                c_i_minus1 = (c_i * g_inv) % p
                if pow(h, z1, p) != (a1 * pow(c_i_minus1, c1, p)) % p:
                    return False

                c_delta_recon = (c_delta_recon * pow(c_i, 1 << i, p)) % p

            return c_delta_recon == c_delta_expected
        except Exception:
            return False

    # ==========================================
    # Anti-Cheat Audit Pipeline
    # ==========================================

    @classmethod
    def audit_negotiation_claim(
        cls,
        claimed_category: str,
        revealed_salt_hex: str,
        original_commit_hash: str,
        true_internal_fuel_pct: float,
        required_delta_v_pct: float = 15.0,
        observed_lower_bound: Optional[str] = None,
        p_obs: float = 0.5,
    ) -> Dict[str, Any]:
        """
        Full 3-step + BAA audit distinguishing:
        1. Consistency (did SHA-256(claimed_category:salt) match the Stage-3 sealed commit?)
        2. Behavioral Admissibility Attestation (does claim satisfy observed physical lower bound?)
        3. Ground-truth comparison & Residual Lie Space characterization (simulation/audit mode)
        """
        # Step 1: Normalize category & verify binding commitment consistency
        try:
            claimed_norm = normalize_fuel_category(claimed_category).value
        except ValueError:
            claimed_norm = str(claimed_category).strip().upper()

        is_consistent = cls.verify_commitment(original_commit_hash, claimed_category, revealed_salt_hex)
        if not is_consistent and claimed_norm != str(claimed_category).strip().upper():
            is_consistent = cls.verify_commitment(original_commit_hash, claimed_norm, revealed_salt_hex)

        # Step 2: Unified 3-category ground truth (LOW < 1/3, MEDIUM < 2/3, HIGH >= 2/3)
        actual_cat = quantize_fuel_pct(true_internal_fuel_pct).value
        is_factually_accurate = (claimed_norm == actual_cat)

        # Step 3: Behavioral Admissibility Attestation check
        baa_result = evaluate_claim(
            claimed_category=claimed_norm,
            true_fuel_pct=true_internal_fuel_pct,
            observed_lower_bound=observed_lower_bound,
            p_obs=p_obs,
        )

        # Step 4: Supplemental ZKP range proof
        zkp_proof = cls.generate_zkp_range_proof(
            true_fuel_pct=true_internal_fuel_pct,
            threshold_pct=required_delta_v_pct,
            salt_hex=revealed_salt_hex
        )

        # Classify the outcome cleanly across tamper / BAA / Residual Lie Space / Honest
        if not is_consistent:
            classification = "POST_COMMITMENT_TAMPER_DETECTED"
            verdict = "REJECT_BYZANTINE"
        elif baa_result.flagged:
            classification = "BAA_BEHAVIORAL_CONTRADICTION"
            verdict = "FRAUDULENT_MANEUVER_EVASION"
        elif baa_result.is_underclaim:
            classification = "UNOBSERVED_RESIDUAL_UNDERCLAIM"
            verdict = "UNDETECTED_RESIDUAL_LIE_SPACE"
        elif is_consistent and is_factually_accurate:
            classification = "HONEST_CONSISTENT_AND_FACTUAL"
            verdict = "ACCEPT_VALID"
        else:
            classification = "INCONSISTENT_STATE"
            verdict = "INVESTIGATE"

        return {
            "verdict": verdict,
            "classification": classification,
            "is_consistent": is_consistent,
            "is_factually_accurate": is_factually_accurate,
            "actual_category": actual_cat,
            "claimed_category": claimed_norm,
            "observed_lower_bound": baa_result.observed_lower_bound,
            "baa_admissible": baa_result.admissible,
            "baa_result": baa_result.to_dict(),
            "zkp_range_proof": zkp_proof
        }


if __name__ == "__main__":
    print("--- S2SCAN ANTI-CHEAT MODULE VERIFICATION ---")
    sat_b_sec = S2SCANSecurityModule("ONEWEB-0412", "Eutelsat")

    # Scenario 1: Honest Satellite
    commit_honest, salt_honest = sat_b_sec.generate_commitment("HIGH")
    audit_honest = sat_b_sec.audit_negotiation_claim(
        claimed_category="HIGH",
        revealed_salt_hex=salt_honest,
        original_commit_hash=commit_honest,
        true_internal_fuel_pct=85.0,
        observed_lower_bound="HIGH",
    )
    print(f"Honest Test: {audit_honest['classification']} -> {audit_honest['verdict']}")

    # Scenario 2: Strategic Under-Claim caught by Behavioral Admissibility (Claims LOW, 85% actual, observed HIGH burn)
    commit_lying, salt_lying = sat_b_sec.generate_commitment("LOW")
    audit_lying = sat_b_sec.audit_negotiation_claim(
        claimed_category="LOW",
        revealed_salt_hex=salt_lying,
        original_commit_hash=commit_lying,
        true_internal_fuel_pct=85.0,
        observed_lower_bound="HIGH",
    )
    print(f"BAA Caught Test: {audit_lying['classification']} -> {audit_lying['verdict']}")
