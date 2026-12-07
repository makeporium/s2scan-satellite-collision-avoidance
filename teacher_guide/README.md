# S2SCAN Complete Study & Teacher Walkthrough Guide

**Project Title:** S2SCAN — *Autonomous Satellite-to-Satellite Collision Avoidance Protocol*  
**Authors:** Ayati Amarnath Pathak (240977), Ayush Shrivastava (240635), Cheshta Aggarwal (240431), Sneha Panjwani (240656)  
**Faculty Mentor:** Dr. Nikhil Kumar (Assistant Professor, CSE, School of Engineering & Technology, BML Munjal University)

---

## Welcome (How to Read This Documentation)

This folder is structured as a **progressive, self-contained course** designed for anyone seeing the S2SCAN project and its Mission Control web dashboard for the first time—especially a faculty reviewer, viva examiner, or peer researcher. It covers everything from *why Earth orbit needs an autonomous negotiation protocol*, to *exact mathematical proofs and 200,000-trial empirical results*, to a *button-by-button guide of every screen in the live software*.

### Reading Order (Zero to Advanced)

| Part | File | What You Will Learn |
|---|---|---|
| **Part 1** | [01_PROBLEM_WORTH_AND_REAL_WORLD_STAKES.md](./01_PROBLEM_WORTH_AND_REAL_WORLD_STAKES.md) | Why manual ground collision avoidance is breaking under mega-constellations (300k–355k manoeuvres/year), why competitors hide fuel, and why *aborting* a negotiation can cause a crash. |
| **Part 2** | [02_PRIOR_RESEARCH_AND_WHAT_IS_STILL_UNSOLVED.md](./02_PRIOR_RESEARCH_AND_WHAT_IS_STILL_UNSOLVED.md) | Detailed comparison against 29 cited research works (MPC, SPARCAS, EigenTrust, Blockchains, SPRT, ML CuSum, Covariance Realism)—showing exactly what already exists and the 3-part gap S2SCAN fills. |
| **Part 3** | [03_THEORY_PROTOCOLS_AND_MATHEMATICS.md](./03_THEORY_PROTOCOLS_AND_MATHEMATICS.md) | Complete walkthrough of the 6-stage protocol, Fairness Formula, Behavioral Admissibility Attestation (BAA) & Residual Lie Space $R(O)$, Pedersen Fiat-Shamir ZKP, State-Dependent Safe-Abort (PSA/ISA/AI proofs), and Peer Reputation. |
| **Part 4** | [04_DATASETS_SIMULATIONS_AND_RESULTS.md](./04_DATASETS_SIMULATIONS_AND_RESULTS.md) | Every dataset (CelesTrak SGP4 TLEs, Space-Track/Kelvins schemas, deterministic 200k simulations), Tables 4–9, Figures 4–8, Section 5.9 SHA-256 verification, ethical trade-offs, and honest limitations. |
| **Part 5** | [05_SYSTEM_ARCHITECTURE_AND_CODEBASE.md](./05_SYSTEM_ARCHITECTURE_AND_CODEBASE.md) | Module-by-module code map (FastAPI, Python crypto/ZKP/BAA/Safe-Abort/Reputation/Registry, UDP binary CCSDS sockets, SGP4 + RK4 $J_2$ physics), plus an honest Real-vs-Modeled breakdown. |
| **Part 6** | [06_WEB_DASHBOARD_WALKTHROUGH.md](./06_WEB_DASHBOARD_WALKTHROUGH.md) | How to launch the dashboard (`python backend/server.py`) and a **complete visual tour of every tab, slider, radar view, 3D globe, popup, and reference summary**. |
| **Part 7** | [07_TEACHER_LIVE_DEMONSTRATION_SCRIPT.md](./07_TEACHER_LIVE_DEMONSTRATION_SCRIPT.md) | **Live presentation & teacher demo script**: what to click, what to say at every step, how to compare Baseline Collision (`No S2SCAN`) vs. Diverted Safe Orbit (`S2SCAN Active`), and rapid viva examiner Q&A. |

---

## Executive 60-Second Summary

> **One-Sentence Problem Statement:**  
> *How can two mutually distrusting satellites—with no shared central authority, no common payment system, tight second-level collision deadlines, private fuel budgets, and an unreliable communication channel—autonomously agree on who should manoeuvre in a way that catches dishonest fuel lies, refuses to reward intentional communication drops, and remains physically safe even when negotiation fails?*

**What S2SCAN Achieves (Measured & Verified in Software):**
1. **Behavioral Admissibility Attestation (BAA):** Closes the *Commit-Reveal Commitment–Truth Gap* by cross-checking fuel claims (`LOW`, `MEDIUM`, `HIGH`) against independently observed manoeuvres. Fraudulent offloading drops linearly from **`33.29% -> 0.0%`** as observation richness $p_{\text{obs}}$ rises from `0 -> 1`, and rational attackers stop lying completely once **$p_{\text{obs}} \ge 0.50$**.
2. **State-Dependent Safe-Abort Supervisor:** Closes the **`49.97%` (`~50.2%`)** legacy inclination fallback loophole by binding abort rules to protocol stage: **`0.0%`** dropper advantage once committed (Case 2), and **`0.0%`** pre-commit gain once mutual burn reaches $m = 1.0$ ($2.0\times$ fuel cost trade-off, Case 3). Satisfies **PSA**, **ISA**, and **AI**.
3. **Bounded Fairness & Registry Attestation:** Attesting non-fuel terms via Ed25519 space-registry certificates plus BAA limits formula manipulability from **`100%`** down to **$83.15\% \to 0.0\%$**, strictly bounded by $R(O)$.
4. **5-Strike Persistent Reputation Defense:** Preserves **`54.3%–82.2%`** of an honest victim satellite's propellant over 120 repeated hostile encounters (compared to **`0.0%` remaining / `100%` depleted** without reputation), backed by SQLite persistence and Ed25519-signed gossip sync.
5. **Reproducible Verification & Interactive Twin:** Every chart (Figures 4–8) and Table (4–9) is deterministically reproducible byte-for-byte via SHA-256 checksums ([verify_simulations.py](../backend/verify_simulations.py)), and integrated directly into a browser-based 2D/3D digital twin driven by real CelesTrak SGP4 orbits + RK4 $J_2$ thrust physics.
