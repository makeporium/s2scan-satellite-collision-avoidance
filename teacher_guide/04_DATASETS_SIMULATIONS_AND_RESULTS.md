# Part 4: Datasets, Simulation Methodology, All Results (Tables 4–9, Figures 4–8) & Honest Limitations

This guide explains **where every number and dataset in S2SCAN comes from**, walks through **every experimental table and graph from Chapter 6**, explains how our **Section 5.9 automated verification checks** prove the numbers are real and repeatable, and candidly lists all current **limitations and trade-offs**.

---

## 1. Datasets Overview (Three Distinct Data Layers)

If a teacher asks *"What data is your project using—is it real satellite data or simulated?"*, the exact, honest answer is **both**, separated cleanly into three layers:

| Data Layer | Source & Format | File Location | How It Is Used |
|---|---|---|---|
| **Layer 1: Real Operational Orbital Data** | Real **Starlink Two-Line Elements (TLEs)** downloaded from CelesTrak (`STARLINK-1008`, `STARLINK-1012`, etc.), propagated via open-source `sgp4` & `skyfield` | `backend/starlink_sample.tle` $\rightarrow$ `backend/conjunction_events.csv` (**24 conjunction events**) | Powers Tab **05 DATASETS** and streams real ECI/RTN orbits + RK4 $J_2$ avoidance burns into Tab **01 CONSOLE**'s 2D Radar & 3D Globe. |
| **Layer 2: Industry Schema Catalog** | Representative formatted schemas modeled after **Space-Track CDM** (CCSDS 508.0-B-1), **ESA Kelvins** (`KELVINS-EVT-10492`), and NORAD TLEs | `js/dataset-viewer.js` (`DATASET_CATALOG.records`, 5 reference cards) | Teaches students/reviewers what real $6 \times 6$ covariance matrices (radial, in-track, cross-track $\sigma$) and CDM fields look like. |
| **Layer 3: Synthetic Fuel & Attack Benchmarks (200k Trials)** | Why synthetic? **No satellite operator publishes real propellant levels publicly.** Generated deterministically in NumPy using fixed seeds (`42, 99, 7, 11, 23`) | `backend/research_benchmarks.py` $\rightarrow$ `research_benchmarks_summary.json` + 7 CSV files (`results_*.csv`) | Evaluates BAA, Safe-Abort, Fairness Manipulability, and Reputation Defense across **200,000 encounters per experiment** (Tables 4–9, Figures 4–8). |

*(Note: Early Phase-1 1,000-trial exploration files `monte_carlo_1000_results.csv`, `experiment_results.csv`, and `adversarial_test_results.csv` remain in `backend/`, but all live UI results and report figures now use the deterministic 200,000-trial Phase-2 suite.)*

---

## 2. Exact Monte Carlo Experimental Parameters (Report Table 3)

Every benchmark in `backend/research_benchmarks.py` runs with **zero wall-clock randomness**:

| Parameter | Setting Used | Plain-English Meaning |
|---|---|---|
| Encounters per sweep ($N$) | **200,000** | Large enough that standard statistical sampling error is well below `0.5%` |
| Repeated-game attrition horizon | **2,000 satellites $\times$ 120 encounters** | Simulates long-term repeated attacks between persistent neighbours |
| Fixed PRNG Seeds | **42** (A1 BAA), **99** (Hardening), **7** (Safe-Abort), **11** (Manipulability), **23** (Reputation) | Re-running produces the exact same floating-point outputs every time |
| True Fuel Distribution | Uniform random on $[0, 1]$ | Models every satellite equally likely to hold 0% to 100% fuel |
| 3-Tier Fuel Buckets | `LOW < 1/3`, `MEDIUM 1/3–2/3`, `HIGH > 2/3` | Hides exact kg mass while dividing capability fairly (`w = 0.9, 0.5, 0.1`) |
| Observation Richness ($p_{\text{obs}}$) | Swept from **`0.0` to `1.0`** | Chance an independent radar/sensor recently saw this satellite burn |
| Sensor Noise ($\varepsilon$) | **`0.02` (`2%`)** | Chance a noisy sensor wrongly over-states true fuel by 1 bucket (causing ~2% false flags) |
| Pre-Commit Mutual Burn ($m$) | Swept **`0.3` to `1.0`** | Size of forced simultaneous burn if radio drops before commitment |

