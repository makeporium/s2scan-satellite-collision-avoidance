# Part 6: Complete Web Dashboard Walkthrough & Teacher Live Demo Guide

This guide is a **visual map of the entire browser platform** for anyone opening S2SCAN for the first time.

---

## 1. How to Launch & Open the Platform

1. Open a terminal in the project root (`c:\Users\astro\Desktop\College Ayush\PRJ`) and run:
   ```powershell
   python backend/server.py
   ```
   *(No `npm run dev` or separate build server is needed — FastAPI serves both the web frontend and all Python math/physics engines together.)*
2. Open Chrome / Edge / Brave and visit **`http://127.0.0.1:8000`**.
3. Check the **Layout & Top-Right Status**:
   - **Left Navigation Rail:** Deep navy sidebar containing the **5 core software screens** (`Console`, `Theory`, `Crypto`, `Datasets`, `Results`), plus a **Daylight / Night Theme toggle** (moon icon) at the bottom-left.
   - **Top Header Strip:** Shows `S2SCAN PROTOCOL`, live context KPIs (`ACTIVE SATELLITES 18,049`, `DAILY CDMs ~600,000`, `STARLINK BURNS 822 / day`, `ISL LATENCY 12.4 ms`), and in the top-right orbital horizon badge: **`PYTHON 3.12 ENGINE ACTIVE [PORT 8000]`** alongside the UTC clock. That confirms your browser is connected live to Python ([server.py](../backend/server.py)).

---

## 2. Screen-by-Screen Guide to the 5 Core Software Tabs

Look down the left navigation rail. Here is what every screen shows and does:

### 1. `Console` — Live Digital Twin & Protocol Cockpit
This is the primary interactive flight-control dashboard, organized cleanly from top to bottom:

1. **Top 6-Stage Progress Stepper (`#protocolStagesBar`):**  
   Lights up each stage as negotiation executes:  
   `1. Discover` $\rightarrow$ `2. Authenticate` $\rightarrow$ `3. Exchange (Sealed)` $\rightarrow$ `4. Reveal & Negotiate (BAA)` $\rightarrow$ `5. Commit (Lock)` $\rightarrow$ `6. Verify / Execute`.
2. **Action Toolbar:**
   - **Top Row:** **Conjunction Scenario** dropdown (8 built-in scenarios: Standard LEO fuel asymmetry, treaty-locked GEO satellite, 3-satellite formation cluster, Non-maneuverable defunct debris, Byzantine fuel liar, 30% packet loss, Crewed spacecraft priority, and 3-Way Debris Cascade) + **`▶ STEP PROTOCOL`**, **`▶ AUTO RUN`**, and **`↻ RESET`**.
   - **Bottom Row:** **`INJECT BYZANTINE FAULT`** (loads Scenario 5 where Satellite B holds 85% `HIGH` fuel internally but claims `LOW`), **`INJECT PACKET DROP`** (loads Scenario 6 with 30% radio drop probability), and the live **`STATUS`** pill showing the active Python solver decision.
3. **Above-the-Fold 2-Column Workspace:**
   - **Left — `INTER-SATELLITE ORBITAL CONJUNCTION GEOMETRY`:**
     - Toggle between **`2D RADAR`** and **`3D GLOBE`** (click & drag to rotate Earth in 3D, scroll to zoom), adjust zoom (`- 1.0x +`, `RESET`), or toggle `Covariance` and `Vectors`.
     - Displays the floating **NASA Red-Alert Conjunction** HUD, translucent Earth, `TCA THREAT ZONE` covariance ellipse, satellite callout cards, and the bottom-left **`SGP4+RK4 RTN`** inset plotting Python's SGP4 pre-burn track (red dashed) vs. post-burn RK4 $J_2$ avoidance curve (green solid).
     - **Timeline Scrub Bar & Footer Stats:** Scrub backward/forward toward closest approach and inspect **Time to TCA**, **Miss Distance**, and **Collision Risk ($P_c$)**.
     - Every **`[WHAT]`** and **`[WHY]`** button opens a daylight explainer modal: `[WHAT]` gives plain-English meaning, real-world analogy, and safe/warning/critical threshold cards; `[WHY]` shows the formatted mathematical equation and step-by-step arithmetic using your live numbers.
   - **Right — `S2SCAN MESSAGE TRACE LOG`:**
     - Streams every transmitted protocol frame live (`● Live Feed`). In **Stage 3**, confirm `fuelCategory` reads `[SEALED_SHA256_COMMITMENT]` (zero plaintext leak). In **Stage 4**, watch `ENVELOPE_REVEAL_BAA` either catch and clamp a dishonest liar or warn when an unobserved lie sits inside Residual Lie Space $R(O)$.
