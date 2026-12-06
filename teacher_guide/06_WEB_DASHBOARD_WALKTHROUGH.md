# Part 6: Complete Web Dashboard Walkthrough & Teacher Live Demo Guide

This guide is a **visual map of the entire browser platform** for anyone opening S2SCAN for the first time.

---

## 1. How to Launch & Open the Platform

1. Open a terminal in the project root (`c:\Users\astro\Desktop\College Ayush\PRJ`) and run:
   ```powershell
   python backend/server.py
   ```
   *(No `npm run dev` or separate build server is needed—FastAPI serves both the web frontend and all Python math/physics engines together.)*
2. Open Google Chrome / Edge and visit **`http://127.0.0.1:8000`**.
3. Check the **Top-Right Header**:
   - Look for the glowing status pill: **`🟢 PYTHON 3.12 ENGINE ACTIVE [PORT 8000]`**. That confirms your browser is connected live to Python (`backend/server.py`).
   - Next to it sits **`VIVA DEFENSE DECK`**, which launches a full-screen 11-slide presentation deck (`presentation-mode.js`) useful during project defense.

---

## 2. Screen-by-Screen Guide to All 10 Navigation Tabs

Look across the top navigation bar. Here is what every tab shows and does:

### Tab `01 CONSOLE` — Live Digital Twin & Protocol Cockpit
This is the primary interactive flight-control dashboard. It has five zones:

1. **Top 6-Stage Progress Bar (`#protocolStagesBar`):**  
   Lights up each stage as negotiation executes:  
   `1. Discover` $\rightarrow$ `2. Authenticate` $\rightarrow$ `3. Exchange (Sealed)` $\rightarrow$ `4. Reveal & Negotiate (BAA)` $\rightarrow$ `5. Commit (Lock)` $\rightarrow$ `6. Verify / Execute`.
2. **Action Toolbar:**
   - **Conjunction Scenario Selector:** Switch among 8 realistic scenarios (Starlink vs OneWeb fuel asymmetry, treaty-locked GEO satellite, 3-satellite formation cluster, Crewed spacecraft priority, Byzantine fuel liar, 30% packet loss, Scientific Observatory vs Commercial Imager, and 3-Way Debris Cascade).
   - **`STEP PROTOCOL` / `AUTO RUN` / `RESET`:** Advance stage-by-stage (to inspect every packet carefully) or run Stages 1–6 automatically.
   - **`INJECT BYZANTINE FAULT`:** Loads Scenario 5 where Satellite B (`85% HIGH`) deceitfully claims **`LOW`** fuel inside its commitment.
   - **`INJECT PACKET DROP`:** Loads Scenario 6 (`30%` radio loss probability) to test the Safe-Abort Supervisor.
3. **Orbital Conjunction Viewport (Top Left):**
   - Toggle between **`2D RADAR`** and **`3D GLOBE`** (click & drag to rotate Earth in 3D, scroll to zoom!).
   - Look at the **bottom-left inset inside 2D RADAR (`SGP4+RK4 RTN TRACK`)**: it plots the real Python-computed SGP4 pre-burn path (red dashed) vs the post-burn RK4 $J_2$ avoidance path (green solid after burn) centered on the target satellite!
   - **Timeline Scrub Bar & HUD Footer:** Scrub backward/forward toward closest approach and view live **Time to TCA**, **Miss Distance**, and **Collision Risk ($P_c$)**.
   - Notice every **`[WHAT]`** and **`[WHY]`** mini-button next to metrics—clicking `[WHAT]` opens a plain-English explanation; clicking `[WHY]` opens the step-by-step arithmetic derivation using your live screen numbers!
4. **Flight Dynamics & Phase-2 Defense Cockpit (Middle Left):**
   - **Propellant Sliders (`Sat A` / `Sat B`) & Craft Classifications (`Commercial / GEO / Crewed / Science / Debris`):** Change fuel tanks dynamically and see $W_i = \infty$ shields activate cleanly.
   - **Phase-2 Defense Controls:**
     - **Observation Richness ($p_{\text{obs}}$) Slider (`0%–100%`):** Automatically shows current **Residual Lie Space $R(O)$** live (`33.3%` at `0%` $\rightarrow$ `16.7%` at `50%` $\rightarrow$ `0.0%` at `100%`).
     - **Independent SSN Observation Checkbox:** Simulates ground radar / peer optical tracking confirming Satellite B recently fired major thrusters (activates BAA rejection of fake `LOW` claims!).
     - **Peer Trust Score Slider & Strikes Pill (`Sat B`):** Simulates a repeat liar (`0 / 5` down to `5 / 5 strikes (FLAGGED)`), subtracting reputation shielding from $W_B$.
     - **Safe-Abort Fallback Rule Selector & Mutual Burn ($m$) Slider:** Switch between *Fixed State-Dependent Safe-Abort + Mutual Burn $m$* (`0.3` to `1.0`) and *Legacy Inclination Rule (50.2% loophole)*.
   - **Burn Vector (`Radial-Out +R`, `In-Track +I`, `Cross-Track +C`), $\Delta v$ Magnitude Slider & Command Overrides:** Streams real SGP4+RK4 burn separation directly into Python and updates the radar!