---

## 3. Experimental Results Explained (All Tables & Matplotlib Charts)

Every figure in `assets/` is generated straight from `research_benchmarks_summary.json` by `backend/generate_report_figures.py`—no hardcoded numbers! *(We also fixed a bug in the earlier plot code where the green Lie Detection curve hitting `100%` was clipped off at a `38%` y-limit and the legend overlapped data; Figure 4 now uses a dual y-axis so both curves read clearly.)*

### Experiment A1 — Catching & Deterring Fuel Lies (`Section 6.1`, `Figure 4`)
Look at [`assets/figure4_baa_results.png`](../assets/figure4_baa_results.png):
- **Left Panel (Naive Liar who *always* claims `LOW`):**
  - **Without BAA (Commit-Reveal only):** Detects **`0%`** of pre-determined lies, letting the liar wrongly dump burns onto honest peers **`33.29%`** of the time (`33.3%` in report).
  - **With BAA enabled:** Undetected illicit offloading (Residual Lie Space $R(O)$) drops cleanly in a straight line as monitoring rises:
    `33.29% (p=0.0) -> 29.98% (0.1) -> 26.62% (0.2) -> 23.28% (0.3) -> 19.95% (0.4) -> 16.64% (0.5) -> 13.31% (0.6) -> 10.06% (0.7) -> 6.72% (0.8) -> 3.39% (0.9) -> 0.0% (1.0)`.
  - Meanwhile, **BAA Lie Detection Rate** climbs from **`0% -> 100%`**, while sensor noise causes ~**`2.0%`** false flags on observed honest encounters.
- **Right Panel (Rational Attacker who checks if lying is worth the risk):**
  - Offload rate drops `33.29% (p=0.0) -> 26.62% (0.2) -> 19.95% (0.4)`—then plunges straight to **`0.0%` at `p_obs = 0.50`** and stays **`0.0%`** up to `1.0`! Because expected downside exceeds benefit once $p_{\text{obs}} \ge 0.5$, rational cheaters give up lying even without 100% surveillance.

---

### Experiment A1 Hardening — When *Both* Sides Lie & Parameter Sensitivity (`Section 6.2`, `Tables 4 & 5`, `Figure 6`)
*Wait—what if BOTH satellites try to cheat at once, or what if we picked unlucky thresholds (`1/3, 2/3`)?*

**Table 4: Both Satellites Strategic (`seed=99`, `N=200,000`):**

| Observation Richness ($p_{\text{obs}}$) | Observed Mis-Allocation Rate | Report Reference | 95% Wilson CI |
|---:|---:|---:|---|
| `0.0` | **33.51%** | 33.3% | `[33.30%, 33.72%]` |
| `0.2` | **28.55%** | 28.3% | `[28.35%, 28.75%]` |
| `0.4` | **22.63%** | 22.8% | `[22.45%, 22.81%]` |
| `0.6` | **16.15%** | 16.1% | `[15.99%, 16.31%]` |
| `0.8` | **8.49%** | 8.5% | `[8.37%, 8.61%]` |
| `1.0` | **0.00%** | 0.0% | `[0.00%, 0.00%]` |

**Table 5: Changing Thresholds & Weights at $p_{\text{obs}} = 0.5$ (`seed=99`):**

| Tested Configuration | Thresholds / Weights | Observed Mis-Allocation |
|---|---|---:|
| Even thirds (Report baseline) | `0.33 / 0.67`, `W=(0.9, 0.5, 0.1)` | **19.53%** |
| Skewed toward HIGH | `0.25 / 0.50`, `W=(0.9, 0.5, 0.1)` | **18.81%** |
| Skewed toward LOW | `0.50 / 0.75`, `W=(0.9, 0.5, 0.1)` | **17.08%** |
| Flatter cost weights | `0.33 / 0.67`, `W=(0.8, 0.5, 0.2)` | **19.55%** |
| Steeper cost weights | `0.33 / 0.67`, `W=(0.95, 0.5, 0.05)` | **19.47%** |

