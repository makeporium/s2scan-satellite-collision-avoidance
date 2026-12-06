"""
S2SCAN Publication Chart Generator (Matplotlib -> assets/*.png).

Generates all Chapter 6 result charts dynamically from `research_benchmarks_summary.json`
(no hardcoded arrays). Fixes Figure 4's clipped detection-rate y-scale and overlapping legend
using a dual-axis layout with clean dark/readable telemetry styling.
"""

from __future__ import annotations

import json
import os
import sys
from typing import Any, Dict

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

try:
    from backend.research_benchmarks import DEFAULT_SUMMARY_PATH, run_all_benchmarks
except ImportError:
    from research_benchmarks import DEFAULT_SUMMARY_PATH, run_all_benchmarks


PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
ASSETS_DIR = os.path.join(PROJECT_ROOT, "assets")


def _configure_style() -> None:
    plt.rcParams.update(
        {
            "figure.facecolor": "#ffffff",
            "axes.facecolor": "#f8fafc",
            "axes.edgecolor": "#94a3b8",
            "axes.labelcolor": "#0f172a",
            "xtick.color": "#334155",
            "ytick.color": "#334155",
            "text.color": "#0f172a",
            "grid.color": "#cbd5e1",
            "grid.linestyle": "--",
            "grid.alpha": 0.65,
            "font.size": 10,
            "axes.titlesize": 11.5,
            "axes.titleweight": "bold",
            "legend.facecolor": "#ffffff",
            "legend.edgecolor": "#cbd5e1",
            "legend.framealpha": 0.96,
        }
    )


def plot_figure4_baa_results(summary: Dict[str, Any], out_dir: str = ASSETS_DIR) -> str:
    """
    Generates Figure 4 cleanly with twin y-axes so `Lie detection rate (BAA)` spans 0-100%
    without clipping at 38%, and Panel 2 reads `rational` rows directly from JSON.
    """
    a1 = summary["a1_baa"]
    naive = a1["naive"]
    rational = a1["rational"]

    p_vals = [r["p_obs"] for r in naive]
    cr_off = [r["commit_reveal_offload_pct"] for r in naive]
    baa_off = [r["baa_offload_pct"] for r in naive]
    det_rate = [r["baa_detection_rate_pct"] for r in naive]
    fp_rate = [r["false_accusation_pct"] for r in naive]

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13.2, 5.2), dpi=200)

    # Panel 1: Naive Always-Lie Attacker with Twin Right Axis for 0-100% Detection Rate
    l1, = ax1.plot(p_vals, cr_off, "--", color="#64748b", lw=2.0, label="Commit-Reveal Offload (Baseline 33.3%)")
    l2, = ax1.plot(p_vals, baa_off, "o-", color="#dc2626", lw=2.5, ms=5.5, label=r"Residual Lie Space $R(\mathcal{O})$ / Offload (%)")
    ax1.fill_between(p_vals, 0, baa_off, color="#dc2626", alpha=0.10)
    l3, = ax1.plot(p_vals, fp_rate, ":", color="#d97706", lw=2.1, label=r"False Accusation Rate ($\varepsilon = 2\%$)")

    ax1.set_title(r"Naive Liar: Residual Lie Space $R(\mathcal{O})$ vs BAA Detection")
    ax1.set_xlabel(r"Observation Richness $p_{\mathrm{obs}}$")
    ax1.set_ylabel("Offload / False Accusation Rate (%)")
    ax1.set_xlim(-0.03, 1.03)
    ax1.set_ylim(-1.5, 48.0)
    ax1.grid(True)

    ax1_r = ax1.twinx()
    l4, = ax1_r.plot(p_vals, det_rate, "s-", color="#059669", lw=2.3, ms=5.0, label="Lie Detection Rate (BAA, Right Axis)")
    ax1_r.set_ylabel("BAA Lie Detection Rate (%)", color="#059669")
    ax1_r.tick_params(axis="y", colors="#059669")
    ax1_r.set_ylim(-4.0, 124.0)

    lines = [l1, l2, l4, l3]
    labels = [ln.get_label() for ln in lines]
    ax1.legend(lines, labels, loc="upper left", fontsize=8.0)

    # Panel 2: Rational Attacker Deterrence (driven directly from JSON simulation)
    pr = [r["p_obs"] for r in rational]
    off_r = [r["baa_offload_pct"] for r in rational]
    ax2.plot(pr, off_r, "o-", color="#1d4ed8", lw=2.6, ms=6.0, label="Rational Attacker Fraudulent Offload (%)")
    ax2.fill_between(pr, 0, off_r, color="#1d4ed8", alpha=0.10)
    ax2.axvline(0.5, color="#059669", linestyle="--", lw=2.0, label=r"Deterrence Threshold ($p_{\mathrm{obs}} = 0.50$)")
    ax2.annotate(
        "Rational Deterrence:\n0.0% Lies >= 0.50",
        xy=(0.50, 0.5),
        xytext=(0.56, 15.0),
        color="#047857",
        fontweight="bold",
        fontsize=9,
        arrowprops={"arrowstyle": "->", "color": "#059669", "lw": 1.6},
    )
    ax2.set_title("Rational Attacker: Deterrence Threshold (Ch. 6.1)")
    ax2.set_xlabel(r"Observation Richness $p_{\mathrm{obs}}$")
    ax2.set_ylabel("Fraudulent Offload Rate (%)")
    ax2.set_xlim(-0.03, 1.03)
    ax2.set_ylim(-1.5, 42.0)
    ax2.grid(True)
    ax2.legend(loc="upper right", fontsize=8.5)

    fig.suptitle(
        f"Figure 4: Behavioral Admissibility Attestation (N = {a1['n_trials']:,} Simulated Encounters)",
        fontsize=13,
        fontweight="bold",
        y=0.98,
    )
    fig.tight_layout(rect=[0, 0.0, 1, 0.94])
    out_path = os.path.join(out_dir, "figure4_baa_results.png")
    fig.savefig(out_path, dpi=200)
    plt.close(fig)
    return out_path