5. **Right Column — Message Trace Log & Bottom Telemetry Cards:**
   - Displays every transmitted frame live: in **Stage 3**, confirm `fuelCategory` reads `[SEALED_SHA256_COMMITMENT]` (zero leak!). In **Stage 4**, watch `ENVELOPE_REVEAL_BAA` either catch & clamp a dishonest liar or warn when an unobserved lie falls inside $R(O)$.

---

### Tab `02 VARIABLES [105+]` — Decision Attribute Explorer
- Searchable table of **105 orbital, propulsion, mission, regulatory, and safety variables** grouped by category (`Orbital Kinematics`, `Propulsion`, `Mission Criticality`, `Formation Coupling`, `Security`, `Constraints`), showing Satellite A vs Satellite B comparison values and decision weight impact.

---

### Tab `03 GAME THEORY` — Fairness Formula, Overrides & Registry Studio
- **Left Panel:** Live sliders for $\alpha$ ($\Delta v$), $\beta$ (categorical fuel $w_{\text{fuel}}$), $\gamma$ (mission priority), $\delta$ (formation coupling), $\eta$ (recovery cost), plus a **3-Way Cluster Solver** button.
- **Right Panel:** Displays live $W_A$ vs $W_B$ weight breakdown from Python (`/api/game_theory/solve`), showing **Category `w_fuel` (`0.9 / 0.5 / 0.1`)**, **Reputation Penalty Deduction**, **Rubinstein Urgency Discount $D(t)$**, and **ITU Registry Attestation Verification (`VERIFIED_BY_ITU-SPACE-REGISTRY-ROOT-2026`)** proving non-fuel terms are Ed25519-certified.

---

### Tab `04 CRYPTO` — Ed25519, BAA, Pedersen ZKP & Live UDP Socket Simulator
Contains four interactive security panels:
1. **Ed25519 Identities & SHA-256 Envelopes:** Shows real key formats and commitment hashing (`SHA256(Category:Salt)`).
2. **Behavioral Admissibility & Pedersen ZKP Audit Card:**
   - Check/uncheck **`Independent SSN Observation (Lower Bound = HIGH)`** and click **`⚡ Execute Live Python Ed25519 + BAA Audit (/api/crypto/verify)`**.
   - Calls Python live to test a `LOW` claim from an `85%`-full satellite: shows **BAA Verdict**, **Hash Match**, **Ed25519 signature**, AND **Pedersen + Fiat-Shamir OR-Sigma ZKP** status (`VERIFIED CRYPTOGRAPHICALLY (RFC-2409 1024-bit)`).
3. **Live Dual-Process UDP Socket Telemetry & Safe-Abort Link Simulator (Bottom Full-Width Card):**
   - Adjust **Drop Rate (`0%–100%`)**, **Force Drop Stage (`Stage 3 Pre-Commit`, `Stage 4 Committed`, `Stage 5 Dual-Signed`)**, and **Fallback Mode (`Fixed Safe-Abort m=1.0` vs `Legacy Inclination`)**, then click **`⚡ FIRE UDP LOOPBACK NODES NOW`**.
   - Watch real localhost UDP sockets transmit binary 128-byte CCSDS frames (`TX_` / `RX_` / `DROP_` / `SAFE_ABORT`), verify zero plaintext leak in Stage 3, and trigger exact Safe-Abort Cases 1–4.

---

### Tab `05 DATASETS` — Real CelesTrak SGP4 Ephemeris & Industry Schemas
- **Top Table (`Authentic Space Conjunctions from CelesTrak SGP4`):** Displays **24 real conjunction events** (`CJ-0001` .. `CJ-0024`) propagated from cached CelesTrak Starlink TLEs via `sgp4`/`skyfield` with exact miss distances (m), relative velocities (km/s), altitudes (km), and Foster $P_c$.
  - Click **`Load into Sim`** on any row to transfer that real encounter directly into Tab `01 CONSOLE`!
- **Bottom Table:** Shows reference schemas from **Space-Track CDM**, **ESA Kelvins Challenge**, and **NORAD TLEs** (`CDM-2026-89421`, `KELVINS-EVT-10492`, etc.).

---

### Tab `06 ARCHITECTURE` — System Stack & Live Endpoint Diagnostics
- Contrasts browser responsibilities against Python backend modules cleanly and provides **`⚡ PING ALL PYTHON ENDPOINTS`** to verify backend health and latency in real time.

---