4. **Below the Fold — Telemetry, Cockpit, Hazard Matrix & Failsafe Hierarchy:**
   - **Dual Satellite Telemetry Cards (`Satellite A` & `Satellite B`):** Propellant level, $\Delta v$, priority, mobility/ITU lock, live Python GIM cost weight, and Stage 2/3 Ed25519 signature / SHA-256 commitment hashes.
   - **`FLIGHT DYNAMICS & PHASE-2 DEFENSE OVERRIDE CONSOLE`:**
     - Propellant sliders (`Sat A` / `Sat B`) and Craft Classifications (`Commercial`, `GEO ±0.05°`, `Crewed`, `Scientific`, `Debris`) to trigger $W_i = \infty$ shields live.
     - Rubinstein urgency countdown ($D(t) = e^{-\lambda/\Delta t}$), burn vector (`Radial-Out +R`, `In-Track +I`, `Cross-Track +C`), and $\Delta v$ magnitude slider.
     - **Phase-2 Controls:** **Observation Richness ($p_{\text{obs}}$)** slider with live **$R(O)$** readout, **`Independent SSN Observation (Sat B Past Burn Detected)`** checkbox, **Peer Trust Score (`Sat B`)** slider with `0 / 5 strikes` pill, and **Safe-Abort Fallback Rule** selector + **Pre-Commit Mutual Burn ($m$)** slider.
     - Command overrides: `SOLVE NASH BARGAINING`, `COMMAND SAT A BURN`, `COMMAND SAT B BURN`, `COLLISION TEST (HOLD COURSE)`, and `3-WAY CLUSTER`.
   - **Spacecraft Technical Showcase & Conjunction Hazard Matrix** and **S2SCAN 4-Tier Failsafe Hierarchy** (`L1`–`L4`).

---

### 2. `Theory` — Fairness Formula, Overrides & Registry Studio
- **Left Panel (`Fairness Coefficients (Section 5.7.1 Formula)`):** Shows the typeset multi-attribute cost equation:
  $$W_i = \alpha \cdot \mathrm{cost}_{\mathrm{move}}(\Delta v_i) + \beta \cdot w_{\mathrm{fuel}}(\mathrm{cat}_i) + \gamma \cdot \mathrm{priority}_i + \delta \cdot \mathrm{formation}_i + \eta \cdot \mathrm{recovery}_i - \mathrm{penalty}(\mathrm{rep}_i)$$
  with live sliders for $\alpha, \beta, \gamma, \delta, \eta$ and a **`LOAD 3-WAY CLUSTER SCENARIO`** button.
- **Right Panel (`Live Game Theory Resolution`):** Displays the assigned mover, live $W_A$ vs. $W_B$ weight breakdown from Python (`/api/game_theory/solve`), **Category $w_{\text{fuel}}$ (`0.9 / 0.5 / 0.1`)**, **Reputation Penalty Deduction**, **Nash Product**, **Rubinstein Urgency $D(t)$**, and **ITU Registry Attestation (`VERIFIED_BY_ITU-SPACE-REGISTRY-ROOT-2026`)**.

---

