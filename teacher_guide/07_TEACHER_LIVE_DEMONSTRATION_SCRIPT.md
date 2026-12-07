# Part 7: Teacher Live Demonstration Script & Presentation Playbook

Use this script when presenting **S2SCAN** live to your faculty mentor, viva panel, or reviewer. It tells you **exactly what to click**, **what changes visually on screen**, **why it happens in math/protocol**, and **what to say aloud**.

---

## 0. Pre-Demo 30-Second Setup Check

1. Start the unified FastAPI + Python 3.12 backend from the project root:
   ```powershell
   python backend/server.py
   ```
2. Open **`http://127.0.0.1:8000`** in Chrome / Brave / Edge and press **`Ctrl + Shift + R`** once so all scripts load fresh.
3. Point to the top-right header pill:
   > *"This green **`PYTHON 3.12 ENGINE ACTIVE [PORT 8000]`** badge shows the browser is connected live to our real Python crypto, BAA, game-theory, SGP4, and UDP engines—nothing here is canned static data."*

---

## 1. Visual Map: How to Read the Radar Plot During a Demo

Before clicking scenarios, take **15 seconds** to explain the two visual states of the `Console` radar canvas so the examiner immediately understands what is happening:

| Visual State on Radar | What Is Drawn on Screen | Meaning |
|---|---|---|
| **Without S2SCAN Running**<br>(`STATUS: READY` or `⚠ Show Collision (No S2SCAN)` ON) | Red/amber **dashed crossing orbits** converging into one shared TCA point $\rightarrow$ **`NO S2SCAN ACTIVE: ORBITAL COLLISION AT TCA!`** + red pulsing shockwave (`0.0 m IMPACT`). | **The Counterfactual Baseline:** Neither satellite knows the other's propellant or intention; if no coordination occurs, they slam into each other at TCA (`~14.8 km/s`). |
| **With S2SCAN Executed**<br>(`AGREED` / `FALLBACK`) | Faint red dashed **Ghost Collision Path** kept for reference + **`BURN Δv`** beacon + **solid thick emerald/amber curve** bending cleanly around TCA + **`AVOIDED • [SATELLITE] PATH CHANGED`** + expanded green covariance ellipse. | **The Protocol Effect:** You visually see *where they would have crashed* vs. *the exact new trajectory* carved after running the 6-stage negotiation. |
| **Continuous Loop & Timeline Scrub** | Orbital pass replays smoothly (~9.4s + brief 1.6s outcome hold) so you can see both the approach burn and separation continuously. | Click **`⏸ PAUSE`** to freeze any frame, drag **`Scrub Timeline`** to inspect TCA (`0.0 s`) or mid-burn, or click **`▶ PLAY`** to resume/replay. |

> [!TIP]
> At any moment *after* running a scenario (`AGREED` or `FALLBACK`), click **`⚠ Show Collision (No S2SCAN)`** right under the timeline bar to flip back and show your teacher what that **exact scenario** would have looked like *without* S2SCAN (red impact shockwave at `0.0 m`), then click **`✓ Back to S2SCAN Safe Path`** to snap back to the diverted emerald path!

---

## 2. Step-by-Step Live Demonstration Sequence (~8–10 Minutes)

### Demo 1 — Open With the Danger, Then Solve Standard LEO Asymmetry (`scen_leo_standard`)
*Goal: Prove S2SCAN prevents collision, protects privacy during negotiation, and visibly changes only the higher-fuel satellite's orbit.*

1. Keep **`1. Standard LEO: Fuel Asymmetry (80% vs 20%)`** selected. **Wait 4–6 seconds before clicking anything** so the satellites reach TCA (`0.78`).
2. **What happens:** Both dashed orbits meet at TCA and flash **`NO S2SCAN ACTIVE: ORBITAL COLLISION AT TCA!`** (`0.0 m`).
3. **What to say:**
   > *"Right now S2SCAN hasn't run yet—both Starlink-3104 (82% fuel) and OneWeb-0412 (18% low fuel) converge cleanly to 0 meters at TCA and collide. Let's run the autonomous 6-stage protocol."*