**Takeaway:** Across 5 completely different boundaries and weight steepnesses, mis-allocation holds steady in the narrow **`17%–20%`** band—proving the result comes from the **BAA mechanism itself**, not cherry-picked tuning!

---

### Experiment A3 — Closing the Fallback Drop Loophole (`Section 6.3`, `Table 6`, `Figure 7`)
- **Legacy Inclination Fallback (`seed=7`):** Profitable to break comms intentionally in **`49.97%`** of encounters where a satellite owes a burn (`~50.2%` in report).
- **Stage 4 Committed-State Safe-Abort:** **`0.00%`** exploitable gain—dropping gives the *exact* same mover outcome.
- **Stage 3 Pre-Commit Mutual Burn $m$ Trade-Off (`Table 6`):**

| Mutual Pre-Commit Burn ($m$) | Satellites Preferring Comms Breakdown | Total Fuel Cost vs Honest Single Move | Engineering Meaning |
|---:|---:|---|---|
| `0.3` | **50.04%** | `0.6x` | Cheaper, **still exploitable** |
| `0.5` | **50.04%** | `1.0x` | Same cost, **still exploitable** |
| `0.7` | **50.04%** | `1.4x` | Higher cost, **still exploitable** |
| `0.9` | **50.04%** | `1.8x` | Nearly double, **still exploitable** |
| **`1.0`** | **`0.00%` (Incentive-Safe)** | **`2.0x`** | **No longer exploitable—at explicit 2x fuel trade-off** |

---

### Experiment A2 — Fairness Formula Bounded Manipulability (`Section 6.4`, `Table 7`, `Figure 8`)
- If priority, formation, and recovery inputs are **unverified**, an attacker can escape manoeuvres **`100.0%`** of the time.
- Once those non-fuel fields come from **Signed ITU Registry Certificates** (`registry_attestation.py`), only private fuel can be misrepresented—bounding manipulability directly inside $R(O)$ (`seed=11`):
  `83.15% (p=0.0) -> 66.50% (0.2) -> 49.84% (0.4) -> 33.08% (0.6) -> 16.58% (0.8) -> 0.00% (1.0)`.

---

### Experiment B2 — Stopping Fuel-Draining Attacks via 5-Strike Reputation (`Section 6.5`, `Table 8`, `Figure 5`)
Each victim starts with **`90%` (`0.90`) fuel** and pays `1.5%` (`0.015`) per forced burn across **120 encounters** against a persistent liar (`seed=23`, `2,000` parallel runs, `STRIKES = 5`):

| Policy / $p_{\text{obs}}$ | Victim Mean Fuel Left after 120 Encounters | Mean Encounters to Flag Attacker | Fully Depleted Victim Runs |
|---|---:|---:|---:|
| **None (No Reputation Defense)** | **`0.0%`** *(Drained empty!)* | Never flagged | **`100.0%` of runs** |
| `p_obs = 0.2` | **54.3%** *(exact: `54.27%`)* | **25.0** encounters | `0.5%` |
| `p_obs = 0.4` | **72.8%** | **12.5** encounters | **`0.0%`** |
| `p_obs = 0.6` | **79.1%** *(exact: `79.06%`)* | **8.3** encounters | **`0.0%`** |
| `p_obs = 0.8` | **82.2%** | **6.2** encounters | **`0.0%`** |

---

### Master Evaluation Summary (Table 9)

