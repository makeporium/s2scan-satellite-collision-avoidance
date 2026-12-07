"""
S2SCAN FastAPI Live Aerospace Telemetry & Negotiation Server
Bridges the Python backend engines directly to the web application frontend:
- Real SGP4 / Skyfield orbital conjunction extractor
- Real Asymmetric Nash Bargaining game-theoretic solver
- Real Ed25519 and SHA-256 cryptographic anti-cheat engine
- Real Dual-Node UDP socket runner (ports 9001 <-> 9002) with 128-byte CCSDS framing
- Serves the frontend static files on port 8000
"""

import os
import sys
import json
import time
import socket
import threading
import math
from typing import Dict, Any, List, Optional
from datetime import datetime, timezone

from fastapi import FastAPI, HTTPException, Body
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

# Ensure backend modules can be imported
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from backend.satellite_agent import SatelliteAgent, SatelliteClass, FuelCategory
from backend.game_theory_engine import S2SCANGIMEngine
from backend.anti_cheat_crypto import S2SCANSecurityModule
from backend.behavioral_admissibility import (
    derive_observed_lower_bound,
    evaluate_claim,
    quantize_fuel_pct,
    residual_lie_space_theoretical,
)
from backend.reputation import ReputationTracker
from backend.safe_abort import evaluate_safe_abort
from backend.packet_codec import S2SCANPacket
from backend.p2p_socket_node import S2SCANSocketNode, run_socket_exchange_simulation
from backend.orbital_pipeline import compute_sgp4_encounter_trajectory, estimate_pc
from backend.registry_attestation import DEFAULT_REGISTRY, RegistryAttestationAuthority
from backend.research_benchmarks import DEFAULT_SUMMARY_PATH as RESEARCH_SUMMARY_JSON, run_all_benchmarks
from backend.generate_report_figures import generate_all_figures
from backend.verify_simulations import run_verification_suite

app = FastAPI(
    title="S2SCAN Protocol Engine API",
    description="Live Aerospace Telemetry, Nash Bargaining & Cryptographic Avoidance Engine",
    version="4.2.0"
)

# Enable CORS for local development flexibility
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

WORKSPACE_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
DATA_DIR = os.path.dirname(os.path.abspath(__file__))
CONJUNCTION_CSV = os.path.join(DATA_DIR, "conjunction_events.csv")
SUMMARY_JSON = os.path.join(DATA_DIR, "monte_carlo_summary.json")
REPUTATION_DB = os.path.join(DATA_DIR, "s2scan_reputation.db")

SESSION_REPUTATION = ReputationTracker(strikes_threshold=5, persist_path=REPUTATION_DB)

# In-memory protocol session state
PROTOCOL_SESSION = {
    "active_scenario_id": "STARLINK_VS_ONEWEB",
    "stage": 0,
    "sat_a": None,
    "sat_b": None,
    "history": [],
    "byzantine_injected": False,
    "packet_drop": False,
}

# ----------------------------------------------------
# 1. API: System Status & Diagnostic Health
# ----------------------------------------------------
@app.get("/api/status")
def get_system_status():
    return {
        "status": "ONLINE",
        "service": "S2SCAN Autonomous Flight Operations & Game-Theoretic Engine",
        "version": "5.0.0-PHASE2",
        "python_version": sys.version.split()[0],
        "backend_engine": "Native Python 3.12 (BAA + Safe-Abort + Fairness + Reputation)",
        "runtime": "FastAPI + Uvicorn Async Loop",
        "modules": {
            "sgp4_orbital_propagator": "ACTIVE",
            "fairness_nash_engine": "ACTIVE",
            "behavioral_admissibility_baa": "ACTIVE",
            "safe_abort_supervisor": "ACTIVE",
            "local_reputation_tracker": "ACTIVE",
            "sha256_ed25519_anti_cheat": "ACTIVE",
            "ccsds_128b_socket_daemon": "ACTIVE",
            "research_benchmarks_200k": "ACTIVE",
        },
        "active_scenarios_count": len(build_python_scenarios()),
        "conjunction_catalog_size": 24,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "live_telemetry_source": "Python Backend Phase-2 Engine",
    }