4. Click **`▶ AUTO RUN`**.
5. **What happens:**
   - Top stepper highlights **Stages 1 $\rightarrow$ 6** ending green (`STATUS: AGREED [PYTHON 3.12: STARLINK-3104]`).
   - Scroll slightly or inspect the **Message Trace Log**: point out **Stage 3 (`STATE_EXCHANGE`)** showing **`"fuelCategory": "[SEALED_SHA256_COMMITMENT]"`** (*zero plaintext leak before both commit!*).
   - Point directly to the Radar canvas & `SGP4+RK4 RTN` inset:
     - **`STARLINK-3104` (Sat A)** ignites at **`BURN Δv`** (`0.45 m/s`), shifts onto the **solid green trajectory**, and expands miss distance from **`142 m` $\rightarrow$ `5,397.0 m`** ($P_c = 1.84\times 10^{-3} \rightarrow 1.10\times 10^{-9}$).
     - **`ONEWEB-0412` (Sat B)** stays cleanly on its trajectory, preserving its precious `18%` propellant.
6. Toggle **`⚠ Show Collision (No S2SCAN)`** $\rightarrow$ let the examiner see the counterfactual crash $\rightarrow$ click **`✓ Back to S2SCAN Safe Path`**!

---

### Demo 2 — Hard Treaty Constraint: GEO Slot Protection (`scen_geo_leo`)
*Goal: Show that S2SCAN encodes physical/legal hard overrides ($W_i = \infty$), not naive "fuel-only" math.*

1. In **Conjunction Scenario**, select **`2. GEO Slot Constraint vs LEO Crossing [GEO Protection]`**.
2. Notice the **visual change immediately**: **`SES-17-GEO`** renders on a wide high-altitude GEO belt (`35,786 km (GEO) | 0.35 km/s`) inside a dashed **ITU $\pm 0.05^\circ$ slot box** (`ITU SLOT RESTRICTED`), while **`AST-BLUWALKER`** sits on an inclined crossing orbit (`550 km`).
3. Click **`▶ AUTO RUN`**.
4. **What happens:**
   - Python evaluates $W_{\text{SES-17}} = \text{INFINITY (CONSTRAINED)}$ vs. finite cost for `AST-BLUWALKER`.
   - Top-right pill switches to **`BURNING • AST-BLUWALKER (SAT B) DODGES`** $\rightarrow$ **`AVOIDED • AST-BLUWALKER (SAT B) PATH CHANGED`**.
   - Even though `SES-17-GEO` has propellant (`65%`), **`AST-BLUWALKER` (Sat B)** bends off the collision orbit (`Δv = 0.60 m/s`, resolved miss distance **`6,210.0 m`**) so `SES-17-GEO` never loses its ITU geostationary slot.

---

### Demo 3 — Human Life & Zero-Propulsion Priority (`scen_non_maneuverable` & `scen_crewed_override`)
*Goal: Prove S2SCAN handles unpowered debris and crewed spacecraft unconditionally.*

1. Select **`4. Non-Maneuverable / Defunct Object`** and click **`▶ AUTO RUN`**:
   - Point out Sat B (**`DEFUNCT-COSMOS-DERELICT`**): propellant reads **`0% (NONE)`**, icon tumbles as broken debris (`NO PROPULSION (DEFUNCT)`), $W_B = \infty$.
   - **`STARLINK-2290` (Sat A)** immediately diverts (`5,385.0 m` safe separation).
2. Next, select **`7. Crewed Spacecraft Encounter (ISS / Dragon)`** and click **`▶ AUTO RUN`**:
   - Point out **`CREW-DRAGON-ENDEAVOUR`** (`4 CREW (WEIGHT = INF)`): despite `90%` propellant on Dragon, **`COMMERCIAL-IMAGER-9` (Sat A, `75%` fuel)** performs the `0.38 m/s` maneuver (`5,502.0 m` safe) to protect human safety unconditionally.
