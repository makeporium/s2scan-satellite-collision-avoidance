"""
S2SCAN Local & Persistent Peer Reputation Engine (Section 5.7.4 & 6.5).

Maintains pairwise trust scores and infraction strike counters across repeated
conjunction encounters. Supports SQLite persistence across restarts and
Ed25519-signed gossip snapshots for decentralized peer synchronization.
"""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Tuple


DEFAULT_STRIKES_THRESHOLD = 5
DEFAULT_REP_PENALTY_WEIGHT = 0.60


@dataclass
class PeerReputationRecord:
    satellite_id: str
    strikes: int = 0
    encounters: int = 0
    verified_lies: int = 0
    false_flags: int = 0
    comms_drops: int = 0
    trust_score: float = 1.0
    flagged: bool = False
    last_event: str = "INITIALIZED"

    def to_dict(self) -> Dict[str, Any]:
        return {
            "satellite_id": self.satellite_id,
            "strikes": self.strikes,
            "encounters": self.encounters,
            "verified_lies": self.verified_lies,
            "false_flags": self.false_flags,
            "comms_drops": self.comms_drops,
            "trust_score": round(self.trust_score, 4),
            "flagged": self.flagged,
            "last_event": self.last_event,
        }


@dataclass
class SignedIncidentLog:
    sequence: int
    encounter_id: str
    satellite_id: str
    event_type: str
    admissible: bool
    strikes_after: int
    trust_after: float
    details: str
    signature_hex: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        return {
            "sequence": self.sequence,
            "encounter_id": self.encounter_id,
            "satellite_id": self.satellite_id,
            "event_type": self.event_type,
            "admissible": self.admissible,
            "strikes_after": self.strikes_after,
            "trust_after": round(self.trust_after, 4),
            "details": self.details,
            "signature_hex": self.signature_hex,
        }