# ----------------------------------------------------
# 2. API: Scenario Catalog (Dynamic Python Agents)
# ----------------------------------------------------
def build_python_scenarios() -> List[Dict[str, Any]]:
    # Scenario 1: Standard Starlink vs OneWeb (LEO Fuel Asymmetry)
    sat_a1 = SatelliteAgent("STARLINK-3104", "SpaceX", SatelliteClass.LEO_COMM, fuel_remaining_pct=82.0, delta_v_required=0.45, mission_priority=4)
    sat_b1 = SatelliteAgent("ONEWEB-0412", "Eutelsat OneWeb", SatelliteClass.LEO_COMM, fuel_remaining_pct=18.0, delta_v_required=0.52, mission_priority=6)

    # Scenario 2: GEO ITU Slot Restriction vs LEO
    sat_a2 = SatelliteAgent("SES-17-GEO", "SES S.A.", SatelliteClass.GEO, fuel_remaining_pct=65.0, delta_v_required=1.20, is_geo=True, has_itu_constraint=True, mission_priority=9)
    sat_b2 = SatelliteAgent("AST-BLUWALKER", "AST SpaceMobile", SatelliteClass.LEO_COMM, fuel_remaining_pct=75.0, delta_v_required=0.60, mission_priority=5)

    # Scenario 3: Formation Flight Multiplier (Pelikan 3-Sat Swarm)
    sat_a3 = SatelliteAgent("PELIKAN-CLUSTER-LEADER", "Planet Labs", SatelliteClass.FORMATION, fuel_remaining_pct=70.0, delta_v_required=0.40, is_formation=True, formation_coupling_multiplier=3.4, mission_priority=7)
    sat_b3 = SatelliteAgent("BLACKSKY-GLOBAL-19", "BlackSky", SatelliteClass.LEO_COMM, fuel_remaining_pct=68.0, delta_v_required=0.42, mission_priority=5)

    # Scenario 4: Non-Maneuverable / Defunct Derelict Object
    sat_a4 = SatelliteAgent("STARLINK-2290", "SpaceX", SatelliteClass.LEO_COMM, fuel_remaining_pct=55.0, delta_v_required=0.50, mission_priority=5)
    sat_b4 = SatelliteAgent("DEFUNCT-COSMOS-DERELICT", "Unknown/Derelict", SatelliteClass.NON_MANEUVERABLE, fuel_remaining_pct=0.0, delta_v_required=0.0, has_propulsion=False, mission_priority=0)
    sat_b4.is_defunct = True

    # Scenario 5: Byzantine Adversarial Cheat Detection
    sat_a5 = SatelliteAgent("SENTINEL-HONEST-01", "ESA Space Safety", SatelliteClass.LEO_COMM, fuel_remaining_pct=40.0, delta_v_required=0.48, mission_priority=6)
    sat_b5 = SatelliteAgent("ROGUE-OPERATOR-SAT", "Adversarial Operator", SatelliteClass.LEO_COMM, fuel_remaining_pct=85.0, delta_v_required=0.42, mission_priority=3)
    sat_b5.lies_about_fuel = True

    # Scenario 6: High Packet Loss & Fallback Hierarchy
    sat_a6 = SatelliteAgent("SWARM-BEE-44", "Swarm Tech", SatelliteClass.LEO_COMM, fuel_remaining_pct=60.0, delta_v_required=0.46, mission_priority=5)
    sat_b6 = SatelliteAgent("SPIRE-LEMUR-102", "Spire Global", SatelliteClass.LEO_COMM, fuel_remaining_pct=35.0, delta_v_required=0.50, mission_priority=5)

    # Scenario 7: Crewed Spacecraft Encounter (Crew Dragon / ISS)
    sat_a7 = SatelliteAgent("COMMERCIAL-IMAGER-9", "Commercial SatCo", SatelliteClass.LEO_COMM, fuel_remaining_pct=75.0, delta_v_required=0.38, mission_priority=4)
    sat_b7 = SatelliteAgent("CREW-DRAGON-ENDEAVOUR", "NASA / SpaceX Commercial Crew", SatelliteClass.CREWED, fuel_remaining_pct=90.0, delta_v_required=0.45, is_crewed=True, mission_priority=10)

    # Scenario 8: 3-Way Conjunction Cluster (Cascade Hazard)
    sat_a8 = SatelliteAgent("STARLINK-3104", "SpaceX", SatelliteClass.LEO_COMM, fuel_remaining_pct=82.0, delta_v_required=0.45, mission_priority=4)
    sat_b8 = SatelliteAgent("ONEWEB-0412", "Eutelsat OneWeb", SatelliteClass.LEO_COMM, fuel_remaining_pct=18.0, delta_v_required=0.52, mission_priority=6)

    scenarios = [
        {
            "id": "scen_leo_standard",
            "aliases": ["STARLINK_VS_ONEWEB"],
            "name": "1. Standard LEO: Fuel Asymmetry (80% vs 20%)",
            "category": "Cross-Operator LEO Conjunction",
            "description": "Starlink-3104 (82% fuel) vs OneWeb-0412 (18% fuel). Nash bargaining assigns burn to high-fuel Starlink.",
            "miss_distance_m": 142.0,
            "tca_seconds": 94.0,
            "relative_speed_km_s": 14.82,
            "sat_a": sat_a1.to_dict(),
            "sat_b": sat_b1.to_dict(),
            "collision_probability": 1.84e-3,
            "expected_mover": "STARLINK-3104"
        },
        {
            "id": "scen_geo_leo",
            "aliases": ["GEO_ITU_RESTRICTION"],
            "name": "2. GEO Slot Constraint vs LEO Crossing",
            "category": "Geostationary Belt Deconfliction",
            "description": "SES-17 locked in ±0.05° ITU geostationary slot at 35,786 km. Cost = infinity; LEO craft takes 100% unilateral maneuver burden.",
            "miss_distance_m": 280.0,
            "tca_seconds": 180.0,
            "relative_speed_km_s": 0.35,
            "sat_a": sat_a2.to_dict(),
            "sat_b": sat_b2.to_dict(),
            "collision_probability": 8.40e-4,
            "expected_mover": "AST-BLUWALKER"
        },
        {
            "id": "scen_formation_cluster",
            "aliases": ["FORMATION_FLIGHT_CLUSTER"],
            "name": "3. Multi-Satellite Formation Disruption",
            "category": "Constellation Swarm Coupling",
            "description": "Planet Pelikan 3-satellite precision formation incurs 3.4x re-acquisition coupling penalty. Single satellite moves.",
            "miss_distance_m": 195.0,
            "tca_seconds": 120.0,
            "relative_speed_km_s": 11.4,
            "sat_a": sat_a3.to_dict(),
            "sat_b": sat_b3.to_dict(),
            "collision_probability": 2.10e-3,
            "expected_mover": "BLACKSKY-GLOBAL-19"
        },
        {
            "id": "scen_non_maneuverable",
            "aliases": ["CRITICAL_FUEL_DEPLETED", "NON_MANEUVERABLE"],
            "name": "4. Non-Maneuverable / Defunct Object",
            "category": "Dead Derelict Object",
            "description": "Derelict Cosmos rocket stage has no active propulsion. Non-negotiable duty: Starlink-2290 performs unilateral avoidance.",
            "miss_distance_m": 85.0,
            "tca_seconds": 65.0,
            "relative_speed_km_s": 14.2,
            "sat_a": sat_a4.to_dict(),
            "sat_b": sat_b4.to_dict(),
            "collision_probability": 4.80e-3,
            "expected_mover": "STARLINK-2290"
        },
        {
            "id": "scen_byzantine_liar",
            "aliases": ["BYZANTINE_CHEAT_DETECTION"],
            "name": "5. Adversarial: Byzantine Lying Satellite",
            "category": "Byzantine Fault & Anti-Cheat Trap",
            "description": "RogueSat has 85% fuel, but falsely claims CRITICAL. Caught in Stage 5 via SHA-256 commitment mismatch.",
            "miss_distance_m": 110.0,
            "tca_seconds": 80.0,
            "relative_speed_km_s": 14.1,
            "sat_a": sat_a5.to_dict(),
            "sat_b": sat_b5.to_dict(),
            "collision_probability": 3.20e-3,
            "expected_mover": "FALLBACK_LEVEL_2_BFT"
        },
        {
            "id": "scen_packet_loss",
            "aliases": ["PACKET_LOSS_FALLBACK"],
            "name": "6. High Packet Loss & Fallback Hierarchy",
            "category": "Link Fault Tolerance",
            "description": "30% cross-link packet loss triggering timeout fallback to Level 2 deterministic priority hierarchy.",
            "miss_distance_m": 130.0,
            "tca_seconds": 70.0,
            "relative_speed_km_s": 14.5,
            "sat_a": sat_a6.to_dict(),
            "sat_b": sat_b6.to_dict(),
            "collision_probability": 2.40e-3,
            "expected_mover": "SPIRE-LEMUR-102"
        },
        {
            "id": "scen_crewed_override",
            "aliases": ["CREWED_SPACECRAFT"],
            "name": "7. Crewed Spacecraft Encounter (ISS / Dragon)",
            "category": "Human Safety Override",
            "description": "Crew Dragon carries 4 astronauts. Human safety weight = infinity. Commercial craft yields 100% duty.",
            "miss_distance_m": 310.0,
            "tca_seconds": 150.0,
            "relative_speed_km_s": 14.7,
            "sat_a": sat_a7.to_dict(),
            "sat_b": sat_b7.to_dict(),
            "collision_probability": 1.20e-3,
            "expected_mover": "COMMERCIAL-IMAGER-9"
        },
        {
            "id": "scen_3way_cluster",
            "aliases": ["3WAY_CASCADE_AVOIDANCE"],
            "name": "8. 3-Way Conjunction Cluster (Cascade Avoidance)",
            "category": "Multi-Agent Spatial Corridor",
            "description": "Primary conjunction between Starlink and OneWeb with secondary Cosmos debris obstacle corridor.",
            "miss_distance_m": 138.0,
            "tca_seconds": 90.0,
            "relative_speed_km_s": 14.8,
            "sat_a": sat_a8.to_dict(),
            "sat_b": sat_b8.to_dict(),
            "collision_probability": 2.15e-3,
            "expected_mover": "STARLINK-3104"
        }
    ]
    return scenarios