### 3. `Crypto` — Ed25519, BAA, Pedersen ZKP & Live UDP Socket Simulator
Contains four interactive security panels:
1. **Mutual Ed25519 Authentication Handshake:** Shows public keys and anti-replay nonces ($N_A \parallel N_B$).
2. **SHA-256 Categorical Commitment Scheme:** Shows hidden true fuel, 256-bit salt, commitment hash, and formatted proof rule (`SHA-256(cat_fuel || salt) ≡ H_commit`), with `[WHAT]`/`[WHY]` buttons.
3. **Zero-Knowledge Proof & Behavioral Admissibility Audit:**
   - Toggle **`Independent SSN Observation (Lower Bound = HIGH)`** and click **`Execute Live Python Ed25519 + BAA Audit (/api/crypto/verify)`**.
   - Calls Python live to test a `LOW` claim from an `85%`-full satellite: displays **BAA Verdict**, **Hash Match**, **Ed25519 signature**, and **Pedersen + Fiat-Shamir OR-Sigma ZKP** status (`VERIFIED CRYPTOGRAPHICALLY (RFC-2409 1024-bit)`).
4. **Live Dual-Process UDP Socket Telemetry & Safe-Abort Link Simulator (Bottom Full-Width Card):**
   - Adjust **Drop Rate (`0%–100%`)**, **Force Drop Stage (`Stage 3 Pre-Commit`, `Stage 4 Committed`, `Stage 5 Dual-Signed`)**, and **Fallback Mode (`Fixed Safe-Abort (m=1.0)` vs. `Legacy Inclination`)**, then click **`FIRE UDP LOOPBACK NODES NOW`**.
   - Watch real localhost UDP sockets transmit binary 128-byte CCSDS frames (`TX_` / `RX_` / `DROP_` / `SAFE_ABORT`), verify zero plaintext leak in Stage 3, and trigger Safe-Abort Cases 1–4.

---

### 4. `Datasets` — Real CelesTrak SGP4 Ephemeris & Industry Schemas
- **Top Table (`Authentic Space Conjunctions from CelesTrak SGP4`):** Displays **24 real conjunction events** (`CJ-0001` .. `CJ-0024`) propagated from cached CelesTrak Starlink TLEs via `sgp4`/`skyfield` with miss distances (m), relative speeds (km/s), altitudes (km), and severity.
  - Click **`Load into Sim`** on any row to transfer that real encounter directly into **`Console`** and stream its SGP4+RK4 trajectory.
- **Middle 4-Card Catalog & Bottom Table:** Reference schemas for **CelesTrak Starlink Ephemeris**, **Space-Track CDMs**, **ESA Kelvins Challenge**, and **ESA DISCOS Database** (`CDM-2026-89421`, `KELVINS-EVT-10492`, etc.).

---

### 5. `Results` — Chapter 6 Empirical Proof, Charts & SHA-256 Verification
**This is the scientific proof screen matching Chapters 5 & 6 of the report:**
- **Top 4 KPI Cards:** Live computed Phase-2 metrics (`33.29% -> 0.0%` BAA offload across `200,000` trials, `49.97% -> 0%` Safe-Abort loophole, `17.08%–19.55%` Table 5 sensitivity band, `54.27%–82.2%` victim fuel preserved).
- **Live Re-Run & Verification Controls:**
  - **`RE-RUN 200K SIMULATION & REGENERATE CHARTS`:** Recomputes all 5 Monte Carlo sweeps (`seeds 42, 99, 7, 11, 23`) and redraws the daylight Matplotlib figures dynamically.
  - **`RUN SECTION 5.9 SHA-256 VERIFICATION`:** Runs the double-run reproducibility check (`2 × 200,000` trials), $p_{\text{obs}}=0/1$ boundary tests, Table 5 sensitivity check, and manual traces — printing a live **5/5 PASS table** with matching Run-1 and Run-2 SHA-256 hashes.
