"""
S2SCAN Signed Space Registry Attestation Authority (Section 6.4).

Enforces cryptographic attestation of non-fuel fairness attributes
(mission_priority, is_formation, formation_coupling_multiplier, recovery_cost,
is_geo, has_itu_constraint, is_crewed, is_defunct) using Ed25519 certificates
so a satellite cannot inflate non-fuel terms to evade manoeuvres.
"""

from __future__ import annotations

from typing import Any, Dict, Optional

try:
    from backend.anti_cheat_crypto import S2SCANSecurityModule
except ImportError:
    from anti_cheat_crypto import S2SCANSecurityModule


class RegistryAttestationAuthority:
    """Issues and verifies Ed25519-signed attribute certificates for spacecraft."""

    def __init__(self, authority_id: str = "ITU-SPACE-REGISTRY-ROOT-2026"):
        self.authority_id = authority_id
        self._signer = S2SCANSecurityModule(authority_id, "ITU-SSA-Registry")

    @property
    def public_key_hex(self) -> str:
        return self._signer.public_key_hex

    def issue_certificate(
        self,
        satellite_id: str,
        operator_id: str = "Operator",
        mission_priority: int = 5,
        is_formation: bool = False,
        formation_coupling_multiplier: float = 1.0,
        recovery_cost: float = 0.35,
        is_geo: bool = False,
        has_itu_constraint: bool = False,
        is_crewed: bool = False,
        is_defunct: bool = False,
    ) -> Dict[str, Any]:
        payload = {
            "authority_id": self.authority_id,
            "satellite_id": satellite_id,
            "operator_id": operator_id,
            "mission_priority": int(mission_priority),
            "is_formation": bool(is_formation),
            "formation_coupling_multiplier": round(float(formation_coupling_multiplier), 4),
            "recovery_cost": round(float(recovery_cost), 4),
            "is_geo": bool(is_geo),
            "has_itu_constraint": bool(has_itu_constraint),
            "is_crewed": bool(is_crewed),
            "is_defunct": bool(is_defunct),
        }
        signature_hex = self._signer.sign_payload(payload)
        return {
            "payload": payload,
            "signature_hex": signature_hex,
            "authority_public_key": self.public_key_hex,
        }

    @staticmethod
    def verify_certificate(
        certificate: Optional[Dict[str, Any]],
        expected_authority_pk: Optional[str] = None,
        claimed_overrides: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        defaults = {
            "mission_priority": 5,
            "is_formation": False,
            "formation_coupling_multiplier": 1.0,
            "recovery_cost": 0.35,
            "is_geo": False,
            "has_itu_constraint": False,
            "is_crewed": False,
            "is_defunct": False,
        }
        if not certificate or "payload" not in certificate or "signature_hex" not in certificate:
            return {
                "attested": False,
                "tamper_detected": bool(claimed_overrides),
                "reason": "MISSING_REGISTRY_CERTIFICATE (clamped to unprivileged baseline)",
                "attributes": defaults,
            }

        payload = certificate["payload"]
        sig_hex = certificate["signature_hex"]
        pub_key = expected_authority_pk or certificate.get("authority_public_key", "")
        sig_ok = S2SCANSecurityModule.verify_payload_signature(payload, sig_hex, pub_key)

        if not sig_ok:
            return {
                "attested": False,
                "tamper_detected": True,
                "reason": "INVALID_REGISTRY_SIGNATURE (forged non-fuel claims rejected)",
                "attributes": defaults,
            }

        attested_attrs = {k: payload.get(k, defaults[k]) for k in defaults}
        tamper_mismatch = False
        if claimed_overrides:
            for k, val in claimed_overrides.items():
                if k in attested_attrs and val is not None and attested_attrs[k] != val:
                    tamper_mismatch = True
                    break

        return {
            "attested": True,
            "tamper_detected": tamper_mismatch,
            "reason": (
                "UNATTESTED_OVERRIDE_IGNORED (clamped to signed ITU Registry attributes)"
                if tamper_mismatch
                else f"VERIFIED_BY_{payload.get('authority_id', 'REGISTRY')}"
            ),
            "authority_id": payload.get("authority_id"),
            "signature_preview": sig_hex[:24] + "...",
            "attributes": attested_attrs,
        }


DEFAULT_REGISTRY = RegistryAttestationAuthority()