3. Click **`3D GLOBE`** in the radar header and drag/zoom briefly to show the 3D orbital perspective, then click **`2D RADAR`** back.

---

### Demo 4 — Catching a Lying Competitor: BAA + Residual Lie Space $R(O)$ (`scen_byzantine_liar`)
*Goal: Show the central Phase-2 security novelty—both its cryptographic trap AND its mathematically honest physical boundary $R(O)$.*

1. Select **`5. Adversarial: Byzantine Lying Satellite [Security Test]`** (or click **`INJECT BYZANTINE FAULT`**).
   - **What to show first (Unobserved Lie — $R(O)$ Limit):** Scroll to **`FLIGHT DYNAMICS & PHASE-2 DEFENSE OVERRIDE CONSOLE`**, uncheck **`Independent SSN Observation (Sat B Past Burn Detected)`**, leave **`▶ AUTO RUN`**:
     - `ROGUE-OPERATOR-SAT` secretly has **`85% HIGH`** fuel but seals **`LOW`** in Stage 3.
     - Without independent observation, Stage 4 logs **`RESIDUAL_LIE_SPACE_WARNING`**: *"Claim `LOW` accepted as uncontradicted inside $R(O) = 16.7\%$"*—demonstrating honestly why pure SHA-256 commit-reveal *alone* cannot catch lies without physical verification!
2. Now check **`Independent SSN Observation (Sat B Past Burn Detected)`** (`✔` checked — this is also ON by default whenever you first pick Scenario 5!), click **`↻ RESET`** $\rightarrow$ **`▶ AUTO RUN`**.
   - **What happens:**
     - **Stage 4 (`ENVELOPE_REVEAL_BAA`)** flags the contradiction (`Claimed=LOW, ObservedLB=HIGH -> REJECTED (Clamped to HIGH)`).
     - **Stage 5 (`BAA_STRIKE_RECORDED`)** logs **`"strikes": 1`** and drops peer trust **`1.00` $\rightarrow$ `0.80`** (visible live on the Cockpit **Peer Trust Score** slider!).
     - **`ROGUE-OPERATOR-SAT` (Sat B)** is denied offload and forced to execute the `0.42 m/s` avoidance burn (`5,392.0 m` safe!).

---

### Demo 5 — Intentional Packet Drop Defense: State-Dependent Safe-Abort (`scen_packet_loss`)
*Goal: Show why dropping packets mid-negotiation never rewards an attacker (`0%` gain).*

1. Click **`✉ INJECT PACKET DROP`** (or select Scenario 6). Notice status arms cleanly: **`[DROP ARMED (STAGE 3) — CLICK AUTO RUN]`**.
2. Click **`▶ AUTO RUN`**.
3. **What happens:**
   - Negotiation halts in **RED at Stage 3 (`Exchange (Sealed)`)**.
   - Status shows **`STATUS: FALLBACK [PYTHON 3.12: BOTH_SYMMETRIC]`**.
   - Trace log outputs **`CASE_3_PRE_COMMIT_MUTUAL_BURN`** (`m = 1.00`, `advantage_gained_by_dropper: 0`).
   - On the radar, **BOTH** `SWARM-BEE-44` (`0.46 m/s`) and `SPIRE-LEMUR-102` (`0.50 m/s`) ignite and diverge outward (**`SAFE-ABORT MUTUAL EVASION`**), proving dropping communications never forces the honest peer to shoulder a free burn alone!

---

## 3. Quick 90-Second Tour of the Other 4 Sidebar Tabs

After finishing the live maneuvers on **`Console`**, walk straight down the left navigation rail:

1. **`Theory`:**
   - Point to the formatted **Section 5.7.1 Fairness Equation** ($W_i = \alpha C_i + \beta F_i + \gamma P_i + \delta G_i + \eta R_i - \text{penalty}(T_i)$), click **`[WHY]`** to show live substituted numbers, move $\beta$ slider to see live cost recalculation from Python, and highlight **`VERIFIED_BY_ITU-SPACE-REGISTRY-ROOT-2026`**.
