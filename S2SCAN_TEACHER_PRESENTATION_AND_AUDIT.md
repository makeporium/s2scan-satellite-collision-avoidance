# S2SCAN Project Guide: Report Summary, Software Architecture, Datasets & Honest Verification Audit

**Purpose of this document:** A complete walkthrough for presenting S2SCAN to your teacher/examiner—covering what was stated in the Chapter 5–6 report, what is newly implemented in the codebase, how all datasets work, and an honest audit of what is genuinely real/connected versus simulated/schematic.

---

## 1. What Was Stated in the Report (The Core Idea)

### The Problem
Two satellites operated by competing companies or different nations are predicted to pass dangerously close (miss distance $< 5\text{ km}$, collision probability $P_c \ge 10^{-4}$). Today, ground operators negotiate manually by email/phone over 45 minutes to several hours. S2SCAN automates this directly satellite-to-satellite in seconds without a central arbiter or monetary payments—**while solving three adversarial security problems**:

1. **Dishonest Fuel Claims:** A satellite with `HIGH` fuel can falsely claim `LOW` fuel inside a cryptographic commitment so the honest peer takes the fuel-burning manoeuvre. Standard commit-reveal prevents *changing* a claim after seeing the peer's claim, but **cannot detect a lie written into the envelope from the start**.
2. **Communication-Drop Loophole (Safe-Abort):** In regular computer security, aborting is safe. In orbit, aborting can cause a collision. A naive backup rule (like comparing orbital inclination) lets one satellite know in advance it won't have to move under fallback—giving it a **~50% incentive to intentionally drop communications** (which looks indistinguishable from radio interference).
3. **Repeated Fuel-Draining Attacks:** Without memory across encounters, a persistent liar can repeatedly offload avoidance burns onto an honest neighbour until the victim's propellant reaches `0%`.

### The Three Report Innovations Implemented
1. **Behavioral Admissibility Attestation (BAA — Sec. 5.7.2 & 6.1):**
   - Fuel is quantized into 3 privacy-preserving categories: `LOW` ($< 1/3$), `MEDIUM` ($1/3\text{–}2/3$), `HIGH` ($\ge 2/3$).
   - Each satellite checks its peer's revealed claim against independently observed behaviour (e.g., recent burns tracked by Space Surveillance Networks / peer radar).
   - Unobserved lies fall inside the **Residual Lie Space** $R(O) = \frac{1}{3}(1 - p_{\text{obs}})$. As observation richness $p_{\text{obs}}$ rises from `0` to `1`, fraudulent offload falls from `33.3%` to `0.0%`, and a rational attacker stops lying completely past $p_{\text{obs}} \ge 0.50$.
2. **State-Dependent Safe-Abort Supervisor (Sec. 5.7.3 & 6.3):**
   - **Case 1 (Stage $\ge 5$, dual-signed agreement exists):** Execute the signed manoeuvre (`0%` drop gain).
   - **Case 2 (Stage 4, verified commitments exist):** Derive fallback deterministically from the committed statements (`0%` drop gain).
   - **Case 3 (Stage $\le 3$, pre-commit breakdown):** Both satellites perform a symmetric mutual burn $m$. At $m = 1.0$, neither satellite gains by dropping comms (`0%` exploitable, at an explicit $2.0\times$ total fuel cost trade-off), closing the `50.2%` legacy inclination loophole.
   - **Case 4 (Deadline T-guard near TCA):** Forces guaranteed collision-free emergency fallback regardless of whether comms failed accidentally or maliciously (*Attribution-Independence*).
3. **Local Pairwise Reputation Defense (Sec. 5.7.4 & 6.5):**
   - Proven BAA contradictions add a strike (`STRIKES_THRESHOLD = 5`) and reduce the peer's trust score, lowering its shielding weight $W_i$ in the fairness formula and denying offload once flagged. Across 120 repeated encounters, this preserves `54.3%–82.2%` of victim fuel vs `0.0%` without reputation.

---

## 2. What Is New in the Project Software