def plot_figure5_reputation_attrition(summary: Dict[str, Any], out_dir: str = ASSETS_DIR) -> str:
    """Generates Figure 5: Fuel-draining defense curves (2,000 runs x 120 encounters, Table 8)."""
    b2 = summary["b2_reputation"]
    steps = b2["steps"]
    traj = b2["trajectories_mean_fuel_pct"]
    rows = b2["table8_reputation"]

    fig, ax = plt.subplots(figsize=(10.8, 5.2), dpi=200)
    palette = {
        "none": ("#dc2626", "--", "No Reputation Defense -> 0.0% Fuel Remaining"),
        "p_0.2": ("#d97706", "-", r"BAA + Reputation ($p_{\mathrm{obs}} = 0.2$)"),
        "p_0.4": ("#0284c7", "-", r"BAA + Reputation ($p_{\mathrm{obs}} = 0.4$)"),
        "p_0.6": ("#6d28d9", "-", r"BAA + Reputation ($p_{\mathrm{obs}} = 0.6$)"),
        "p_0.8": ("#059669", "-", r"BAA + Reputation ($p_{\mathrm{obs}} = 0.8$)"),
    }

    for key, (color, ls, label) in palette.items():
        y = traj[key]
        row = next(
            (r for r in rows if (not r["reputation_enabled"] and key == "none") or key == f"p_{r['p_obs']:.1f}"),
            None,
        )
        suffix = f" ({row['victim_fuel_remaining_pct']:.1f}% left)" if row else ""
        ax.plot(steps, y, linestyle=ls, color=color, lw=2.4, label=f"{label}{suffix}")
        if row and row["mean_encounters_until_flagged"] is not None:
            enc = row["mean_encounters_until_flagged"]
            idx = min(len(steps) - 1, int(round(enc)))
            ax.plot(enc, y[idx], "o", color=color, ms=6.5, markeredgecolor="#0f172a", markeredgewidth=1.0)

    ax.set_title(
        f"Figure 5: Repeated-Encounter Fuel-Draining Defense ({b2['n_runs']:,} Satellites x {b2['horizon_t']} Encounters)"
    )
    ax.set_xlabel(r"Encounter Number $t$")
    ax.set_ylabel("Victim Mean Remaining Fuel (%)")
    ax.set_xlim(0, b2["horizon_t"])
    ax.set_ylim(-3, 96)
    ax.grid(True)
    ax.legend(loc="center right", bbox_to_anchor=(0.98, 0.34), fontsize=8.8)

    fig.tight_layout()
    out_path = os.path.join(out_dir, "figure5_reputation_attrition.png")
    fig.savefig(out_path, dpi=200)
    plt.close(fig)
    return out_path


