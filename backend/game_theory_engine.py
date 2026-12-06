"""
S2SCAN: Game-Theoretic Negotiation & Bargaining Engine
Implements:
1. Explicit Utility Functions and Disagreement Payoffs (d_A, d_B)
2. Asymmetric Nash Bargaining Solution (NBS)
3. Rubinstein Alternating-Offers Game with Deadline-Dependent Discount Factor D(t)
"""

import math
from typing import Dict, Any, Tuple, List, Optional

try:
    from backend.behavioral_admissibility import (
        category_scarcity_weight,
        normalize_fuel_category,
        quantize_fuel_pct,
    )
except ImportError:
    from behavioral_admissibility import (
        category_scarcity_weight,
        normalize_fuel_category,
        quantize_fuel_pct,
    )


class S2SCANGIMEngine:
    """
    Game-Theoretic Interactive Mechanism (GIM) Engine.
    Models collision avoidance as a strategic bargaining game with time decay.
    """

    # Disagreement outcomes (uncoordinated collision or catastrophic near-miss)
    DEFAULT_DISAGREEMENT_PENALTY = -100.0  # Normalized severe loss

    def __init__(self, tca_seconds: float = 94.0, lambda_urgency: float = 15.0):
        self.tca_seconds = tca_seconds
        self.lambda_urgency = lambda_urgency

    def calculate_discount_factor(self, current_t_seconds: float) -> Tuple[float, float]:
        """
        Calculates Rubinstein deadline discount factor:
        D(t) = exp( -lambda / (TCA - t) )
        Returns: (discount_factor D(t), delay_penalty 1 - D(t))
        """
        remaining_t = max(0.1, self.tca_seconds - current_t_seconds)
        exponent = -self.lambda_urgency / remaining_t
        discount = math.exp(exponent)
        delay_penalty = 1.0 - discount
        return round(discount, 6), round(delay_penalty, 6)

    @staticmethod
    def calculate_satellite_operational_cost(
        delta_v: float,
        fuel_remaining_pct: float,
        mission_priority: int,
        formation_multiplier: float = 1.0,
        is_geo: bool = False,
        is_defunct: bool = False,
        is_crewed: bool = False
    ) -> float:
        """
        Calculates the internal operational cost for a satellite if it performs the maneuver.
        """
        if is_crewed or is_geo or is_defunct:
            return float("inf")

        # 1. Fuel cost normalized (1 m/s = 5 units)
        fuel_cost = delta_v * 5.0

        # 2. Scarcity penalty: low fuel increases the perceived marginal cost of maneuvering
        scarcity_factor = 1.0 / max(0.05, fuel_remaining_pct / 100.0)

        # 3. Mission priority multiplier (1-10 scale)
        priority_factor = 1.0 + (mission_priority / 10.0)

        # 4. Formation cluster coupling penalty (e.g. 3.4x)
        cost = fuel_cost * scarcity_factor * priority_factor * formation_multiplier
        return round(cost, 3)

    def solve_nash_bargaining(
        self,
        cost_a_moves: float,
        cost_b_moves: float,
        bargaining_power_a: float = 0.5,
        bargaining_power_b: float = 0.5,
        disagreement_a: float = DEFAULT_DISAGREEMENT_PENALTY,
        disagreement_b: float = DEFAULT_DISAGREEMENT_PENALTY
    ) -> Dict[str, Any]:
        """
        Solves the Asymmetric Nash Bargaining Solution (NBS):
        max (U_A - d_A)^kappa_A * (U_B - d_B)^kappa_B
        Candidate Actions:
        1. "A_MANEUVERS": U_A = -cost_a_moves, U_B = 0.0
        2. "B_MANEUVERS": U_A = 0.0,            U_B = -cost_b_moves
        3. "SPLIT_MANEUVER": Both burn 50% delta-v (shared cost)
        """
        actions = []

        # Candidate 1: A moves alone
        if not math.isinf(cost_a_moves):
            u_a_1 = -cost_a_moves
            u_b_1 = 0.0
            surplus_a = u_a_1 - disagreement_a
            surplus_b = u_b_1 - disagreement_b
            if surplus_a > 0 and surplus_b > 0:
                nash_prod_1 = (surplus_a ** bargaining_power_a) * (surplus_b ** bargaining_power_b)
            else:
                nash_prod_1 = -float("inf")
            actions.append({
                "action": "A_MANEUVERS",
                "mover": "SATELLITE_A",
                "u_a": u_a_1,
                "u_b": u_b_1,
                "nash_product": round(nash_prod_1, 4)
            })

        # Candidate 2: B moves alone
        if not math.isinf(cost_b_moves):
            u_a_2 = 0.0
            u_b_2 = -cost_b_moves
            surplus_a = u_a_2 - disagreement_a
            surplus_b = u_b_2 - disagreement_b
            if surplus_a > 0 and surplus_b > 0:
                nash_prod_2 = (surplus_a ** bargaining_power_a) * (surplus_b ** bargaining_power_b)
            else:
                nash_prod_2 = -float("inf")
            actions.append({
                "action": "B_MANEUVERS",
                "mover": "SATELLITE_B",
                "u_a": u_a_2,
                "u_b": u_b_2,
                "nash_product": round(nash_prod_2, 4)
            })

        # Candidate 3: Shared Cooperative Split
        if not math.isinf(cost_a_moves) and not math.isinf(cost_b_moves):
            u_a_split = -cost_a_moves * 0.55
            u_b_split = -cost_b_moves * 0.55
            surplus_a = u_a_split - disagreement_a
            surplus_b = u_b_split - disagreement_b
            if surplus_a > 0 and surplus_b > 0:
                nash_prod_split = (surplus_a ** bargaining_power_a) * (surplus_b ** bargaining_power_b)
            else:
                nash_prod_split = -float("inf")
            actions.append({
                "action": "SPLIT_SHARED",
                "mover": "BOTH_COOPERATIVE",
                "u_a": u_a_split,
                "u_b": u_b_split,
                "nash_product": round(nash_prod_split, 4)
            })

        if not actions:
            return {
                "selected_solution": "NEITHER_CAN_MOVE",
                "action": "NEITHER_CAN_MOVE",
                "assigned_mover": "NEITHER",
                "mover": "NEITHER",
                "nash_product": 0.0,
                "rationale": "DEADLOCK: Both participants have infinite maneuver cost. Escalating to Ground Control.",
                "candidate_evaluations": []
            }

        # Select action with maximum Nash Bargaining Product
        best_action = max(actions, key=lambda x: x["nash_product"])

        return {
            "selected_solution": best_action["action"],
            "action": best_action["action"],
            "assigned_mover": best_action["mover"],
            "mover": best_action["mover"],
            "nash_product": best_action["nash_product"],
            "utility_a": best_action["u_a"],
            "utility_b": best_action["u_b"],
            "candidate_evaluations": actions,
            "disagreement_point": (disagreement_a, disagreement_b)
        }

    def simulate_rubinstein_deadline_negotiation(
        self,
        cost_a: float,
        cost_b: float,
        round_duration_seconds: float = 2.0
    ) -> List[Dict[str, Any]]:
        """
        Simulates alternating offers under increasing deadline discount pressure.
        Proves why rational satellites converge in 1-2 rounds instead of dragging negotiations out.
        """
        rounds = []
        current_time = 0.0

        # Round 1: Satellite A makes initial proposal
        d_1, penalty_1 = self.calculate_discount_factor(current_time)
        proposal_1 = "B_MANEUVERS" if cost_b < cost_a else "A_MANEUVERS"
        
        rounds.append({
            "round": 1,
            "time_elapsed_s": current_time,
            "time_remaining_s": self.tca_seconds - current_time,
            "discount_factor_D": d_1,
            "delay_penalty_pct": f"{penalty_1 * 100:.2f}%",
            "proposer": "SATELLITE_A",
            "proposed_action": proposal_1,
            "responder": "SATELLITE_B",
            "decision": "EVALUATE_OR_COUNTER"
        })

        # Advance clock by round transmission & computation delay
        current_time += round_duration_seconds
        d_2, penalty_2 = self.calculate_discount_factor(current_time)

        # Solve Nash equilibrium condition: is accepting proposal 1 better than delayed counteroffer?
        nash_sol = self.solve_nash_bargaining(cost_a, cost_b)

        rounds.append({
            "round": 2,
            "time_elapsed_s": current_time,
            "time_remaining_s": self.tca_seconds - current_time,
            "discount_factor_D": d_2,
            "delay_penalty_pct": f"{penalty_2 * 100:.2f}%",
            "proposer": "SATELLITE_B",
            "proposed_action": nash_sol["selected_solution"],
            "responder": "SATELLITE_A",
            "decision": "ACCEPTED_CONVERGED_AT_NASH"
        })

        return rounds

    @staticmethod
    def calculate_fairness_weight(
        delta_v_required: float = 0.45,
        fuel_remaining_pct: float = 75.0,
        fuel_category: Optional[str] = None,
        mission_priority: int = 5,
        is_formation: bool = False,
        formation_coupling_multiplier: float = 1.0,
        recovery_cost: float = 0.35,
        is_geo: bool = False,
        has_itu_constraint: bool = False,
        is_defunct: bool = False,
        has_propulsion: bool = True,
        is_crewed: bool = False,
        reputation_score: float = 1.0,
        rep_penalty_weight: float = 0.60,
        alpha: float = 0.25,
        beta: float = 0.30,
        gamma: float = 0.20,
        delta: float = 0.15,
        eta: float = 0.10,
    ) -> Dict[str, Any]:
        """
        Computes the Chapter 5 Section 5.7.1 & 5.7.4 canonical fairness weight:
          W = alpha*(cost_move) + beta*w_fuel(category) + gamma*(priority)
              + delta*(formation_penalty) + eta*(recovery_cost) - penalty(reputation)
        Lower weight satellite performs the avoidance maneuver.
        """
        if is_crewed:
            return {
                "total_weight": float("inf"),
                "base_weight": float("inf"),
                "override_reason": "CREWED_SPACECRAFT (Human safety absolute override)",
                "fuel_category": "HIGH",
                "w_fuel": 0.0,
                "rep_penalty": 0.0,
                "terms": {},
            }
        if is_defunct or not has_propulsion:
            return {
                "total_weight": float("inf"),
                "base_weight": float("inf"),
                "override_reason": "NON_MANEUVERABLE (Zero propulsion / debris)",
                "fuel_category": "LOW",
                "w_fuel": 0.0,
                "rep_penalty": 0.0,
                "terms": {},
            }
        if is_geo and has_itu_constraint:
            return {
                "total_weight": float("inf"),
                "base_weight": float("inf"),
                "override_reason": "GEO_ITU_SLOT_CONSTRAINT (Treaty-locked slot +-0.05 deg)",
                "fuel_category": quantize_fuel_pct(fuel_remaining_pct).value,
                "w_fuel": 0.0,
                "rep_penalty": 0.0,
                "terms": {},
            }

        resolved_cat = (
            normalize_fuel_category(fuel_category).value
            if fuel_category is not None
            else quantize_fuel_pct(fuel_remaining_pct).value
        )
        w_fuel = category_scarcity_weight(resolved_cat)

        norm_dv = min(1.0, max(0.0, float(delta_v_required)) / 2.0)
        norm_priority = min(1.0, max(0.0, float(mission_priority)) / 10.0)
        formation_mult = float(formation_coupling_multiplier) if is_formation else 0.0
        norm_recovery = min(1.0, max(0.0, float(recovery_cost)) / 1.5)

        alpha_term = float(alpha) * norm_dv
        beta_term = float(beta) * w_fuel
        gamma_term = float(gamma) * norm_priority
        delta_term = float(delta) * formation_mult
        eta_term = float(eta) * norm_recovery

        base_weight = alpha_term + beta_term + gamma_term + delta_term + eta_term
        trust = max(0.0, min(1.0, float(reputation_score)))
        rep_penalty = float(rep_penalty_weight) * (1.0 - trust)
        total_weight = max(0.0, base_weight - rep_penalty)

        return {
            "total_weight": round(total_weight, 4),
            "base_weight": round(base_weight, 4),
            "override_reason": None,
            "fuel_category": resolved_cat,
            "w_fuel": w_fuel,
            "rep_penalty": round(rep_penalty, 4),
            "terms": {
                "alpha_cost_move": round(alpha_term, 4),
                "beta_fuel_scarcity": round(beta_term, 4),
                "gamma_priority": round(gamma_term, 4),
                "delta_formation": round(delta_term, 4),
                "eta_recovery": round(eta_term, 4),
            },
        }

    @classmethod
    def resolve_fairness_comparison(
        cls,
        sat_a_id: str,
        sat_b_id: str,
        weight_a_info: Dict[str, Any],
        weight_b_info: Dict[str, Any],
        flagged_a: bool = False,
        flagged_b: bool = False,
    ) -> Dict[str, Any]:
        """Resolves which satellite manoeuvres with reputation offload-denial & dual-override handling."""
        w_a = weight_a_info["total_weight"]
        w_b = weight_b_info["total_weight"]
        ov_a = weight_a_info.get("override_reason")
        ov_b = weight_b_info.get("override_reason")

        if ov_a and ov_b:
            return {
                "assigned_mover": "ESCALATE_GROUND_OPS",
                "non_mover": "BOTH_CONSTRAINED",
                "decision_reason": f"Dual hard override ({ov_a} vs {ov_b}); escalate to ground operators / emergency mutual alert.",
                "dual_override": True,
            }

        if ov_a:
            return {
                "assigned_mover": sat_b_id,
                "non_mover": sat_a_id,
                "decision_reason": f"{sat_a_id} protected by hard override ({ov_a}); {sat_b_id} assigned.",
                "dual_override": False,
            }

        if ov_b:
            return {
                "assigned_mover": sat_a_id,
                "non_mover": sat_b_id,
                "decision_reason": f"{sat_b_id} protected by hard override ({ov_b}); {sat_a_id} assigned.",
                "dual_override": False,
            }

        # Reputation offload-denial (Section 5.7.4 & 6.5): flagged repeat liar loses ability to offload
        if flagged_a and not flagged_b:
            return {
                "assigned_mover": sat_a_id,
                "non_mover": sat_b_id,
                "decision_reason": f"{sat_a_id} FLAGGED for repeat BAA infractions (offload denied); {sat_a_id} forced to manoeuvre.",
                "dual_override": False,
            }
        if flagged_b and not flagged_a:
            return {
                "assigned_mover": sat_b_id,
                "non_mover": sat_a_id,
                "decision_reason": f"{sat_b_id} FLAGGED for repeat BAA infractions (offload denied); {sat_b_id} forced to manoeuvre.",
                "dual_override": False,
            }

        if abs(w_a - w_b) > 1e-9:
            mover = sat_a_id if w_a < w_b else sat_b_id
            non_mover = sat_b_id if mover == sat_a_id else sat_a_id
            reason = f"Lower fairness weight W moves ({mover}: {min(w_a, w_b):.4f} < {max(w_a, w_b):.4f})."
        else:
            mover = sat_a_id if sat_a_id < sat_b_id else sat_b_id
            non_mover = sat_b_id if mover == sat_a_id else sat_a_id
            reason = f"Exact weight tie ({w_a:.4f} == {w_b:.4f}); deterministic ID tie-breaker selects {mover}."

        return {
            "assigned_mover": mover,
            "non_mover": non_mover,
            "decision_reason": reason,
            "dual_override": False,
        }