| Module | What Was Added / Upgraded |
|---|---|
| `backend/behavioral_admissibility.py` | 3-tier `LOW/MEDIUM/HIGH` quantization, `derive_observed_lower_bound`, `evaluate_claim`, and $R(O)$ calculation. |
| `backend/safe_abort.py` | Independent `evaluate_safe_abort` Safety Supervisor (Cases 1–4 + legacy `inclination` mode for side-by-side comparison). |
| `backend/reputation.py` | `ReputationTracker` with 5-strike flagging, trust decay, fairness penalty (`compute_fairness_penalty`), and signed incident logs. |
| `backend/game_theory_engine.py` | Added Section 5.7.1 + 5.7.4 `calculate_fairness_weight` ($w_{\text{fuel}} \in \{0.9, 0.5, 0.1\}$, $\alpha\text{–}\eta$, hard overrides, reputation penalty) & `resolve_fairness_comparison`. |
| `backend/satellite_agent.py` & `backend/anti_cheat_crypto.py` | Fixed **Stage 3 plaintext leak** (Stage 3 now transmits `[SEALED_SHA256_COMMITMENT]` only), unified 3-tier categories, replaced mock prefix signatures with real **Ed25519** (`cryptography`), and wired BAA auditing into Stage 4. |
| `backend/p2p_socket_node.py` | Genuine UDP loopback binary CCSDS exchange (`run_socket_exchange_simulation`) with Ed25519 per-packet checks, Stage-3 sealed commits, and configurable packet drop / Safe-Abort fault injection. |
| `backend/research_benchmarks.py` | Deterministic `N = 200,000` (and `2,000 × 120` attrition) simulation suite using seeds `42, 99, 7, 11, 23` with zero wall-clock timestamps and 95% Wilson CIs. |
| `backend/generate_report_figures.py` | Generates **Figures 4–8** in `assets/` directly from `research_benchmarks_summary.json` (fixing Figure 4's previously clipped y-axis and overlapping legend). |
| `backend/verify_simulations.py` | Section 5.9 verification suite: double-run SHA-256 byte-for-byte identity, `p_obs=0` and `p_obs=1` boundary checks, 5-config sensitivity band (`17–20%`), and hand-traced scenario assertions. |
| `backend/server.py` + `index.html` + `js/*.js` | Added Cockpit knobs (`p_obs`, SSN burn toggle, Peer Trust, Fallback Mode, Mutual Burn $m$), Tab 04 BAA + UDP Safe-Abort controls, fixed Tab 05 SGP4 CSV field mappings, and unhid Tab **07 RESEARCH RESULTS** showing live Tables 4–9, Figures 4–8, and SHA-256 verification. |

---

## 3. Datasets Overview (How to Explain Every Dataset to Your Teacher)

The project uses **three distinct datasets**, each serving a specific purpose:

1. **Real Satellite Ephemerides & SGP4 Conjunction Dataset (`backend/conjunction_events.csv`)**
   - **Source:** Real Starlink Two-Line Element (TLE) orbital data downloaded from CelesTrak (`backend/starlink_sample.tle`, e.g., `STARLINK-1008` NORAD `44714`, `STARLINK-1012` NORAD `44718`).
   - **Processing:** `backend/orbital_pipeline.py` propagates TLEs using `sgp4` and `skyfield`, detects close approaches over a time window, and computes 2D Gaussian Foster Collision Probability ($P_c$).
   - **Where shown:** Tab **05 DATASETS** -> *"Authentic Space Conjunctions from CelesTrak SGP4 (24 Events)"*. Clicking **Load into Sim** transfers the real satellite names, miss distance, relative velocity, and $P_c$ into the live Simulator Console.

2. **Curated Reference Conjunction Catalog (`js/dataset-viewer.js`)**
   - **Source:** Representative historical/formatted reference records inspired by **Space-Track CDM** (CCSDS 508.0-B-1), **ESA Kelvins Collision Avoidance Challenge**, and **CelesTrak TLE** schemas (`CDM-2026-89421`, `KELVINS-EVT-10492`, etc.).
   - **Purpose:** Lets a reviewer inspect standard Space-Track covariance fields (`radial / in-track / cross-track sigma`) and TLE line formats alongside the live SGP4 pipeline.

3. **200,000-Trial Deterministic Research Benchmark Datasets (`backend/research_benchmarks_summary.json` & `backend/results_*.csv`)**
   - **Source:** Generated directly by `backend/research_benchmarks.py` with fixed PRNG seeds (`42, 99, 7, 11, 23`) so every run produces the exact same SHA-256 output:
     - `results_a1_baa.csv`: Single-liar BAA vs Commit-Reveal across $p_{\text{obs}} \in [0, 1]$ ($N=200,000$).
     - `results_table4_both_strategic.csv` & `results_table5_sensitivity.csv`: Both-strategic mis-allocation & 5-config parameter sensitivity at $p_{\text{obs}} = 0.5$ ($N=200,000$).
     - `results_table6_safe_abort.csv`: Legacy inclination (`49.97%` exploitable) vs committed fallback (`0.0%`) and pre-commit burn $m \in [0.3, 1.0]$ ($N=200,000$).
     - `results_table7_manipulability.csv`: Fairness formula manipulability (`83.15% -> 0.0%`) vs `100%` unattested baseline ($N=200,000$).
     - `results_table8_reputation.csv`: Repeated-game fuel attrition ($2,000$ satellites $\times 120$ encounters).
     - `results_table9_summary.csv`: Consolidated baseline vs proposed evaluation summary.
   - **Where shown:** Tab **07 RESEARCH RESULTS** (KPIs, Figures 4–8, Tables 4–9, and live Section 5.9 SHA-256 verification).

*(Note: Legacy Phase-1 1,000-run files `monte_carlo_1000_results.csv`, `experiment_results.csv`, and `adversarial_test_results.csv` remain in `backend/` for reference, while the UI and `/api/benchmarks/summary` now serve the Phase-2 200,000-trial results.)*

---

## 4. Suggested 5-Minute Teacher Presentation Flow

1. **Start at `01 CONSOLE`:** Show the 6-stage bar (`1. Discover` $\rightarrow$ `6. Verify / Execute`). Load scenario **5 (Adversarial: Byzantine Lying Satellite)**.
   - First leave *Independent SSN Observation* **unchecked** and run: Stage 3 hides the claim inside `[SEALED_SHA256_COMMITMENT]`; Stage 4 shows the lie slipping through inside **Residual Lie Space $R(O)$**.
   - Click `RESET`, check **Independent SSN Observation (Sat B Past Burn Detected)**, and re-run: Stage 4 **BAA immediately catches and clamps the false `LOW` claim**, logs a strike, and prevents offload.
2. **Demonstrate Safe-Abort (`01 CONSOLE` or `04 CRYPTO`):** Switch Fallback Mode between *Legacy Inclination* and *Fixed Safe-Abort ($m=1.0$ vs $m=0.5$)*, and fire the live UDP Socket test (`Force Drop at Stage 3`) in Tab 04 to show real loopback packets triggering `CASE_3_PRE_COMMIT_MUTUAL_BURN`.
3. **Show Fairness Formula (`03 GAME THEORY`):** Adjust $\alpha\text{–}\eta$ or Sat B's Peer Trust slider in Tab 01 and show how real-time Python fairness weights ($W_A, W_B$) shift manoeuvre duty onto repeat offenders while respecting crewed/GEO/debris overrides.
4. **Show Real Orbits (`05 DATASETS`):** Show the 24 real SGP4/CelesTrak Starlink close approaches and click **Load into Sim**.
5. **Show Report Results & Reproducibility (`07 RESEARCH RESULTS`):** Walk through Figures 4–8 and Tables 4–9, then click **Run Section 5.9 SHA-256 Verification** live to prove all 5 verification checks pass deterministically.

---

## 5. Honest Audit: What Is Real & Connected vs What Is Simulated / Schematic

Being upfront about simulation boundaries is good engineering and matches Section 6.8 (*Honest Limitations*) of your report.

### Genuinely Real & Connected
- **FastAPI Server & UI Bridge:** `backend/server.py` serves the web app and handles live JSON calls for every active tab (`01`, `03`, `04`, `05`, `06`, `07`).
- **Real Cryptography:** Python `cryptography` generates real **Ed25519** keypairs/signatures and `hashlib` computes real **SHA-256** salted commitments; Stage 3 genuinely withholds plaintext fuel categories.
- **Real Loopback UDP Networking:** `backend/p2p_socket_node.py` opens actual `AF_INET / SOCK_DGRAM` sockets on `127.0.0.1`, serializes 128-byte CCSDS frames (`packet_codec.py`), verifies Ed25519 signatures on receipt, and triggers `safe_abort.py` on simulated drops.
- **Real SGP4 Propagation:** `backend/conjunction_events.csv` comes from `sgp4`/`skyfield` propagation over cached CelesTrak Starlink TLEs (`starlink_sample.tle`).
- **Live 200k Simulation & Plots:** All tables (Tables 4–9) and Matplotlib figures (Figures 4–8) are computed from actual NumPy code in `backend/research_benchmarks.py` and verified bit-exact by `backend/verify_simulations.py` and `tests/test_s2scan_report.py` (`8/8` passing).

### Simulated / Schematic / Fallback Parts (Do Not Misrepresent These)
1. **2D Radar & 3D Globe Visualizers (`js/orbit-visualizer.js`, `js/globe-visualizer.js`):** These are **parametric schematic visualizations** driven by scenario numbers (`missDistanceMeters`, `relativeSpeedKmS`, chosen mover)—not a live frame-by-frame 3D SGP4 orbital integrator running inside JavaScript.
2. **ZKP Range Proof (`generate_zkp_range_proof` / `generateFuelZKPProof`):** The ZKP field is a **simulated structural placeholder** (`zkp_pi_...`), not an actual zk-SNARK / Groth16 / Bulletproof circuit. The protocol's real enforcement comes from **SHA-256 commit-reveal + BAA**.
3. **Monte Carlo Encounter Model (`research_benchmarks.py`):** Uses synthetic uniform fuel fractions $U(0,1)$, 3-tier quantization, and Bernoulli observation events $p_{\text{obs}}$, rather than continuous thruster physics or full multi-orbit dynamics (as noted in Report Sec. 6.8).
4. **Offline Browser Fallback (`js/crypto-engine.js`, `js/negotiation-fsm.js`):** If the Python backend is offline, JavaScript falls back to local simplified signing (`sig_ed25519_...`). With `python backend/server.py` running, Python handles the real Ed25519, BAA, Fairness, Safe-Abort, and UDP execution.
5. **Curated Reference Table in `js/dataset-viewer.js`:** The 5 sample CDM/Kelvins/TLE rows in `DATASET_CATALOG.records` are static formatted samples; the **24 SGP4 events** above them in Tab 05 come live from Python (`conjunction_events.csv`).
6. **Hidden Legacy Draft Tabs (`tab_prj`, `tab_paper`, `tab_docs`, Viva Deck):** Kept hidden (`display: none`) in `index.html` because they contain earlier Phase-1 draft descriptions (`1,000` runs, 4 fuel categories) rather than the Phase-2 implementation.