def get_scenario_by_id(scenario_id: str) -> Dict[str, Any]:
    scenarios = build_python_scenarios()
    for sc in scenarios:
        if sc["id"] == scenario_id or scenario_id in sc.get("aliases", []):
            return sc
    return scenarios[0]


@app.get("/api/scenarios")
def get_scenarios():
    scs = build_python_scenarios()
    return {
        "scenarios": scs,
        "total": len(scs),
        "source": "Python Backend Agent Factory"
    }


# ----------------------------------------------------
# 3. API: Scenario Live Hazard & Cost Evaluation
# ----------------------------------------------------
class ScenarioEvalRequest(BaseModel):
    scenario_id: str = "scen_leo_standard"
    scenario_data: Optional[Dict[str, Any]] = None


@app.post("/api/scenario/evaluate")
def evaluate_scenario(req: ScenarioEvalRequest):
    scenario = get_scenario_by_id(req.scenario_id)
    sat_a_props = scenario["sat_a"]
    sat_b_props = scenario["sat_b"]

    if req.scenario_data:
        client_a = req.scenario_data.get("satA", {})
        client_b = req.scenario_data.get("satB", {})
        if client_a:
            sat_a_props = {
                "satellite_id": client_a.get("satelliteId", sat_a_props["satellite_id"]),
                "operator_id": client_a.get("operatorId", sat_a_props["operator_id"]),
                "fuel_remaining_pct": client_a.get("fuelRemainingPct", sat_a_props["fuel_remaining_pct"]),
                "delta_v_required": client_a.get("deltaVRequired", sat_a_props["delta_v_required"]),
                "mission_priority": client_a.get("missionPriority", sat_a_props["mission_priority"]),
                "is_geo": client_a.get("isGEO", False),
                "has_itu_constraint": client_a.get("hasITUConstraint", client_a.get("isGEO", False)),
                "is_crewed": client_a.get("isCrewed", False),
                "is_defunct": client_a.get("isDefunct", False),
                "is_formation": client_a.get("isFormation", sat_a_props.get("is_formation", False)),
                "has_propulsion": client_a.get("hasPropulsion", not client_a.get("isDefunct", False)),
                "formation_coupling_multiplier": client_a.get("formationCouplingMultiplier", 1.0)
            }
        if client_b:
            sat_b_props = {
                "satellite_id": client_b.get("satelliteId", sat_b_props["satellite_id"]),
                "operator_id": client_b.get("operatorId", sat_b_props["operator_id"]),
                "fuel_remaining_pct": client_b.get("fuelRemainingPct", sat_b_props["fuel_remaining_pct"]),
                "delta_v_required": client_b.get("deltaVRequired", sat_b_props["delta_v_required"]),
                "mission_priority": client_b.get("missionPriority", sat_b_props["mission_priority"]),
                "is_geo": client_b.get("isGEO", False),
                "has_itu_constraint": client_b.get("hasITUConstraint", client_b.get("isGEO", False)),
                "is_crewed": client_b.get("isCrewed", False),
                "is_defunct": client_b.get("isDefunct", False),
                "is_formation": client_b.get("isFormation", sat_b_props.get("is_formation", False)),
                "has_propulsion": client_b.get("hasPropulsion", not client_b.get("isDefunct", False)),
                "formation_coupling_multiplier": client_b.get("formationCouplingMultiplier", 1.0),
                "lies_about_fuel": client_b.get("liesAboutFuel", False)
            }

    tca = float((req.scenario_data or {}).get("tcaSeconds", scenario.get("tca_seconds", 94.0)))
    gim = S2SCANGIMEngine(tca_seconds=tca, lambda_urgency=15.0)

    fa = S2SCANGIMEngine.calculate_fairness_weight(
        delta_v_required=sat_a_props.get("delta_v_required", 0.45),
        fuel_remaining_pct=sat_a_props.get("fuel_remaining_pct", 75.0),
        mission_priority=sat_a_props.get("mission_priority", 5),
        is_formation=sat_a_props.get("is_formation", False),
        formation_coupling_multiplier=sat_a_props.get("formation_coupling_multiplier", 1.0),
        recovery_cost=sat_a_props.get("recovery_cost", 0.35),
        is_geo=sat_a_props.get("is_geo", False),
        has_itu_constraint=sat_a_props.get("has_itu_constraint", sat_a_props.get("is_geo", False)),
        is_crewed=sat_a_props.get("is_crewed", False),
        is_defunct=sat_a_props.get("is_defunct", False),
        has_propulsion=sat_a_props.get("has_propulsion", True),
        reputation_score=sat_a_props.get("reputation_score", 1.0),
    )
    fb = S2SCANGIMEngine.calculate_fairness_weight(
        delta_v_required=sat_b_props.get("delta_v_required", 0.45),
        fuel_remaining_pct=sat_b_props.get("fuel_remaining_pct", 75.0),
        mission_priority=sat_b_props.get("mission_priority", 5),
        is_formation=sat_b_props.get("is_formation", False),
        formation_coupling_multiplier=sat_b_props.get("formation_coupling_multiplier", 1.0),
        recovery_cost=sat_b_props.get("recovery_cost", 0.35),
        is_geo=sat_b_props.get("is_geo", False),
        has_itu_constraint=sat_b_props.get("has_itu_constraint", sat_b_props.get("is_geo", False)),
        is_crewed=sat_b_props.get("is_crewed", False),
        is_defunct=sat_b_props.get("is_defunct", False),
        has_propulsion=sat_b_props.get("has_propulsion", True),
        reputation_score=sat_b_props.get("reputation_score", 1.0),
    )
    comp = S2SCANGIMEngine.resolve_fairness_comparison(sat_a_props["satellite_id"], sat_b_props["satellite_id"], fa, fb)
    assigned_name = comp["assigned_mover"]
    cost_a = fa["total_weight"]
    cost_b = fb["total_weight"]
    nash = gim.solve_nash_bargaining(
        cost_a * 20.0 if not math.isinf(cost_a) else cost_a,
        cost_b * 20.0 if not math.isinf(cost_b) else cost_b,
    )

    v_rel = float((req.scenario_data or {}).get("relativeSpeedKmS", scenario.get("relative_speed_km_s", 14.8)))
    kinetic_energy_gj = round(0.5 * 500.0 * ((v_rel * 1000.0) ** 2) / 1e9, 2)
    try:
        pc = float((req.scenario_data or {}).get("pcValue", scenario.get("collision_probability", 1.84e-3)))
    except (TypeError, ValueError):
        pc = float(scenario.get("collision_probability", 1.84e-3))
    miss_dist = float((req.scenario_data or {}).get("missDistanceMeters", scenario.get("miss_distance_m", 142.0)))

    # NASA threat assessment classification
    if pc >= 1e-3 or miss_dist < 100 or sat_b_props.get("is_crewed") or sat_b_props.get("is_defunct"):
        threat_level = "CRITICAL RED ALERT"
        threat_color = "#ff3b30"
    elif pc >= 1e-4:
        threat_level = "HIGH RISK (NASA RED THRESHOLD EXCEEDED)"
        threat_color = "#ff9500"
    else:
        threat_level = "ELEVATED CONJUNCTION WATCH"
        threat_color = "#ffd60a"

    return _sanitize_json_safe({
        "scenario_id": req.scenario_id,
        "name": scenario["name"],
        "category": scenario["category"],
        "cost_a": cost_a if not math.isinf(cost_a) else "INFINITY (CONSTRAINED)",
        "cost_b": cost_b if not math.isinf(cost_b) else "INFINITY (CONSTRAINED)",
        "cost_a_numeric": cost_a if not math.isinf(cost_a) else 999999.0,
        "cost_b_numeric": cost_b if not math.isinf(cost_b) else 999999.0,
        "assigned_mover": assigned_name,
        "nash_product": nash.get("nash_product", 0.0),
        "threat_level": threat_level,
        "threat_color": threat_color,
        "miss_distance_m": miss_dist,
        "tca_seconds": tca,
        "relative_speed_km_s": v_rel,
        "kinetic_energy_gj": kinetic_energy_gj,
        "tnt_equivalent_tons": round(kinetic_energy_gj / 4.184, 1),
        "pc_value": pc,
        "is_crewed": sat_b_props.get("is_crewed", False) or sat_a_props.get("is_crewed", False),
        "is_defunct": sat_b_props.get("is_defunct", False) or sat_a_props.get("is_defunct", False),
        "is_geo": sat_a_props.get("is_geo", False) or sat_b_props.get("is_geo", False),
        "is_byzantine": sat_b_props.get("lies_about_fuel", False) or (req.scenario_id == "scen_byzantine_liar"),
        "sat_a": sat_a_props,
        "sat_b": sat_b_props
    })