- **Interactive Figure Gallery (`Figure 4`–`Figure 8`):** Switch cleanly between **Figure 4** (BAA & Rational Deterrence), **Figure 5** (Reputation Fuel-Draining Curves), **Figure 6** (Tables 4 & 5), **Figure 7** (Table 6 Safe-Abort Trade-Off), and **Figure 8** (Table 7 Manipulability Bound).
- **Complete Live Tables (`Tables 4, 5, 6, 7, 8, 9` & `Section 6.1 Rational Threshold`):** Every table populated live from Python JSON with 95% Wilson confidence intervals.

---

## 3. Five Live Experiments You Can Show Your Teacher in Under 5 Minutes

### Demo 1: Why Cryptographic Commitments Aren't Enough (and How BAA Catches Liars)
1. In **`Console`**, click **`INJECT BYZANTINE FAULT`** (loads Scenario 5: `ROGUE-OPERATOR-SAT`).
2. Leave **Independent SSN Observation** *UNCHECKED* and click **`▶ AUTO RUN`**. Point out to your teacher:
   - Stage 3 transmitted **only** `[SEALED_SHA256_COMMITMENT]` (zero telemetry leaked).
   - At Stage 4, because *no external sensor watched Satellite B*, the lie slipped undetected inside the **Residual Lie Space $R(O)$** (`Warning: Unobserved LOW claim`).
3. Click **`↻ RESET`**, check **`Independent SSN Observation (Sat B Past Burn Detected)`**, and click **`▶ AUTO RUN`**.
   - At Stage 4, **BAA catches the impossible `LOW` claim**, clamps Satellite B back to `HIGH`, logs a **Reputation Strike**, and assigns the avoidance burn to the dishonest peer!

### Demo 2: Closing the Safe-Abort Loophole Over Live UDP Sockets
1. Open **`Crypto`** and scroll to the **Live Dual-Process UDP Socket Telemetry & Safe-Abort Link Simulator**.
2. Set **`Force Drop Stage = Force Drop at Stage 3 (Pre-Commit)`** and **`Fallback Mode = Legacy Inclination (50.2% Loophole)`**, then click **`FIRE UDP LOOPBACK NODES NOW`**. Point out the exploitable legacy drop loophole.
3. Switch **`Fallback Mode = Fixed Safe-Abort (m=1.0)`**, click **`FIRE UDP LOOPBACK NODES NOW`** again, and point out real UDP loopback datagrams firing `CASE_3_PRE_COMMIT_MUTUAL_BURN` with `2.0×` cost and **zero gain for dropping comms**.

### Demo 3: How Persistent Reputation Stops Fuel-Draining Attacks
1. In **`Console`**, scroll to the Cockpit and drag Satellite B's **`Peer Trust Score`** down toward `0.20` (`4 / 5 strikes`).
2. Switch to **`Theory`** and show how Satellite B's weight $W_B$ drops due to the **Reputation Penalty** (`-0.48`), shifting maneuver responsibility onto the historical offender — and point out **ITU Registry Attestation** protecting non-fuel parameters.

### Demo 4: Real CelesTrak SGP4 Orbits & RK4 $J_2$ Burn Physics
1. Open **`Datasets`** and pick any real conjunction event (for example `CJ-0001`), then click **`Load into Sim`**.
2. Switch between **`Radial-Out (+R)`**, **`In-Track (+I)`**, and **`Cross-Track (+C)`**, click **`SOLVE NASH BARGAINING`**, and point to the **green post-burn curve inside `SGP4+RK4 RTN`** and the **`3D GLOBE`** view showing Python's integrated orbit separation.

### Demo 5: Proving Scientific Honesty & Reproducibility Live
1. Open **`Results`**.
2. Show **Figures 4 and 5** matching your report chapter, and scroll through **Tables 4–9**.
3. Click **`RUN SECTION 5.9 SHA-256 VERIFICATION`** live during your presentation to prove both `200,000`-trial runs produce byte-for-byte identical SHA-256 hashes and pass all 5 automated scientific checks.