### Tab `07 RESEARCH RESULTS` — Chapter 6 Empirical Proof, Charts & SHA-256 Verification
**This is the main scientific proof screen matching Chapters 5 & 6 of the report:**
- **Top 4 KPI Cards:** Shows live computed Phase-2 metrics (`33.29% -> 0.0%` BAA offload across $200,000$ trials, `49.97% -> 0.0%` Safe-Abort loophole, `17.08%–19.55%` Table 5 sensitivity band, `54.3%–82.2%` victim fuel preserved).
- **Live Re-Run & Verification Controls:**
  - **`Re-Run 200k Simulation & Regenerate Charts`:** Re-computes all 5 Monte Carlo sweeps (`seeds 42, 99, 7, 11, 23`) and redraws Matplotlib charts dynamically!
  - **`Run Section 5.9 SHA-256 Verification`:** Runs the full double-run reproducibility check (`2 x 200,000` trials), $p_{\text{obs}}=0/1$ boundary tests, Table 5 sensitivity check, and manual traces—printing a live **5/5 PASS table** with matching Run-1 & Run-2 SHA-256 hashes.
- **Interactive Figure Gallery (`Figures 4–8`):** Switch cleanly between **Figure 4** (BAA & Rational Deterrence), **Figure 5** (Reputation Fuel-Draining Curves), **Figure 6** (Tables 4 & 5), **Figure 7** (Table 6 Safe-Abort Trade-Off), and **Figure 8** (Table 7 Manipulability Bound).
- **Complete Live Tables (`Tables 4, 5, 6, 7, 8, 9 & Section 6.1 Rational Threshold`):** Every table populated live from Python JSON with 95% Wilson CIs.

---

### Tabs `PRJ`, `PAPER`, `DOCS` & `VIVA DEFENSE DECK`
- **`PRJ`:** Complete rubric-aligned Project Evaluation view updated with Phase-2 `200,000`-trial results.
- **`PAPER`:** IEEE/AIAA academic paper layout synced with BAA, Safe-Abort, and Reputation scores.
- **`DOCS`:** Built-in beginner reference handbook.
- **`VIVA DEFENSE DECK`:** 11-slide modal presentation mode tailored for oral defenses.

---

## 3. Five Live Experiments You Can Show Your Teacher in Under 5 Minutes

### Demo 1: Why Cryptographic Commitments Aren't Enough (and How BAA Catches Liars)
1. In Tab `01 CONSOLE`, select **Scenario 5 (`Byzantine Lying Satellite`)**.
2. Leave **Independent SSN Observation** *UNCHECKED* and click **`AUTO RUN`**. Point out to your teacher:
   - Stage 3 transmitted **only** `[SEALED_SHA256_COMMITMENT]` (zero telemetry leaked).
   - At Stage 4, because *no external sensor watched Satellite B*, the lie slipped undetected inside the **Residual Lie Space $R(O)$** (`Warning: Unobserved LOW claim`).
3. Click **`RESET`**, now **check `Independent SSN Observation (Sat B Past Burn Detected)`**, and click **`AUTO RUN`**.
   - At Stage 4, **BAA catches the impossible `LOW` claim**, clamps Satellite B back to `HIGH`, logs a **Reputation Strike**, and assigns the burn to the dishonest peer!

### Demo 2: Closing the Safe-Abort Loophole Over Live UDP Sockets
1. Open Tab **`04 CRYPTO`** and scroll to the **UDP Socket Simulator**.
2. Set **`Force Drop Stage = Force Drop at Stage 3 (Pre-Commit)`** and **`Fallback Mode = Legacy Inclination`**, then click **`⚡ FIRE UDP LOOPBACK NODES NOW`**. Point out `exploitable = True` (`50.2%` loophole).
3. Switch **`Fallback Mode = Fixed Safe-Abort (m=1.0)`**, click **`⚡ FIRE UDP LOOPBACK NODES NOW`** again, and point out real UDP loopback datagrams firing `CASE_3_PRE_COMMIT_MUTUAL_BURN` with `2.0x cost` and **zero gain for dropping comms**!

### Demo 3: How Persistent Reputation Stops Fuel-Draining Attacks
1. On Tab **`01 CONSOLE`**, drag Satellite B's **`Peer Trust Score`** down toward `0.20` (`4 / 5 strikes`).
2. Switch to Tab **`03 GAME THEORY`** and show how Satellite B's weight $W_B$ drops due to the **Reputation Penalty** (`-0.48`), shifting the manoeuvre obligation onto the historical offender—plus show **ITU Registry Attestation** protecting non-fuel parameters.

### Demo 4: Real CelesTrak SGP4 Orbits & RK4 $J_2$ Burn Physics
1. Open Tab **`05 DATASETS`** and pick any real conjunction event (for instance `CJ-0001`), clicking **`Load into Sim`**.
2. Switch between **`Radial-Out`**, **`In-Track`**, and **`Cross-Track`**, click **`SOLVE NASH BARGAINING`**, and point to the **green post-burn curve inside `SGP4+RK4 RTN TRACK`** and the **`3D GLOBE`** view showing Python's integrated orbit separation.

### Demo 5: Proving Scientific Honesty & Reproducibility Live
1. Open Tab **`07 RESEARCH RESULTS`**.
2. Show **Figures 4 and 5** matching your report chapter, and scroll through **Tables 4–9**.
3. Click **`Run Section 5.9 SHA-256 Verification`** live during your presentation to prove both `200,000`-trial runs produce byte-for-byte identical SHA-256 hashes and pass all 5 automated scientific checks.