def plot_figure6_hardening(summary: Dict[str, Any], out_dir: str = ASSETS_DIR) -> str:
    """Generates Figure 6: Table 4 (Both Strategic) + Table 5 (5-Config Parameter Sensitivity)."""
    harden = summary["harden"]
    t4 = harden["table4_both_strategic"]
    t5 = harden["table5_sensitivity"]

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13.2, 5.0), dpi=200)

    p4 = [r["p_obs"] for r in t4]
    y4 = [r["misallocation_pct"] for r in t4]
    ax1.plot(p4, y4, "o-", color="#6d28d9", lw=2.5, ms=6.0, label="Both Satellites Strategic (Table 4)")
    ax1.fill_between(p4, 0, y4, color="#6d28d9", alpha=0.10)
    for x, y in zip(p4, y4):
        ax1.annotate(f"{y:.1f}%", (x, y), textcoords="offset points", xytext=(0, 8), ha="center", fontsize=8.5)
    ax1.set_title(r"Table 4: Symmetric Strategic Mis-Allocation vs $p_{\mathrm{obs}}$")
    ax1.set_xlabel(r"Observation Richness $p_{\mathrm{obs}}$")
    ax1.set_ylabel("Mis-Allocation Rate (%)")
    ax1.set_ylim(-2, 40)
    ax1.grid(True)
    ax1.legend(loc="upper right", fontsize=8.8)

    labels = [r["configuration"].split("(")[0].strip() for r in t5]
    vals = [r["misallocation_pct"] for r in t5]
    y_pos = np.arange(len(labels))
    bars = ax2.barh(y_pos, vals, color="#2563eb", height=0.55, edgecolor="#1d4ed8")
    ax2.axvspan(17.0, 20.0, color="#059669", alpha=0.12, label="Report Sensitivity Band (17-20%)")
    ax2.set_yticks(y_pos)
    ax2.set_yticklabels(labels, fontsize=8.8)
    ax2.invert_yaxis()
    ax2.set_xlim(0, 25)
    ax2.set_xlabel(r"Mis-Allocation Rate at $p_{\mathrm{obs}} = 0.5$ (%)")
    ax2.set_title(r"Table 5: Parameter Sensitivity Sweep ($p_{\mathrm{obs}} = 0.5$)")
    ax2.grid(True, axis="x")
    for bar, v in zip(bars, vals):
        ax2.text(v + 0.4, bar.get_y() + bar.get_height() / 2, f"{v:.1f}%", va="center", fontsize=8.8, fontweight="bold")
    ax2.legend(loc="lower right", fontsize=8.5)

    fig.tight_layout()
    out_path = os.path.join(out_dir, "figure6_strategic_sensitivity.png")
    fig.savefig(out_path, dpi=200)
    plt.close(fig)
    return out_path


