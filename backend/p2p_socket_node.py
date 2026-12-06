"""
S2SCAN Live Dual-Process UDP Socket Daemon & Safe-Abort Link Simulator.

Implements genuine UDP loopback socket framing (CCSDS binary S2SCANPacket),
Ed25519 signature verification per packet, Stage-3 sealed SHA-256 commitments
without plaintext category leaks, Stage-4 envelope reveal + BAA attestation,
and configurable packet loss / timeout testing driving Safe-Abort Cases 1-4.
"""

import argparse
import json
import os
import random
import socket
import sys
import threading
import time
from typing import Any, Dict, List, Optional, Tuple

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

try:
    from backend.packet_codec import S2SCANPacket
    from backend.anti_cheat_crypto import S2SCANSecurityModule
    from backend.behavioral_admissibility import evaluate_claim, quantize_fuel_pct
    from backend.game_theory_engine import S2SCANGIMEngine
    from backend.safe_abort import evaluate_safe_abort
except ImportError:
    from packet_codec import S2SCANPacket
    from anti_cheat_crypto import S2SCANSecurityModule
    from behavioral_admissibility import evaluate_claim, quantize_fuel_pct
    from game_theory_engine import S2SCANGIMEngine
    from safe_abort import evaluate_safe_abort


class S2SCANSocketNode:
    """Independent UDP loopback flight node transmitting signed S2SCAN binary frames."""

    def __init__(
        self,
        node_id: str,
        sat_name: str,
        operator: str,
        local_port: int,
        peer_port: int,
        fuel_pct: float = 80.0,
        timeout_s: float = 1.0,
        drop_rate: float = 0.0,
        rng_seed: Optional[int] = None,
    ):
        self.node_id = node_id
        self.sat_name = sat_name
        self.operator = operator
        self.peer_ip = "127.0.0.1"
        self.peer_port = peer_port
        self.fuel_pct = fuel_pct
        self.drop_rate = max(0.0, min(1.0, float(drop_rate)))
        self._rng = random.Random(rng_seed)

        self.sec = S2SCANSecurityModule(sat_name, operator)
        self.gim = S2SCANGIMEngine(tca_seconds=94.0, lambda_urgency=15.0)
        self.peer_public_key: Optional[str] = None

        self.sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self.sock.bind(("127.0.0.1", int(local_port)))
        self.local_port = self.sock.getsockname()[1]
        self.sock.settimeout(float(timeout_s))

        self.running = True
        self.seq = 0
        self.dropped_tx_count = 0
        self.logs: List[Dict[str, Any]] = []

    def log(self, event_type: str, message: str, packet_hex: str = "", byte_len: int = 0) -> None:
        timestamp = time.strftime("%H:%M:%S") + f".{int(time.time() * 1000) % 1000:03d}"
        entry = {
            "timestamp": timestamp,
            "node": self.node_id,
            "satellite": self.sat_name,
            "port": self.local_port,
            "event": event_type,
            "message": message,
            "hex_preview": (packet_hex[:32] + "...") if packet_hex else "",
            "bytes": byte_len,
        }
        self.logs.append(entry)

    def create_and_send(
        self,
        msg_type: str,
        payload: Dict[str, Any],
        force_drop: bool = False,
    ) -> bool:
        """Signs, serializes, and transmits a binary S2SCAN frame unless simulated drop fires."""
        self.seq += 1
        sig = self.sec.sign_payload(payload)
        pkt = S2SCANPacket(
            msg_type=msg_type,
            sender_id=self.sat_name,
            receiver_id="PEER",
            session_id=f"SESS_{self.local_port}_{self.peer_port}",
            sequence_num=self.seq,
            payload=payload,
            signature_hex=sig,
        )
        data_bytes = pkt.serialize()
        hex_dump = data_bytes.hex()

        if force_drop or (self.drop_rate > 0.0 and self._rng.random() < self.drop_rate):
            self.dropped_tx_count += 1
            self.log(
                f"DROP_{msg_type}",
                f"Simulated ISL link drop on {msg_type} ({len(data_bytes)} bytes lost to :{self.peer_port})",
                hex_dump,
                len(data_bytes),
            )
            return False

        self.sock.sendto(data_bytes, (self.peer_ip, self.peer_port))
        self.log(
            f"TX_{msg_type}",
            f"Sent {len(data_bytes)} bytes to :{self.peer_port}",
            hex_dump,
            len(data_bytes),
        )
        return True

    def receive_packet(self, verify_sig: bool = True) -> Dict[str, Any]:
        try:
            data, addr = self.sock.recvfrom(4096)
            pkt, err = S2SCANPacket.deserialize(data)
            if err or pkt is None:
                self.log("RX_ERROR", f"Decode error: {err}")
                return {"success": False, "reason": err}

            sig_valid = True
            if verify_sig and self.peer_public_key and pkt.msg_type not in ("CONJUNCTION_ALERT", "AUTH_REQUEST", "AUTH_RESPONSE"):
                sig_valid = S2SCANSecurityModule.verify_payload_signature(
                    pkt.payload, pkt.signature_hex, self.peer_public_key
                )
                if not sig_valid:
                    self.log("RX_SIG_INVALID", f"Ed25519 signature verification FAILED on {pkt.msg_type}")
                    return {"success": False, "reason": "INVALID_ED25519_SIGNATURE"}

            hex_dump = data.hex()
            self.log(
                f"RX_{pkt.msg_type}",
                f"Received {len(data)} bytes from :{addr[1]} (Seq #{pkt.sequence_num}, SigValid={sig_valid})",
                hex_dump,
                len(data),
            )
            return {
                "success": True,
                "msg_type": pkt.msg_type,
                "sender": pkt.sender_id,
                "payload": pkt.payload,
                "signature_hex": pkt.signature_hex,
                "signature_valid": sig_valid,
                "bytes": len(data),
                "hex": hex_dump,
            }
        except socket.timeout:
            self.log("TIMEOUT", f"ISL link timeout waiting on :{self.peer_port}")
            return {"success": False, "reason": "TIMEOUT"}
        except Exception as exc:
            self.log("RX_ERROR", f"Socket error: {exc}")
            return {"success": False, "reason": str(exc)}

    def close(self) -> None:
        self.running = False
        try:
            self.sock.close()
        except Exception:
            pass