2. **`Crypto`:**
   - Click **`Execute Live Python Ed25519 + BAA Audit (/api/crypto/verify)`** (showing Pedersen + Fiat-Shamir ZKP + BAA output).
   - Scroll to the UDP panel, keep **Force Drop at Stage 3** selected, and click **`FIRE UDP LOOPBACK NODES NOW`** to prove real localhost UDP binary CCSDS packets trigger Safe-Abort Case 3 live.
3. **`Datasets`:**
   - Point to **`CJ-0001` .. `CJ-0024`** real **CelesTrak Starlink SGP4** conjunctions; optionally click **`Load into Sim`** on any row to pull real satellite geometry into **`Console`**.
4. **`Results`:**
   - Show the **4 KPIs** (`200,000` trials, `R(O) 33.3% -> 0.0%`, `Safe-Abort 50.0% -> 0.0%`, `Victim Fuel 54.3%–82.2%`), **Matplotlib Figures 4–8** + **Tables 4–9**, and click **`Run Section 5.9 SHA-256 Verification`** to show **`PASS`** across all 5 reproducibility checks (Run 1 SHA-256 === Run 2 SHA-256).

---

## 4. Examiner Rapid-Fire Viva Cheat Sheet

| Likely Examiner Question | Crisp 2-Sentence Answer |
|---|---|
| *"If you don't run S2SCAN, what does your simulator prove?"* | Watch the radar before clicking Auto Run (or click **`⚠ Show Collision (No S2SCAN)`**): without coordination both orbits intersect directly at TCA (`0.0 m` impact shockwave). Clicking **Auto Run** shows the exact `BURN Δv` point and solid emerald diverted path achieving >5 km safe miss distance. |
| *"Is there an ML model deciding maneuvers?"* | No—decision-making is **100% deterministic aerospace physics (SGP4 + RK4 $J_2$), exact cryptography (Ed25519, SHA-256, Pedersen ZKP), and Nash Bargaining mathematics**. Every output is deterministic and verifiable offline via SHA-256 checksums (`Section 5.9`), with zero black-box ML inference uncertainty. |
| *"How can you prove Satellite A didn't lie when saying it has LOW fuel?"* | Pure SHA-256 commitments prove consistency (`salt`), not honesty. **BAA (Section 5.2)** closes that gap by checking external SSN/telemetry observations: if prior $\Delta v$ burns prove the tank holds $\ge$ `MEDIUM`/`HIGH` propellant, BAA flags the `LOW` claim, clamps its weight, and logs a reputation strike—though if no external observation exists ($p_{\text{obs}} < 1$), lies inside Residual Lie Space $R(O) = (1 - p_{\text{obs}})/3$ honestly remain undetectable. |
| *"Where did the `-0.60(1 - T_i)` fairness penalty come from?"* | It is a **design hyperparameter** calibrated in sensitivity sweeps (Table 5), proportional to peer dishonesty (`5` strikes drop trust $T_i$ from $1.0 \to 0.0$, adding `-0.60` penalty bonus so repeat liars lose tie-breaks and offload attempts). We can vary `-0.60` via `eta`/trust weighting transparently—nothing is hidden or overclaimed. |
| *"Why would both satellites burn in Stage 3 Safe-Abort? Isn't that wasteful?"* | Only when a radio link dies **before** any binding weight commitment (`Case 3`). Because both burn `m = 1.00x`, intentionally jamming comms gives **`0.0%` economic advantage** (deterring strategic drops while guaranteeing physical separation); once a Stage 4 commitment exists (`Case 2`), the committed party is bound alone cleanly. |
| *"What runs in real Python vs. browser visuals?"* | All fairness weights, BAA verification, SHA-256 / Ed25519 / Pedersen ZKP, Safe-Abort state machine, SGP4 + RK4 $J_2$ trajectory propagation, SQLite reputation persistence, UDP binary frames, and 200k-trial Figure/Table checks run in **real Python 3.12 (`backend/`)**; the **Canvas/WebGL plot and peer crosslink timing** simulate spaceflight links locally over `127.0.0.1` for interactive visualization. |