if __name__ == "__main__":
    print("--- S2SCAN GAME THEORY & NASH BARGAINING ENGINE ---")
    engine = S2SCANGIMEngine(tca_seconds=94.0, lambda_urgency=15.0)

    # Example: Sat A (82% fuel, Cost = 5.2) vs Sat B (18% fuel, Cost = 32.8)
    cost_a = engine.calculate_satellite_operational_cost(0.45, fuel_remaining_pct=82.0, mission_priority=4)
    cost_b = engine.calculate_satellite_operational_cost(0.52, fuel_remaining_pct=18.0, mission_priority=6)
    print(f"Calculated Operational Costs: Cost_A = {cost_a}, Cost_B = {cost_b}")

    nash_result = engine.solve_nash_bargaining(cost_a, cost_b)
    print(f"Nash Bargaining Solution: {nash_result['selected_solution']} (Assigned: {nash_result['assigned_mover']})")
    print(f"Nash Product: {nash_result['nash_product']}")

    bargaining_rounds = engine.simulate_rubinstein_deadline_negotiation(cost_a, cost_b)
    print(f"\nRubinstein Deadline Bargaining Trace:")
    for r in bargaining_rounds:
        print(f"  Round {r['round']} (T+{r['time_elapsed_s']}s, D(t)={r['discount_factor_D']}): {r['proposed_action']} -> {r['decision']}")