class ReputationTracker:
    """Tracks peer trust, strikes, SQLite persistence, and signed gossip sync."""

    def __init__(
        self,
        strikes_threshold: int = DEFAULT_STRIKES_THRESHOLD,
        persist_path: Optional[str] = None,
    ):
        self.strikes_threshold = max(1, int(strikes_threshold))
        self.persist_path = persist_path
        self.peers: Dict[str, PeerReputationRecord] = {}
        self.incident_logs: List[SignedIncidentLog] = []
        self._seq = 0
        if self.persist_path:
            self._init_db()
            self._load_from_db()

    def _connect(self) -> sqlite3.Connection:
        return sqlite3.connect(self.persist_path)  # type: ignore[arg-type]

    def _init_db(self) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS peer_reputation (
                    satellite_id TEXT PRIMARY KEY,
                    strikes INTEGER NOT NULL,
                    encounters INTEGER NOT NULL,
                    verified_lies INTEGER NOT NULL,
                    false_flags INTEGER NOT NULL,
                    comms_drops INTEGER NOT NULL,
                    trust_score REAL NOT NULL,
                    flagged INTEGER NOT NULL,
                    last_event TEXT NOT NULL
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS incident_logs (
                    sequence INTEGER PRIMARY KEY,
                    encounter_id TEXT NOT NULL,
                    satellite_id TEXT NOT NULL,
                    event_type TEXT NOT NULL,
                    admissible INTEGER NOT NULL,
                    strikes_after INTEGER NOT NULL,
                    trust_after REAL NOT NULL,
                    details TEXT NOT NULL,
                    signature_hex TEXT
                )
                """
            )

    def _load_from_db(self) -> None:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT satellite_id, strikes, encounters, verified_lies, false_flags, comms_drops, trust_score, flagged, last_event FROM peer_reputation"
            ).fetchall()
            for r in rows:
                self.peers[r[0]] = PeerReputationRecord(
                    satellite_id=r[0],
                    strikes=r[1],
                    encounters=r[2],
                    verified_lies=r[3],
                    false_flags=r[4],
                    comms_drops=r[5],
                    trust_score=float(r[6]),
                    flagged=bool(r[7]),
                    last_event=r[8],
                )

            log_rows = conn.execute(
                "SELECT sequence, encounter_id, satellite_id, event_type, admissible, strikes_after, trust_after, details, signature_hex FROM incident_logs ORDER BY sequence ASC"
            ).fetchall()
            for lr in log_rows:
                self.incident_logs.append(
                    SignedIncidentLog(
                        sequence=lr[0],
                        encounter_id=lr[1],
                        satellite_id=lr[2],
                        event_type=lr[3],
                        admissible=bool(lr[4]),
                        strikes_after=lr[5],
                        trust_after=float(lr[6]),
                        details=lr[7],
                        signature_hex=lr[8],
                    )
                )
            if self.incident_logs:
                self._seq = self.incident_logs[-1].sequence

    def _save_peer(self, rec: PeerReputationRecord) -> None:
        if not self.persist_path:
            return
        with self._connect() as conn:
            conn.execute(
                """
                INSERT OR REPLACE INTO peer_reputation
                (satellite_id, strikes, encounters, verified_lies, false_flags, comms_drops, trust_score, flagged, last_event)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    rec.satellite_id,
                    rec.strikes,
                    rec.encounters,
                    rec.verified_lies,
                    rec.false_flags,
                    rec.comms_drops,
                    rec.trust_score,
                    int(rec.flagged),
                    rec.last_event,
                ),
            )

    def _save_log(self, entry: SignedIncidentLog) -> None:
        if not self.persist_path:
            return
        with self._connect() as conn:
            conn.execute(
                """
                INSERT OR REPLACE INTO incident_logs
                (sequence, encounter_id, satellite_id, event_type, admissible, strikes_after, trust_after, details, signature_hex)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    entry.sequence,
                    entry.encounter_id,
                    entry.satellite_id,
                    entry.event_type,
                    int(entry.admissible),
                    entry.strikes_after,
                    entry.trust_after,
                    entry.details,
                    entry.signature_hex,
                ),
            )

    def get_peer(self, satellite_id: str) -> PeerReputationRecord:
        if satellite_id not in self.peers:
            self.peers[satellite_id] = PeerReputationRecord(satellite_id=satellite_id)
        return self.peers[satellite_id]

    def set_peer_trust(
        self,
        satellite_id: str,
        trust_score: Optional[float] = None,
        strikes: Optional[int] = None,
    ) -> PeerReputationRecord:
        rec = self.get_peer(satellite_id)
        if trust_score is not None:
            rec.trust_score = round(max(0.0, min(1.0, float(trust_score))), 6)
        if strikes is not None:
            rec.strikes = max(0, int(strikes))
            if trust_score is None:
                rec.trust_score = round(max(0.0, 1.0 - (rec.strikes / self.strikes_threshold)), 6)
        elif trust_score is not None:
            rec.strikes = max(0, int(round((1.0 - rec.trust_score) * self.strikes_threshold)))
        rec.flagged = rec.strikes >= self.strikes_threshold or rec.trust_score <= 0.05
        rec.last_event = "STATE_CONFIGURED"
        self._save_peer(rec)
        return rec

    def record_outcome(
        self,
        satellite_id: str,
        admissible: bool,
        was_corroborated: bool = False,
        was_false_accusation: bool = False,
        comms_dropped: bool = False,
        encounter_id: str = "SIM_ENCOUNTER",
        details: str = "",
        signer: Any = None,
    ) -> PeerReputationRecord:
        rec = self.get_peer(satellite_id)
        rec.encounters += 1

        if not admissible:
            rec.strikes += 1
            rec.verified_lies += 1
            if was_false_accusation:
                rec.false_flags += 1
            rec.trust_score = round(max(0.0, rec.trust_score - (1.0 / self.strikes_threshold)), 6)
            event_type = "BAA_STRIKE_RECORDED"
        elif comms_dropped:
            rec.comms_drops += 1
            rec.trust_score = round(max(0.0, rec.trust_score - 0.10), 6)
            event_type = "COMMS_DROP_LOGGED"
        else:
            if was_corroborated:
                rec.trust_score = round(min(1.0, rec.trust_score + 0.02), 6)
                event_type = "CORROBORATED_HONEST"
            else:
                event_type = "UNCONTRADICTED_ENCOUNTER"

        rec.flagged = rec.strikes >= self.strikes_threshold or rec.trust_score <= 0.05
        rec.last_event = event_type
        self._save_peer(rec)

        self._seq += 1
        sig = None
        log_payload = {
            "sequence": self._seq,
            "encounter_id": encounter_id,
            "satellite_id": satellite_id,
            "event_type": event_type,
            "admissible": admissible,
            "strikes": rec.strikes,
            "trust": round(rec.trust_score, 4),
        }
        if signer is not None and hasattr(signer, "sign_payload"):
            sig = signer.sign_payload(log_payload)

        entry = SignedIncidentLog(
            sequence=self._seq,
            encounter_id=encounter_id,
            satellite_id=satellite_id,
            event_type=event_type,
            admissible=admissible,
            strikes_after=rec.strikes,
            trust_after=rec.trust_score,
            details=details or event_type,
            signature_hex=sig,
        )
        self.incident_logs.append(entry)
        self._save_log(entry)
        return rec

    def export_signed_snapshot(self, signer: Any, node_id: str = "NODE_LOCAL") -> Dict[str, Any]:
        """Exports a cryptographically signed peer reputation snapshot for decentralized gossip sync."""
        payload = {
            "node_id": node_id,
            "sequence": self._seq,
            "peers": {k: v.to_dict() for k, v in self.peers.items()},
        }
        sig = signer.sign_payload(payload)
        return {
            "payload": payload,
            "signature_hex": sig,
            "public_key_hex": signer.public_key_hex,
        }

    def merge_peer_snapshot(self, snapshot: Dict[str, Any]) -> Dict[str, Any]:
        """Verifies Ed25519 signature and merges remote peer strikes monotonically."""
        try:
            from backend.anti_cheat_crypto import S2SCANSecurityModule
        except ImportError:
            from anti_cheat_crypto import S2SCANSecurityModule

        payload = snapshot.get("payload", {})
        sig = snapshot.get("signature_hex", "")
        pk = snapshot.get("public_key_hex", "")
        if not S2SCANSecurityModule.verify_payload_signature(payload, sig, pk):
            return {"merged": False, "reason": "INVALID_GOSSIP_SIGNATURE"}

        updated = 0
        for sat_id, remote in payload.get("peers", {}).items():
            local = self.get_peer(sat_id)
            r_strikes = int(remote.get("strikes", 0))
            r_trust = float(remote.get("trust_score", 1.0))
            if r_strikes > local.strikes or r_trust < local.trust_score:
                local.strikes = max(local.strikes, r_strikes)
                local.verified_lies = max(local.verified_lies, int(remote.get("verified_lies", 0)))
                local.encounters = max(local.encounters, int(remote.get("encounters", 0)))
                local.trust_score = round(min(local.trust_score, r_trust), 6)
                local.flagged = local.strikes >= self.strikes_threshold or local.trust_score <= 0.05
                local.last_event = f"GOSSIP_SYNC_{payload.get('node_id', 'PEER')}"
                self._save_peer(local)
                updated += 1
        return {"merged": True, "peers_updated": updated}

    def compute_fairness_penalty(
        self,
        satellite_id: str,
        trust_override: Optional[float] = None,
        rep_penalty_weight: float = DEFAULT_REP_PENALTY_WEIGHT,
    ) -> float:
        rec = self.get_peer(satellite_id)
        trust = max(0.0, min(1.0, float(trust_override if trust_override is not None else rec.trust_score)))
        return round(float(rep_penalty_weight) * (1.0 - trust), 6)

    def apply_fairness_penalty(
        self,
        satellite_id: str,
        base_weight: float,
        trust_override: Optional[float] = None,
        rep_penalty_weight: float = DEFAULT_REP_PENALTY_WEIGHT,
    ) -> Tuple[float, float]:
        penalty = self.compute_fairness_penalty(
            satellite_id=satellite_id,
            trust_override=trust_override,
            rep_penalty_weight=rep_penalty_weight,
        )
        effective = max(0.0, round(float(base_weight) - penalty, 6))
        return effective, penalty

    def reset(self) -> None:
        self.peers.clear()
        self.incident_logs.clear()
        self._seq = 0
        if self.persist_path:
            with self._connect() as conn:
                conn.execute("DELETE FROM peer_reputation")
                conn.execute("DELETE FROM incident_logs")

    def to_dict(self) -> Dict[str, Any]:
        return {
            "persistent_sqlite": bool(self.persist_path),
            "strikes_threshold": self.strikes_threshold,
            "peers": {k: v.to_dict() for k, v in self.peers.items()},
            "incident_logs": [entry.to_dict() for entry in self.incident_logs[-20:]],
        }