def _reserve_ephemeral_pair() -> Tuple[socket.socket, socket.socket, int, int]:
    """Binds two ephemeral UDP sockets on 127.0.0.1 so concurrent API/test runs never collide."""
    s1 = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    s1.bind(("127.0.0.1", 0))
    s2 = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    s2.bind(("127.0.0.1", 0))
    return s1, s2, s1.getsockname()[1], s2.getsockname()[1]


def run_socket_exchange_simulation(
    drop_rate: float = 0.0,
    drop_stage: Optional[int] = None,
    fallback_mode: str = "safe_abort",
    mutual_burn_m: float = 1.0,
    observed_burn_b: bool = False,
    b_lies: bool = False,
    p_obs: float = 0.5,
    sat_a_fuel_pct: float = 82.0,
    sat_b_fuel_pct: float = 25.0,
    inclination_a_deg: float = 53.0,
    inclination_b_deg: float = 87.9,
    seed: int = 42,
    use_fixed_ports: bool = False,
) -> Dict[str, Any]:
    """
    Runs a live bilateral S2SCAN UDP socket exchange over loopback with:
      - Real Ed25519 signature exchange & verification
      - Sealed SHA-256 commitments in Stage 3 (no plaintext category leak)
      - Reveal + SHA-256 verify + BAA attestation in Stage 4
      - Configurable drop rate / stage fault injection triggering Safe-Abort
    """
    if use_fixed_ports:
        port_a, port_b = 9001, 9002
    else:
        tmp1, tmp2, port_a, port_b = _reserve_ephemeral_pair()
        tmp1.close()
        tmp2.close()

    timeout_s = 0.35
    node_a = S2SCANSocketNode("NODE_A", "STARLINK-3104", "SpaceX", port_a, port_b, sat_a_fuel_pct, timeout_s, drop_rate, seed)
    node_b = S2SCANSocketNode("NODE_B", "ONEWEB-0412", "Eutelsat OneWeb", port_b, port_a, sat_b_fuel_pct, timeout_s, drop_rate, seed + 1)

    true_cat_a = quantize_fuel_pct(sat_a_fuel_pct).value
    true_cat_b = quantize_fuel_pct(sat_b_fuel_pct).value
    claimed_cat_a = true_cat_a
    claimed_cat_b = "LOW" if b_lies else true_cat_b

    honest_wa = S2SCANGIMEngine.calculate_fairness_weight(fuel_remaining_pct=sat_a_fuel_pct, fuel_category=true_cat_a)
    honest_wb = S2SCANGIMEngine.calculate_fairness_weight(fuel_remaining_pct=sat_b_fuel_pct, fuel_category=true_cat_b)
    honest_mover = S2SCANGIMEngine.resolve_fairness_comparison(node_a.sat_name, node_b.sat_name, honest_wa, honest_wb)["assigned_mover"]

    shared_state: Dict[str, Any] = {
        "stage_reached": 1,
        "protocol_status": "CONVERGED_SAFE",
        "stage3_plaintext_leaked": False,
        "baa_result": None,
        "safe_abort": None,
        "committed_mover": None,
        "signed_agreement_mover": None,
        "aborted": False,
    }

    def responder_loop():
        node_b.log("LISTENING", f"Bound UDP :{node_b.local_port} peer :{node_b.peer_port}")
        commit_b, salt_b = node_b.sec.generate_commitment(claimed_cat_b)

        # Stage 1
        p1 = node_b.receive_packet(verify_sig=False)
        if not p1["success"]:
            shared_state["aborted"] = True
            return
        node_b.create_and_send("CONJUNCTION_ALERT", {"status": "CONFIRMED", "tca_s": 94.0})

        # Stage 2 Auth
        p2 = node_b.receive_packet(verify_sig=False)
        if not p2["success"]:
            shared_state["aborted"] = True
            return
        node_b.peer_public_key = p2["payload"].get("public_key")
        if not S2SCANSecurityModule.verify_payload_signature(p2["payload"], p2["signature_hex"], node_b.peer_public_key):
            node_b.log("AUTH_FAIL", "Peer Ed25519 signature check failed!")
            shared_state["aborted"] = True
            return
        node_b.create_and_send(
            "AUTH_RESPONSE",
            {"public_key": node_b.sec.public_key_hex, "nonce_echo": p2["payload"].get("nonce"), "nonce_b": "0x3d7b4201"},
        )

        # Stage 3 Sealed Commit (NO plaintext category)
        p3 = node_b.receive_packet()
        if not p3["success"]:
            shared_state["aborted"] = True
            return
        if "fuel_category" in p3["payload"] and p3["payload"]["fuel_category"] in ("LOW", "MEDIUM", "HIGH"):
            shared_state["stage3_plaintext_leaked"] = True
        drop3 = drop_stage == 3
        node_b.create_and_send(
            "STATE_EXCHANGE",
            {"sealed_commitment_only": True, "commitment_hash": commit_b, "mobility_constrained": False},
            force_drop=drop3,
        )

        # Stage 4 Reveal + BAA + Proposal
        p4 = node_b.receive_packet()
        if not p4["success"]:
            shared_state["aborted"] = True
            return
        drop4 = drop_stage == 4
        node_b.create_and_send(
            "COMMIT_SALT_REVEAL",
            {"revealed_category": claimed_cat_b, "secret_salt": salt_b},
            force_drop=drop4,
        )

        p4b = node_b.receive_packet()
        if not p4b["success"]:
            shared_state["aborted"] = True
            return
        proposed_mover = p4b["payload"].get("assigned_mover", honest_mover)
        node_b.create_and_send("PROPOSAL_ACCEPT", {"assigned_mover": proposed_mover, "agreement_hash": "0x9c42b10a44ef"})

        # Stage 5 Signed Decision Lock
        p5 = node_b.receive_packet()
        if not p5["success"]:
            shared_state["aborted"] = True
            return
        node_b.create_and_send("CONSENSUS_LOCK", {"assigned_mover": proposed_mover, "dual_signed": True}, force_drop=(drop_stage == 5))

        # Stage 6 Execute Confirm
        p6 = node_b.receive_packet()
        if p6["success"]:
            node_b.create_and_send("THRUSTER_CONFIRM", {"status": "COURSE_HOLD_ACTIVE", "safety_verified": True})

    t_b = threading.Thread(target=responder_loop, daemon=True)
    t_b.start()
    time.sleep(0.05)

    try:
        commit_a, salt_a = node_a.sec.generate_commitment(claimed_cat_a)

        # Stage 1
        if not node_a.create_and_send("CONJUNCTION_ALERT", {"tca_s": 94.0, "miss_dist_m": 142.0, "pc": "1.84e-3"}, force_drop=(drop_stage == 1)):
            raise TimeoutError("Link drop during Stage 1 Discover")
        r1 = node_a.receive_packet(verify_sig=False)
        if not r1["success"]:
            raise TimeoutError(r1["reason"])
        shared_state["stage_reached"] = 2

        # Stage 2
        if not node_a.create_and_send("AUTH_REQUEST", {"public_key": node_a.sec.public_key_hex, "nonce": "0x8fa3910c"}, force_drop=(drop_stage == 2)):
            raise TimeoutError("Link drop during Stage 2 Authenticate")
        r2 = node_a.receive_packet(verify_sig=False)
        if not r2["success"]:
            raise TimeoutError(r2["reason"])
        node_a.peer_public_key = r2["payload"].get("public_key")
        if not S2SCANSecurityModule.verify_payload_signature(r2["payload"], r2["signature_hex"], node_a.peer_public_key):
            raise ValueError("INVALID_PEER_AUTH_SIGNATURE")
        shared_state["stage_reached"] = 3

        # Stage 3 Sealed Commitment Only
        if not node_a.create_and_send("STATE_EXCHANGE", {"sealed_commitment_only": True, "commitment_hash": commit_a, "mobility_constrained": False}):
            raise TimeoutError("Link drop during Stage 3 Sealed Exchange")
        r3 = node_a.receive_packet()
        if not r3["success"]:
            raise TimeoutError(r3["reason"])
        commit_b_received = r3["payload"]["commitment_hash"]

        # Stage 4 Reveal + Verify + BAA
        node_a.create_and_send("COMMIT_SALT_REVEAL", {"revealed_category": claimed_cat_a, "secret_salt": salt_a})
        r4 = node_a.receive_packet()
        if not r4["success"]:
            raise TimeoutError(r4["reason"])
        rev_cat_b = r4["payload"]["revealed_category"]
        rev_salt_b = r4["payload"]["secret_salt"]

        if not S2SCANSecurityModule.verify_commitment(commit_b_received, rev_cat_b, rev_salt_b):
            raise ValueError("STAGE4_COMMITMENT_MISMATCH")

        lb_b = true_cat_b if observed_burn_b else None
        baa_b = evaluate_claim(rev_cat_b, sat_b_fuel_pct, observed_lower_bound=lb_b, p_obs=p_obs)
        shared_state["baa_result"] = baa_b.to_dict()

        wa = S2SCANGIMEngine.calculate_fairness_weight(fuel_remaining_pct=sat_a_fuel_pct, fuel_category=claimed_cat_a)
        wb = S2SCANGIMEngine.calculate_fairness_weight(
            fuel_remaining_pct=sat_b_fuel_pct,
            fuel_category=baa_b.effective_category,
            reputation_score=(0.6 if baa_b.flagged else 1.0),
        )
        res_comp = S2SCANGIMEngine.resolve_fairness_comparison(
            node_a.sat_name, node_b.sat_name, wa, wb, flagged_b=baa_b.flagged
        )
        committed_mover = res_comp["assigned_mover"]
        shared_state["committed_mover"] = committed_mover
        shared_state["stage_reached"] = 4

        node_a.create_and_send(
            "MANEUVER_PROPOSAL",
            {"assigned_mover": committed_mover, "w_a": wa["total_weight"], "w_b": wb["total_weight"]},
        )
        r4b = node_a.receive_packet()
        if not r4b["success"]:
            raise TimeoutError(r4b["reason"])

        # Stage 5 Consensus Decision Lock
        shared_state["stage_reached"] = 5
        node_a.create_and_send("CONSENSUS_LOCK", {"assigned_mover": committed_mover, "delta_v": 0.45})
        r5 = node_a.receive_packet()
        if not r5["success"]:
            raise TimeoutError(r5["reason"])
        shared_state["signed_agreement_mover"] = committed_mover

        # Stage 6 Execute Verify
        shared_state["stage_reached"] = 6
        node_a.create_and_send("THRUSTER_CONFIRM", {"assigned_mover": committed_mover, "delta_v": 0.45})
        r6 = node_a.receive_packet()
        if not r6["success"]:
            raise TimeoutError(r6["reason"])
        node_a.log("BURN_EXECUTION", f"Dual Ed25519 commit verified. {committed_mover} executes manoeuvre.")

    except TimeoutError as exc:
        abort_dec = evaluate_safe_abort(
            stage_reached=shared_state["stage_reached"],
            comms_dropped=True,
            honest_mover=honest_mover,
            sat_a_id=node_a.sat_name,
            sat_b_id=node_b.sat_name,
            fallback_mode=fallback_mode,
            mutual_burn_m=mutual_burn_m,
            signed_agreement_mover=shared_state["signed_agreement_mover"],
            committed_mover=shared_state["committed_mover"],
            inclination_a_deg=inclination_a_deg,
            inclination_b_deg=inclination_b_deg,
        )
        shared_state["protocol_status"] = "SAFE_ABORT_FALLBACK"
        shared_state["safe_abort"] = abort_dec.to_dict()
        node_a.log("SAFE_ABORT", f"{abort_dec.case_id}: {abort_dec.explanation} (Cause: {exc})")
        node_a.create_and_send("ABORT_FALLBACK", abort_dec.to_dict())

    t_b.join(timeout=1.5)

    if shared_state["safe_abort"] is None:
        nom_dec = evaluate_safe_abort(
            stage_reached=shared_state["stage_reached"],
            comms_dropped=False,
            honest_mover=honest_mover,
            sat_a_id=node_a.sat_name,
            sat_b_id=node_b.sat_name,
            fallback_mode=fallback_mode,
            mutual_burn_m=mutual_burn_m,
            signed_agreement_mover=shared_state["signed_agreement_mover"],
        )
        shared_state["safe_abort"] = nom_dec.to_dict()

    all_logs = node_a.logs + node_b.logs
    all_logs.sort(key=lambda x: x["timestamp"])
    dropped_total = node_a.dropped_tx_count + node_b.dropped_tx_count

    node_a.close()
    node_b.close()

    return {
        "nodes": [f"{node_a.sat_name}:{node_a.local_port}", f"{node_b.sat_name}:{node_b.local_port}"],
        "total_frames_exchanged": len([e for e in all_logs if str(e["event"]).startswith(("TX_", "RX_"))]),
        "frames_dropped": dropped_total,
        "protocol_status": shared_state["protocol_status"],
        "stage_reached": shared_state["stage_reached"],
        "stage3_plaintext_leaked": shared_state["stage3_plaintext_leaked"],
        "baa_result": shared_state["baa_result"],
        "safe_abort": shared_state["safe_abort"],
        "logs": all_logs,
    }