def plot_figure7_safe_abort(summary: Dict[str, Any], out_dir: str = ASSETS_DIR) -> str:
    """Generates Figure 7: Section 6.3 & Table 6 Safe-Abort Fallback Cost vs Incentive Security."""
    a3 = summary["a3_safe_abort"]
    t6 = a3["table6_mutual_burn"]

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13.2, 5.0), dpi=200)

    modes = ["Legacy Inclination\nFallback", "Committed-State\nSafe-Abort (Case 2)", "Pre-Commit m=1.0\nSafe-Abort (Case 3)"]
    rates = [a3["legacy_inclination_profitable_pct"], a3["committed_state_profitable_pct"], t6[-1]["prefer_breakdown_pct"]]
    colors = ["#dc2626", "#059669", "#059669"]
    b1 = ax1.bar(modes, rates, color=colors, width=0.52)
    for bar, v in zip(b1, rates):
        ax1.text(bar.get_x() + bar.get_width() / 2, v + 1.5, f"{v:.1f}%", ha="center", fontweight="bold", fontsize=9.5)
    ax1.set_ylim(0, 62)
    ax1.set_ylabel("Encounters Where Dropping Is Profitable (%)")
    ax1.set_title("Fallback Exploitation Comparison (Sec. 6.3)")
    ax1.grid(True, axis="y")

    m_vals = [r["mutual_burn_m"] for r in t6]
    pref = [r["prefer_breakdown_pct"] for r in t6]
    cost_x = [r["total_cost_vs_honest"] for r in t6]

    ax2.plot(m_vals, pref, "o-", color="#d97706", lw=2.5, ms=6, label="Prefer Breakdown (%)")
    ax2.set_xlabel(r"Mutual Pre-Commit Burn Fraction $m$")
    ax2.set_ylabel("Satellites Preferring Breakdown (%)", color="#b45309")
    ax2.tick_params(axis="y", colors="#b45309")
    ax2.set_ylim(-5, 62)
    ax2.grid(True)

    ax2_r = ax2.twinx()
    ax2_r.plot(m_vals, cost_x, "s--", color="#1d4ed8", lw=2.3, ms=5.5, label=r"Total Cost vs Honest ($\times$)")
    ax2_r.set_ylabel(r"Total Cost Multiplier vs Honest ($\times$)", color="#1d4ed8")
    ax2_r.tick_params(axis="y", colors="#1d4ed8")
    ax2_r.set_ylim(0, 2.4)
    ax2.set_title(r"Table 6: Pre-Commit Burn $m$ vs Cost Multiplier")

    lns = ax2.get_lines() + ax2_r.get_lines()
    ax2.legend(lns, [l.get_label() for l in lns], loc="center left", fontsize=8.5)

    fig.tight_layout()
    out_path = os.path.join(out_dir, "figure7_fallback_tradeoff.png")
    fig.savefig(out_path, dpi=200)
    plt.close(fig)
    return out_path


def plot_figure8_manipulability(summary: Dict[str, Any], out_dir: str = ASSETS_DIR) -> str:
    """Generates Figure 8: Table 7 Fairness Formula Manipulability Bound."""
    a2 = summary["a2_manipulability"]
    t7 = a2["table7_manipulability"]
    p_vals = [r["p_obs"] for r in t7]
    manip = [r["manipulability_pct"] for r in t7]
    base = [r["unattested_baseline_pct"] for r in t7]

    fig, ax = plt.subplots(figsize=(9.5, 4.8), dpi=200)
    ax.plot(p_vals, base, "--", color="#dc2626", lw=2.2, label=f"Unattested Formula ({a2['unattested_manipulability_pct']:.1f}% Manipulable)")
    ax.plot(p_vals, manip, "o-", color="#1d4ed8", lw=2.6, ms=6.2, label="Attested S2SCAN Formula (Table 7)")
    ax.fill_between(p_vals, 0, manip, color="#1d4ed8", alpha=0.10)
    for x, y in zip(p_vals, manip):
        ax.annotate(f"{y:.1f}%", (x, y), textcoords="offset points", xytext=(0, 8), ha="center", fontsize=8.8)

    ax.set_title("Figure 8 (Table 7): Bounded Manipulability of Attested Fairness Formula")
    ax.set_xlabel(r"Observation Richness $p_{\mathrm{obs}}$")
    ax.set_ylabel("Encounters Where Honest Mover Can Escape (%)")
    ax.set_xlim(-0.04, 1.04)
    ax.set_ylim(-5, 110)
    ax.grid(True)
    ax.legend(loc="center right", fontsize=9.0)

    fig.tight_layout()
    out_path = os.path.join(out_dir, "figure8_manipulability_bound.png")
    fig.savefig(out_path, dpi=200)
    plt.close(fig)
    return out_path


def generate_all_figures(summary_path: str = DEFAULT_SUMMARY_PATH, out_dir: str = ASSETS_DIR) -> Dict[str, str]:
    os.makedirs(out_dir, exist_ok=True)
    if not os.path.exists(summary_path):
        summary = run_all_benchmarks(export_files=True, summary_path=summary_path)
    else:
        with open(summary_path, "r", encoding="utf-8") as f:
            summary = json.load(f)

    _configure_style()
    paths = {
        "figure4": plot_figure4_baa_results(summary, out_dir),
        "figure5": plot_figure5_reputation_attrition(summary, out_dir),
        "figure6": plot_figure6_hardening(summary, out_dir),
        "figure7": plot_figure7_safe_abort(summary, out_dir),
        "figure8": plot_figure8_manipulability(summary, out_dir),
    }
    return paths


if __name__ == "__main__":
    generated = generate_all_figures()
    for name, path in generated.items():
        print(f"Generated {name}: {path}")