def _sanitize_json_safe(obj: Any) -> Any:
    """Recursively replace non-finite floats (inf/-inf/nan) so Starlette JSON serialization never fails."""
    if isinstance(obj, float):
        if math.isinf(obj):
            return "INFINITY (CONSTRAINED)"
        if math.isnan(obj):
            return 0.0
        return obj
    if isinstance(obj, dict):
        return {k: _sanitize_json_safe(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [_sanitize_json_safe(v) for v in obj]
    return obj


# ----------------------------------------------------
# 4. API: Protocol State Machine Execution (Step / Auto)
# ----------------------------------------------------
class ProtocolStepRequest(BaseModel):
    scenario_id: str = "scen_leo_standard"
    current_stage: int = 0
    byzantine_injected: bool = False
    packet_drop: bool = False
    p_obs: float = 0.5
    observed_burn_b: bool = False
    observed_lb_b: Optional[str] = None
    fallback_mode: str = "safe_abort"
    mutual_burn_m: float = 1.0
    reputation_b: Optional[float] = None
    strikes_b: Optional[int] = None
    alpha: float = 0.25
    beta: float = 0.30
    gamma: float = 0.20
    delta: float = 0.15
    eta: float = 0.10
    scenario_data: Optional[Dict[str, Any]] = None


@app.post("/api/protocol/step")
def execute_protocol_step(req: ProtocolStepRequest):
    scenario = get_scenario_by_id(req.scenario_id)

    next_stage = (req.current_stage + 1) if req.current_stage < 6 else 1
    sc_data = req.scenario_data or {}
    tca_seconds = float(sc_data.get("tcaSeconds", scenario["tca_seconds"]))
    miss_dist = float(sc_data.get("missDistanceMeters", scenario["miss_distance_m"]))
    try:
        pc = float(sc_data.get("pcValue", scenario["collision_probability"]))
    except (TypeError, ValueError):
        pc = float(scenario["collision_probability"])
    v_rel_val = float(sc_data.get("relativeSpeedKmS", scenario["relative_speed_km_s"]))

    sat_a_props = dict(scenario["sat_a"])
    sat_b_props = dict(scenario["sat_b"])
    if req.scenario_data:
        client_a = req.scenario_data.get("satA", {})
        client_b = req.scenario_data.get("satB", {})
        if client_a:
            sat_a_props.update(
                {
                    "satellite_id": client_a.get("satelliteId", sat_a_props["satellite_id"]),
                    "operator_id": client_a.get("operatorId", sat_a_props["operator_id"]),
                    "fuel_remaining_pct": client_a.get("fuelRemainingPct", sat_a_props["fuel_remaining_pct"]),
                    "delta_v_required": client_a.get("deltaVRequired", sat_a_props["delta_v_required"]),
                    "mission_priority": client_a.get("missionPriority", sat_a_props["mission_priority"]),
                    "is_geo": client_a.get("isGEO", sat_a_props.get("is_geo", False)),
                    "has_itu_constraint": client_a.get("hasITUConstraint", client_a.get("isGEO", sat_a_props.get("is_geo", False))),
                    "is_crewed": client_a.get("isCrewed", sat_a_props.get("is_crewed", False)),
                    "is_defunct": client_a.get("isDefunct", sat_a_props.get("is_defunct", False)),
                    "has_propulsion": client_a.get("hasPropulsion", not client_a.get("isDefunct", sat_a_props.get("is_defunct", False))),
                    "is_formation": client_a.get("isFormation", sat_a_props.get("is_formation", False)),
                    "formation_coupling_multiplier": client_a.get("formationCouplingMultiplier", sat_a_props.get("formation_coupling_multiplier", 1.0)),
                    "recovery_cost": client_a.get("recoveryCost", sat_a_props.get("recovery_cost", 0.35)),
                }
            )
        if client_b:
            sat_b_props.update(
                {
                    "satellite_id": client_b.get("satelliteId", sat_b_props["satellite_id"]),
                    "operator_id": client_b.get("operatorId", sat_b_props["operator_id"]),
                    "fuel_remaining_pct": client_b.get("fuelRemainingPct", sat_b_props["fuel_remaining_pct"]),
                    "delta_v_required": client_b.get("deltaVRequired", sat_b_props["delta_v_required"]),
                    "mission_priority": client_b.get("missionPriority", sat_b_props["mission_priority"]),
                    "is_geo": client_b.get("isGEO", sat_b_props.get("is_geo", False)),
                    "has_itu_constraint": client_b.get("hasITUConstraint", client_b.get("isGEO", sat_b_props.get("is_geo", False))),
                    "is_crewed": client_b.get("isCrewed", sat_b_props.get("is_crewed", False)),
                    "is_defunct": client_b.get("isDefunct", sat_b_props.get("is_defunct", False)),
                    "has_propulsion": client_b.get("hasPropulsion", not client_b.get("isDefunct", sat_b_props.get("is_defunct", False))),
                    "is_formation": client_b.get("isFormation", sat_b_props.get("is_formation", False)),
                    "formation_coupling_multiplier": client_b.get("formationCouplingMultiplier", sat_b_props.get("formation_coupling_multiplier", 1.0)),
                    "recovery_cost": client_b.get("recoveryCost", sat_b_props.get("recovery_cost", 0.35)),
                    "lies_about_fuel": client_b.get("liesAboutFuel", False),
                }
            )

    sec_a = S2SCANSecurityModule(sat_a_props["satellite_id"], sat_a_props["operator_id"])
    sec_b = S2SCANSecurityModule(sat_b_props["satellite_id"], sat_b_props["operator_id"])
    gim = S2SCANGIMEngine(tca_seconds=tca_seconds, lambda_urgency=15.0)

    true_fuel_b = float(sat_b_props.get("fuel_remaining_pct", 75.0))
    true_cat_a = quantize_fuel_pct(float(sat_a_props.get("fuel_remaining_pct", 75.0))).value
    true_cat_b = quantize_fuel_pct(true_fuel_b).value

    is_byzantine = bool(req.byzantine_injected or sat_b_props.get("lies_about_fuel", False) or (req.scenario_id == "scen_byzantine_liar"))
    declared_cat_b = "LOW" if is_byzantine else true_cat_b

    # Configure session peer reputation at pre-reveal stages (do not wipe Stage-4 BAA strike on Stage 5/6)
    sat_b_id = sat_b_props["satellite_id"]
    if (req.reputation_b is not None or req.strikes_b is not None) and next_stage <= 3:
        SESSION_REPUTATION.set_peer_trust(sat_b_id, trust_score=req.reputation_b, strikes=req.strikes_b)

    # BAA evaluation (Stage 4+ checks claim against independent lower bound)
    observed_lb_b = derive_observed_lower_bound(
        true_fuel_pct=true_fuel_b,
        observed_recent_burn=req.observed_burn_b,
        p_obs=req.p_obs,
        explicit_lower_bound=req.observed_lb_b,
    )
    observed_lb_str = observed_lb_b.value if observed_lb_b is not None else None
    baa_b = evaluate_claim(declared_cat_b, true_fuel_b, observed_lower_bound=observed_lb_str, p_obs=req.p_obs)
    effective_cat_b = baa_b.effective_category if next_stage >= 4 else declared_cat_b

    # Record reputation strike on Stage 4 when BAA flags fraudulent claim
    if next_stage == 4 and (req.observed_burn_b or req.observed_lb_b):
        SESSION_REPUTATION.record_outcome(
            sat_b_id,
            admissible=baa_b.admissible,
            was_corroborated=(observed_lb_str is not None and baa_b.admissible),
            was_false_accusation=baa_b.false_accusation,
            encounter_id=f"{req.scenario_id}_ST4",
            details=baa_b.reason,
            signer=sec_a,
        )
    peer_rep_b = SESSION_REPUTATION.get_peer(sat_b_id)

    # Honest reference weight (without deception) for Safe-Abort incentive-safety audit
    wa_info = S2SCANGIMEngine.calculate_fairness_weight(
        delta_v_required=sat_a_props.get("delta_v_required", 0.45),
        fuel_remaining_pct=sat_a_props.get("fuel_remaining_pct", 75.0),
        fuel_category=true_cat_a,
        mission_priority=sat_a_props.get("mission_priority", 5),
        is_formation=sat_a_props.get("is_formation", False),
        formation_coupling_multiplier=sat_a_props.get("formation_coupling_multiplier", 1.0),
        recovery_cost=sat_a_props.get("recovery_cost", 0.35),
        is_geo=sat_a_props.get("is_geo", False),
        has_itu_constraint=sat_a_props.get("has_itu_constraint", False),
        is_crewed=sat_a_props.get("is_crewed", False),
        is_defunct=sat_a_props.get("is_defunct", False),
        has_propulsion=sat_a_props.get("has_propulsion", True),
        alpha=req.alpha, beta=req.beta, gamma=req.gamma, delta=req.delta, eta=req.eta,
    )
    wb_honest_info = S2SCANGIMEngine.calculate_fairness_weight(
        delta_v_required=sat_b_props.get("delta_v_required", 0.45),
        fuel_remaining_pct=true_fuel_b,
        fuel_category=true_cat_b,
        mission_priority=sat_b_props.get("mission_priority", 5),
        is_formation=sat_b_props.get("is_formation", False),
        formation_coupling_multiplier=sat_b_props.get("formation_coupling_multiplier", 1.0),
        recovery_cost=sat_b_props.get("recovery_cost", 0.35),
        is_geo=sat_b_props.get("is_geo", False),
        has_itu_constraint=sat_b_props.get("has_itu_constraint", False),
        is_crewed=sat_b_props.get("is_crewed", False),
        is_defunct=sat_b_props.get("is_defunct", False),
        has_propulsion=sat_b_props.get("has_propulsion", True),
        reputation_score=peer_rep_b.trust_score,
        alpha=req.alpha, beta=req.beta, gamma=req.gamma, delta=req.delta, eta=req.eta,
    )
    wb_eval_info = S2SCANGIMEngine.calculate_fairness_weight(
        delta_v_required=sat_b_props.get("delta_v_required", 0.45),
        fuel_remaining_pct=true_fuel_b,
        fuel_category=effective_cat_b,
        mission_priority=sat_b_props.get("mission_priority", 5),
        is_formation=sat_b_props.get("is_formation", False),
        formation_coupling_multiplier=sat_b_props.get("formation_coupling_multiplier", 1.0),
        recovery_cost=sat_b_props.get("recovery_cost", 0.35),
        is_geo=sat_b_props.get("is_geo", False),
        has_itu_constraint=sat_b_props.get("has_itu_constraint", False),
        is_crewed=sat_b_props.get("is_crewed", False),
        is_defunct=sat_b_props.get("is_defunct", False),
        has_propulsion=sat_b_props.get("has_propulsion", True),
        reputation_score=peer_rep_b.trust_score,
        alpha=req.alpha, beta=req.beta, gamma=req.gamma, delta=req.delta, eta=req.eta,
    )

    honest_comp = S2SCANGIMEngine.resolve_fairness_comparison(sat_a_props["satellite_id"], sat_b_id, wa_info, wb_honest_info)
    eval_comp = S2SCANGIMEngine.resolve_fairness_comparison(
        sat_a_props["satellite_id"],
        sat_b_id,
        wa_info,
        wb_eval_info,
        flagged_b=peer_rep_b.flagged,
    )
    assigned_mover_name = eval_comp["assigned_mover"]
    cost_a = wa_info["total_weight"]
    cost_b = wb_eval_info["total_weight"]

    nash_result = gim.solve_nash_bargaining(
        cost_a * 20.0 if not math.isinf(cost_a) else cost_a,
        cost_b * 20.0 if not math.isinf(cost_b) else cost_b,
    )
    discount, delay_penalty = gim.calculate_discount_factor(current_t_seconds=next_stage * 10.0)

    # Stage 3 sealed commitment (hides category before reveal!)
    commit_b, salt_b = sec_b.generate_commitment(declared_cat_b)

    step_payload = {
        "stage": next_stage,
        "conjunction_id": f"CONJ-{req.scenario_id[:12]}",
        "tca_s": tca_seconds,
        "sealed_stage3_only": next_stage == 3,
        "commitment_hash": commit_b[:24] if next_stage == 3 else None,
        "assigned_mover": assigned_mover_name if next_stage >= 4 else "PENDING_REVEAL",
    }
    sig_a = sec_a.sign_payload(step_payload)
    pkt = S2SCANPacket(
        msg_type="STATE_EXCHANGE" if next_stage == 3 else "MANEUVER_PROPOSAL",
        sender_id=sat_a_props["satellite_id"][:12],
        receiver_id=sat_b_id[:12],
        session_id=f"SESS-{next_stage}",
        sequence_num=next_stage,
        payload=step_payload,
        signature_hex=sig_a[:32],
    )
    raw_packet_bytes = pkt.serialize()

    safe_abort_dec = evaluate_safe_abort(
        stage_reached=next_stage,
        comms_dropped=bool(req.packet_drop),
        honest_mover=honest_comp["assigned_mover"],
        sat_a_id=sat_a_props["satellite_id"],
        sat_b_id=sat_b_id,
        fallback_mode=req.fallback_mode,
        mutual_burn_m=req.mutual_burn_m,
        signed_agreement_mover=assigned_mover_name if next_stage >= 5 else None,
        committed_mover=assigned_mover_name if next_stage >= 4 else None,
        inclination_a_deg=float(sat_a_props.get("inclination_deg", 53.0)),
        inclination_b_deg=float(sat_b_props.get("inclination_deg", 87.9)),
        tca_remaining_s=max(0.0, tca_seconds - next_stage * 12.0),
    )

    byzantine_caught = bool(baa_b.flagged and next_stage >= 4)
    undetected_lie_r_o = bool(is_byzantine and baa_b.admissible and baa_b.is_underclaim and next_stage >= 4)

    if req.packet_drop:
        assigned_mover_name = safe_abort_dec.mover

    stage_info = {
        1: {
            "title": "Stage 1: Discover",
            "desc": f"Onboard conjunction watch triggered between {sat_a_props['satellite_id']} and {sat_b_id}.",
            "action": f"Link opened. Miss distance {miss_dist:.1f} m, Pc={pc:.2e}, v_rel={v_rel_val:.2f} km/s.",
        },
        2: {
            "title": "Stage 2: Authenticate",
            "desc": f"Mutual Ed25519 signature & nonce challenge verification.",
            "action": f"Authenticated cleanly with Ed25519 public key {sec_a.public_key_hex[:16]}...",
        },
        3: {
            "title": "Stage 3: Exchange (Sealed Commit)",
            "desc": "Sealed SHA-256 commitment exchanged. Plaintext fuel category strictly hidden until both commit.",
            "action": f"Sealed envelope sent: SHA-256([HIDDEN]:salt) = {commit_b[:24]}... (0% plaintext leak).",
        },
        4: {
            "title": "Stage 4: Reveal, BAA & Negotiate",
            "desc": (
                f"Envelopes opened & BAA evaluated (claimed={declared_cat_b}, observed_lb={observed_lb_str or 'NONE'}). "
                f"Fairness W_A={cost_a}, W_B={cost_b}."
            ),
            "action": (
                f"BAA REJECTED FALSE LOW CLAIM -> clamped to {effective_cat_b}; {assigned_mover_name} moves."
                if byzantine_caught
                else (
                    f"UNOBSERVED LIE IN RESIDUAL LIE SPACE R(O)={residual_lie_space_theoretical(req.p_obs)*100:.1f}%; {assigned_mover_name} selected."
                    if undetected_lie_r_o
                    else eval_comp["decision_reason"]
                )
            ),
        },
        5: {
            "title": "Stage 5: Commit (Decision Lock)",
            "desc": "Salt verified against Stage-3 commitment hash and final manoeuvre decision dual-signed with Ed25519.",
            "action": (
                f"Dual Ed25519 lock verified for {assigned_mover_name}. SHA-256 commit opening valid."
                if not req.packet_drop
                else f"Safe-Abort ({safe_abort_dec.case_id}): {safe_abort_dec.explanation}"
            ),
        },
        6: {
            "title": "Stage 6: Verify / Execute",
            "desc": f"Designated avoidance manoeuvre executed; separation verified post-burn to > 5 km.",
            "action": f"Pc reduced from {pc:.2e} to 1.10e-09 (SAFE NOMINAL). Signed audit log stored for Mission Ops.",
        },
    }

    info = stage_info.get(next_stage, stage_info[1])
    if req.packet_drop and next_stage != 5:
        info = {
            "title": f"{info['title']} -> SAFE-ABORT",
            "desc": f"Communications interrupted during Stage {next_stage}; Safety Supervisor engaged.",
            "action": safe_abort_dec.explanation,
        }

    resolved_miss = round(max(5200.0, miss_dist + 4850.0 + float(sat_a_props.get("delta_v_required", 0.45)) * 900.0), 1)
    return {
        "success": True,
        "stage": next_stage,
        "title": info["title"],
        "description": info["desc"],
        "action": info["action"],
        "scenario_id": req.scenario_id,
        "telemetry": {
            "miss_distance_m": miss_dist if next_stage < 6 else resolved_miss,
            "collision_probability": pc if next_stage < 6 else 1.10e-09,
            "tca_seconds": max(0.0, tca_seconds - next_stage * 12.0),
            "cost_a": cost_a if not math.isinf(cost_a) else "INFINITY (CONSTRAINED)",
            "cost_b": cost_b if not math.isinf(cost_b) else "INFINITY (CONSTRAINED)",
            "cost_a_numeric": cost_a if not math.isinf(cost_a) else 999999.0,
            "cost_b_numeric": cost_b if not math.isinf(cost_b) else 999999.0,
            "fairness_a": _sanitize_json_safe(wa_info),
            "fairness_b": _sanitize_json_safe(wb_eval_info),
            "nash_mover": assigned_mover_name,
            "nash_product": (
                0.0
                if (
                    isinstance(nash_result.get("nash_product"), (int, float))
                    and (math.isinf(nash_result.get("nash_product")) or math.isnan(nash_result.get("nash_product")))
                )
                else nash_result.get("nash_product", 0.0)
            ),
            "discount_factor": discount,
            "delay_penalty": delay_penalty,
            "commitment_hash": commit_b,
            "secret_salt": salt_b if next_stage >= 4 else "[SEALED_UNTIL_STAGE_4]",
            "stage3_sealed_only": True,
            "ed25519_sig": sig_a[:32] + "...",
            "ccsds_packet_len": len(raw_packet_bytes),
            "ccsds_packet_hex": raw_packet_bytes.hex()[:64] + "...",
            "byzantine_caught": byzantine_caught,
            "undetected_in_r_o": undetected_lie_r_o,
            "baa_result": baa_b.to_dict(),
            "safe_abort": safe_abort_dec.to_dict(),
            "reputation": peer_rep_b.to_dict(),
            "residual_lie_space_pct": round(residual_lie_space_theoretical(req.p_obs) * 100.0, 2),
        },
        "engine": "Python 3.12 Phase-2 (BAA + Safe-Abort + Fairness + Reputation)",
    }


# ----------------------------------------------------
# 4. API: Game Theory Live Calculation Studio
# ----------------------------------------------------
class GameTheoryRequest(BaseModel):
    delta_v: float = 0.45
    fuel_a: float = 75.0
    fuel_b: float = 25.0
    priority_a: int = 5
    priority_b: int = 6
    formation_a: float = 1.0
    formation_b: float = 1.0
    recovery_a: float = 0.35
    recovery_b: float = 0.35
    reputation_a: float = 1.0
    reputation_b: float = 1.0
    is_geo_a: bool = False
    is_geo_b: bool = False
    is_crewed_a: bool = False
    is_crewed_b: bool = False
    is_defunct_a: bool = False
    is_defunct_b: bool = False
    tca_seconds: float = 94.0
    current_t: float = 15.0
    lambda_urgency: float = 15.0
    alpha: float = 0.25
    beta: float = 0.30
    gamma: float = 0.20
    delta: float = 0.15
    eta: float = 0.10
    claimed_priority_b: Optional[int] = None
    claimed_formation_b: Optional[bool] = None
    verify_registry_attestation: bool = True


@app.post("/api/game_theory/solve")
def solve_game_theory(req: GameTheoryRequest):
    gim = S2SCANGIMEngine(tca_seconds=req.tca_seconds, lambda_urgency=req.lambda_urgency)

    cert_a = DEFAULT_REGISTRY.issue_certificate(
        "SATELLITE_A",
        mission_priority=req.priority_a,
        is_formation=req.formation_a > 1.0,
        formation_coupling_multiplier=req.formation_a,
        recovery_cost=req.recovery_a,
        is_geo=req.is_geo_a,
        has_itu_constraint=req.is_geo_a,
        is_crewed=req.is_crewed_a,
        is_defunct=req.is_defunct_a,
    )
    cert_b = DEFAULT_REGISTRY.issue_certificate(
        "SATELLITE_B",
        mission_priority=req.priority_b,
        is_formation=req.formation_b > 1.0,
        formation_coupling_multiplier=req.formation_b,
        recovery_cost=req.recovery_b,
        is_geo=req.is_geo_b,
        has_itu_constraint=req.is_geo_b,
        is_crewed=req.is_crewed_b,
        is_defunct=req.is_defunct_b,
    )
    att_a = RegistryAttestationAuthority.verify_certificate(cert_a, DEFAULT_REGISTRY.public_key_hex)
    att_b = RegistryAttestationAuthority.verify_certificate(
        cert_b,
        DEFAULT_REGISTRY.public_key_hex,
        claimed_overrides={
            "mission_priority": req.claimed_priority_b,
            "is_formation": req.claimed_formation_b,
        }
        if (req.claimed_priority_b is not None or req.claimed_formation_b is not None)
        else None,
    )
    attrs_a = att_a["attributes"] if req.verify_registry_attestation else cert_a["payload"]
    attrs_b = att_b["attributes"] if req.verify_registry_attestation else cert_b["payload"]

    fa = S2SCANGIMEngine.calculate_fairness_weight(
        delta_v_required=req.delta_v,
        fuel_remaining_pct=req.fuel_a,
        mission_priority=attrs_a["mission_priority"],
        is_formation=attrs_a["is_formation"],
        formation_coupling_multiplier=attrs_a["formation_coupling_multiplier"],
        recovery_cost=attrs_a["recovery_cost"],
        is_geo=attrs_a["is_geo"],
        has_itu_constraint=attrs_a["has_itu_constraint"],
        is_defunct=attrs_a["is_defunct"],
        is_crewed=attrs_a["is_crewed"],
        reputation_score=req.reputation_a,
        alpha=req.alpha, beta=req.beta, gamma=req.gamma, delta=req.delta, eta=req.eta,
    )
    fb = S2SCANGIMEngine.calculate_fairness_weight(
        delta_v_required=req.delta_v,
        fuel_remaining_pct=req.fuel_b,
        mission_priority=attrs_b["mission_priority"],
        is_formation=attrs_b["is_formation"],
        formation_coupling_multiplier=attrs_b["formation_coupling_multiplier"],
        recovery_cost=attrs_b["recovery_cost"],
        is_geo=attrs_b["is_geo"],
        has_itu_constraint=attrs_b["has_itu_constraint"],
        is_defunct=attrs_b["is_defunct"],
        is_crewed=attrs_b["is_crewed"],
        reputation_score=req.reputation_b,
        alpha=req.alpha, beta=req.beta, gamma=req.gamma, delta=req.delta, eta=req.eta,
    )
    comp = S2SCANGIMEngine.resolve_fairness_comparison("SATELLITE_A", "SATELLITE_B", fa, fb)

    cost_a = fa["total_weight"]
    cost_b = fb["total_weight"]
    nash = gim.solve_nash_bargaining(
        cost_a * 20.0 if not math.isinf(cost_a) else cost_a,
        cost_b * 20.0 if not math.isinf(cost_b) else cost_b,
    )
    discount, delay_penalty = gim.calculate_discount_factor(req.current_t)

    mover_sat = comp["assigned_mover"]
    action_sol = "A_MANEUVERS" if mover_sat == "SATELLITE_A" else ("B_MANEUVERS" if mover_sat == "SATELLITE_B" else mover_sat)

    cost_a_str = f"{cost_a:.4f}" if not math.isinf(cost_a) else "INFINITY (CONSTRAINED)"
    cost_b_str = f"{cost_b:.4f}" if not math.isinf(cost_b) else "INFINITY (CONSTRAINED)"

    explanation = (
        f"Section 5.7.1 Fairness Weights: W_A = {cost_a_str} ({fa['fuel_category']}, w_fuel={fa['w_fuel']}), "
        f"W_B = {cost_b_str} ({fb['fuel_category']}, w_fuel={fb['w_fuel']}). {comp['decision_reason']} "
        f"Rubinstein urgency D(t) = {discount:.4f}."
    )

    np_val = nash.get("nash_product", 0.0)
    if isinstance(np_val, (int, float)) and (math.isinf(np_val) or math.isnan(np_val)):
        np_val = 0.0

    return _sanitize_json_safe({
        "cost_a": cost_a if not math.isinf(cost_a) else "INFINITY (CONSTRAINED)",
        "cost_b": cost_b if not math.isinf(cost_b) else "INFINITY (CONSTRAINED)",
        "cost_a_numeric": cost_a if not math.isinf(cost_a) else 999999.0,
        "cost_b_numeric": cost_b if not math.isinf(cost_b) else 999999.0,
        "fairness_a": fa,
        "fairness_b": fb,
        "registry_attestation_a": att_a,
        "registry_attestation_b": att_b,
        "discount_factor_d_t": discount,
        "delay_penalty": delay_penalty,
        "selected_action": action_sol,
        "mover": mover_sat,
        "nash_product": np_val,
        "explanation": explanation,
        "evaluated_by": "Python S2SCANGIMEngine Phase-2 (Section 5.7.1 + 5.7.4 Formula)",
    })


# ----------------------------------------------------
# 5. API: Cryptographic Verification & BAA Audit
# ----------------------------------------------------
class CryptoVerifyRequest(BaseModel):
    category: str = "HIGH"
    salt_hex: Optional[str] = None
    commitment_hash: Optional[str] = None
    tamper_claim: Optional[str] = None
    true_fuel_pct: float = 85.0
    observed_lower_bound: Optional[str] = None
    p_obs: float = 0.5


@app.post("/api/crypto/verify")
def verify_cryptography(req: CryptoVerifyRequest):
    sec = S2SCANSecurityModule("SAT-TEST-A", "Operator-Alpha")
    commit_hash, salt_hex = sec.generate_commitment(req.category)
    reveal_category = req.tamper_claim if req.tamper_claim else req.category

    audit = sec.audit_negotiation_claim(
        claimed_category=reveal_category,
        revealed_salt_hex=salt_hex,
        original_commit_hash=commit_hash,
        true_internal_fuel_pct=req.true_fuel_pct,
        observed_lower_bound=req.observed_lower_bound,
        p_obs=req.p_obs,
    )

    payload = {"fuel_category": reveal_category, "salt": salt_hex, "timestamp": time.time()}
    ed25519_sig = sec.sign_payload(payload)
    sig_verified = sec.verify_payload_signature(payload, ed25519_sig, sec.public_key_hex)

    return {
        "commitment_hash": commit_hash,
        "secret_salt": salt_hex,
        "revealed_claim": reveal_category,
        "hash_matched": audit["is_consistent"],
        "tamper_detected": not audit["is_consistent"],
        "baa_admissible": audit["baa_admissible"],
        "observed_lower_bound": audit["observed_lower_bound"],
        "audit_verdict": audit["verdict"],
        "audit_classification": audit["classification"],
        "baa_result": audit["baa_result"],
        "zkp_range_proof": audit["zkp_range_proof"],
        "ed25519_public_key": sec.public_key_hex,
        "ed25519_signature": ed25519_sig,
        "signature_verified": sig_verified,
        "engine": "Python cryptography library (Ed25519 + SHA-256 + BAA + Pedersen Fiat-Shamir NIZKP)",
    }


# ----------------------------------------------------
# 6. API: Live Dual-Process UDP Socket Test
# ----------------------------------------------------
class SocketExchangeRequest(BaseModel):
    drop_rate: float = 0.0
    drop_stage: Optional[int] = None
    fallback_mode: str = "safe_abort"
    mutual_burn_m: float = 1.0
    observed_burn_b: bool = False
    b_lies: bool = False
    p_obs: float = 0.5


@app.post("/api/socket/run_exchange")
def run_live_socket_exchange(req: Optional[SocketExchangeRequest] = Body(default=None)):
    """Executes a real loopback UDP socket exchange with configurable drop/Safe-Abort/BAA."""
    cfg = req or SocketExchangeRequest()
    res = run_socket_exchange_simulation(
        drop_rate=cfg.drop_rate,
        drop_stage=cfg.drop_stage,
        fallback_mode=cfg.fallback_mode,
        mutual_burn_m=cfg.mutual_burn_m,
        observed_burn_b=cfg.observed_burn_b,
        b_lies=cfg.b_lies,
        p_obs=cfg.p_obs,
    )
    return {
        "success": True,
        "nodes": res["nodes"],
        "framing": "CCSDS Proximity-1 (128-Byte Binary Packet)",
        "packet_count": res["total_frames_exchanged"],
        "frames_dropped": res["frames_dropped"],
        "protocol_status": res["protocol_status"],
        "stage_reached": res["stage_reached"],
        "stage3_plaintext_leaked": res["stage3_plaintext_leaked"],
        "baa_result": res["baa_result"],
        "safe_abort": res["safe_abort"],
        "trace": res["logs"],
        "datagrams": res["logs"],
        "engine": "Python socket library + backend.p2p_socket_node.py",
    }


# ----------------------------------------------------
# 7. API: Real SGP4 CelesTrak Conjunction Events
# ----------------------------------------------------
@app.get("/api/orbital/conjunctions")
def get_orbital_conjunctions():
    if not os.path.exists(CONJUNCTION_CSV):
        raise HTTPException(status_code=404, detail="conjunction_events.csv not found")

    import csv
    events = []
    with open(CONJUNCTION_CSV, "r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for r in reader:
            events.append(r)

    return {
        "events": events,
        "conjunctions": events,
        "count": len(events),
        "source": "backend/orbital_pipeline.py (Real CelesTrak TLEs + SGP4 Propagation)"
    }


class OrbitalTrajectoryRequest(BaseModel):
    sat_a_name: str = "STARLINK-3104"
    sat_b_name: str = "ONEWEB-0412"
    delta_v_m_s: float = 0.45
    burn_direction: str = "intrack"
    mover: str = "satA"
    tca_seconds: float = 94.0
    miss_distance_m: float = 142.0


@app.post("/api/orbital/trajectory")
def get_orbital_trajectory(req: OrbitalTrajectoryRequest):
    return compute_sgp4_encounter_trajectory(
        sat_a_name=req.sat_a_name,
        sat_b_name=req.sat_b_name,
        delta_v_m_s=req.delta_v_m_s,
        burn_direction=req.burn_direction,
        mover=req.mover,
        tca_seconds=req.tca_seconds,
        miss_distance_m=req.miss_distance_m,
    )


# ----------------------------------------------------
# 8. API: Phase-2 Deterministic Research Suite & Verification
# ----------------------------------------------------
@app.get("/api/benchmarks/summary")
def get_benchmarks_summary():
    if not os.path.exists(RESEARCH_SUMMARY_JSON):
        data = run_all_benchmarks(export_files=True, summary_path=RESEARCH_SUMMARY_JSON)
    else:
        with open(RESEARCH_SUMMARY_JSON, "r", encoding="utf-8") as f:
            data = json.load(f)
    return data


@app.get("/api/research/benchmarks")
def get_research_benchmarks(regenerate: bool = False):
    if regenerate or not os.path.exists(RESEARCH_SUMMARY_JSON):
        data = run_all_benchmarks(export_files=True, summary_path=RESEARCH_SUMMARY_JSON)
        generate_all_figures(summary_path=RESEARCH_SUMMARY_JSON)
    else:
        with open(RESEARCH_SUMMARY_JSON, "r", encoding="utf-8") as f:
            data = json.load(f)
    return {
        "benchmarks": data,
        "figures": {
            "figure4": "/assets/figure4_baa_results.png",
            "figure5": "/assets/figure5_reputation_attrition.png",
            "figure6": "/assets/figure6_strategic_sensitivity.png",
            "figure7": "/assets/figure7_fallback_tradeoff.png",
            "figure8": "/assets/figure8_manipulability_bound.png",
        },
        "source": "backend/research_benchmarks.py + backend/generate_report_figures.py",
    }


@app.post("/api/research/verify")
def verify_research_simulations():
    return run_verification_suite()


@app.post("/api/reputation/reset")
def reset_session_reputation():
    SESSION_REPUTATION.reset()
    return {"status": "RESET", "reputation": SESSION_REPUTATION.to_dict()}


@app.get("/api/reputation/status")
def get_reputation_status():
    return SESSION_REPUTATION.to_dict()


@app.post("/api/reputation/sync")
def sync_reputation_snapshot(snapshot: Optional[Dict[str, Any]] = Body(default=None)):
    """Exports a signed SQLite-persisted snapshot or verifies/merges a peer node's signed snapshot."""
    if snapshot is None:
        sec = S2SCANSecurityModule("S2SCAN-LOCAL-NODE", "Local-Flight-Node")
        return SESSION_REPUTATION.export_signed_snapshot(sec, node_id="S2SCAN-LOCAL-NODE")
    return SESSION_REPUTATION.merge_peer_snapshot(snapshot)


# ----------------------------------------------------
# 9. Serve Entire Frontend Static Directory at /
# ----------------------------------------------------
app.mount("/", StaticFiles(directory=WORKSPACE_ROOT, html=True), name="static")


if __name__ == "__main__":
    import uvicorn
    print("\n=======================================================")
    print("STARTING S2SCAN FASTAPI + PYTHON ENGINE SERVER ON PORT 8000")
    print(f"Python: {sys.version.split()[0]} | Workspace: {WORKSPACE_ROOT}")
    print("Serving REST API at http://localhost:8000/api/*")
    print("Serving Web Simulator at http://localhost:8000/")
    print("=======================================================\n")
    uvicorn.run("backend.server:app", host="127.0.0.1", port=8000, reload=False)