def run_automated_demo(
    drop_rate: float = 0.0,
    drop_stage: Optional[int] = None,
    fallback_mode: str = "safe_abort",
    mutual_burn_m: float = 1.0,
) -> Dict[str, Any]:
    res = run_socket_exchange_simulation(
        drop_rate=drop_rate,
        drop_stage=drop_stage,
        fallback_mode=fallback_mode,
        mutual_burn_m=mutual_burn_m,
        use_fixed_ports=True,
    )
    out_file = os.path.join(os.path.dirname(__file__), "live_p2p_trace.json")
    with open(out_file, "w") as f:
        json.dump(res, f, indent=2)
    print(f"UDP socket demo completed ({res['protocol_status']}, {res['total_frames_exchanged']} frames, dropped={res['frames_dropped']}).")
    return res


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="S2SCAN Live Dual-Process UDP Socket Node")
    parser.add_argument("--demo", action="store_true", help="Run automated bilateral demo")
    parser.add_argument("--drop-rate", type=float, default=0.0, help="Simulated UDP packet drop rate (0..1)")
    parser.add_argument("--drop-stage", type=int, default=None, help="Force a comms drop at Stage 1..5")
    parser.add_argument("--fallback-mode", type=str, default="safe_abort", choices=["safe_abort", "inclination"])
    parser.add_argument("--mutual-burn-m", type=float, default=1.0, help="Pre-commit Safe-Abort mutual burn m")
    args = parser.parse_args()
    run_automated_demo(
        drop_rate=args.drop_rate,
        drop_stage=args.drop_stage,
        fallback_mode=args.fallback_mode,
        mutual_burn_m=args.mutual_burn_m,
    )