| Objective | Without Proposed Defense | With S2SCAN Phase-2 Mechanism |
|---|---|---|
| Fuel-lie detection (1 liar) | `0%` detected; succeeds `33.29%` | $R(O) = 33.3\%(1-p_{\text{obs}})$; `0.0%` rational lies past $p_{\text{obs}} = 0.50$ |
| Fuel-lie detection (both strategic) | No check exists | Drops `33.51% -> 0.0%`; robust `17%–20%` across 5 configs at `p=0.5` |
| Backup-rule exploitation | `49.97%` (`~50%`) exploitable | `0.0%` committed; `0.0%` pre-commit at $m=1.0$ (`2.0x` cost) |
| Formula manipulation | `100.0%` manipulable | Bounded by Registry + BAA: `83.15% -> 0.0%` |
| Fuel-draining attacks | `0.0%` fuel left in `100%` runs | Preserves `54.3%–82.2%`; flags liar within `6–25` encounters |
| Safety on failure | Exploitable if dropped | Proven safe & incentive-compatible (`PSA`, `ISA`, `AI`) |

---

## 4. Section 5.9 Automated Software Verification (How We Prove Zero Bugs / No Faking)

Running `python backend/verify_simulations.py` (also runnable live via Tab **07 RESEARCH RESULTS**) performs **5 automated self-checks**:
1. **Byte-for-Byte SHA-256 Reproducibility:** Executes the entire `200,000`-trial suite twice from scratch and asserts `SHA256(Run1) == SHA256(Run2)` (`0fc7c489caa0acd2...`). Zero hidden wall-clock noise or unseeded random variation!
2. **Boundary Check ($p_{\text{obs}} = 0.0$):** Proves BAA with zero observations reduces **identically** (`33.29% == 33.29%`) to the unprotected baseline.
3. **Boundary Check ($p_{\text{obs}} = 1.0$):** Proves complete observability pushes naive offload, rational offload, both-strategic mis-allocation, and formula manipulability identically to **`0.0%`**.
4. **Sensitivity Envelope Check:** Verifies all 5 Table 5 parameter runs stay inside **`17.0%–20.0%`**.
5. **Discrete Manual Sanity Traces:** Verifies fixed-seed encounters (`LOW-vs-LOW` tie-break, honest `HIGH-vs-LOW`, BAA catching lying `HIGH` claiming `LOW`, Stage 3 sealed zero-leak check, and Safe-Abort Cases 1–4).

---

## 5. Honest Limitations & Ethical Considerations (Report Sections 6.8 & Chapter 7 / IEEE VII-H & J)

Strong academic projects state their own limits clearly:
1. **Monte Carlo Statistical Model vs Full Digital Twin:** The 200k population numbers come from categorical discrete-fuel statistical sweeps (`LOW/MEDIUM/HIGH`, Bernoulli $p_{\text{obs}}$), separate from the SGP4 + RK4 $J_2$ physics propagator driving the single-encounter digital twin. Integrating continuous fuel burns across 200k live orbital trajectories remains future scalability work.
2. **Inescapable Blind Spot ($R(O)$):** If a satellite is genuinely *never* observed ($p_{\text{obs}} = 0$), behavioural verification cannot expose it—S2SCAN truthfully reports that limit rather than pretending perfection.
3. **Ethical Cost of $m = 1.0$:** Requiring symmetric $2.0\times$ mutual fuel burns when comms fail before commitment wastes propellant during genuine innocent radio blackouts in order to deter sabotage. Mission operators must weigh that safety tax carefully.
4. **Appealing ~2% False Positives:** Sensor imprecision ($\varepsilon = 2\%$) occasionally falsely accuses an honest satellite; real deployment needs an out-of-band human Mission Ops dispute-appeal process.
5. **Open Future Problems (Chapter 7):**
   - Multi-satellite (3+ active manoeuvrable craft) simultaneous fairness & envelope swapping (beyond pairwise negotiation + 3rd-body debris corridor avoidance).
   - Preventing covariance-inflation lying (`[11, 12]`) and handling actively malevolent/destructive actors who want a crash rather than fuel savings.
   - Using ML anomaly detectors (`[24, 25]`) to raise $p_{\text{obs}}$ safely against adaptive adversaries (`[26]`), plus formal machine-checked theorem-prover verification (Lean / Coq / TLA+) of PSA/ISA/AI.
