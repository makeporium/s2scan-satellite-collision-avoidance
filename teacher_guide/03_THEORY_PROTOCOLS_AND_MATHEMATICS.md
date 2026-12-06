# Part 3: Theory, Protocol Flow, Formulas & Proofs (From Basics to Advanced)

This guide explains **exactly how S2SCAN works under the hood**, starting from simple everyday analogies and building step by step to every formula and security proof in the report and research paper.

---

## 1. The Big Idea: How Two Distrusting Satellites Negotiate in Seconds

Imagine two drivers approaching a narrow single-lane bridge from opposite sides in heavy fog. Neither driver knows how much fuel the other car has left, neither trusts the other driver's word, there is no traffic cop at the bridge, and their phones might cut out at any second.

S2SCAN solves the orbital version of this problem in **six structured stages** lasting only seconds:

```mermaid
flowchart LR
    S1["1. Discover\n(< 5 km & Pc >= 1e-4)"] --> S2["2. Authenticate\n(Ed25519 + Nonce)"]
    S2 --> S3["3. Exchange\n(Sealed SHA-256 Envelope ONLY)"]
    S3 --> S4["4. Reveal & Negotiate\n(Open Envelopes + BAA + Fairness W)"]
    S4 --> S5["5. Commit\n(Check Hashes + Dual Ed25519 Lock)"]
    S5 --> S6["6. Verify / Execute\n(Fire Thrusters & Check Radar > 5 km)"]
```

### Stage-by-Stage Plain-English Walkthrough

1. **Stage 1 — Discover (`CONJUNCTION_ALERT`):**  
   One satellite's onboard computer notices another object is predicted to pass closer than roughly **5 km** with a collision probability ($P_c$) above roughly **1 in 10,000 ($10^{-4}$)**. It opens a peer-to-peer radio/optical link with the other satellite.
2. **Stage 2 — Authenticate (`AUTH_REQUEST` / `AUTH_RESPONSE`):**  
   Before sharing any operational claim, both satellites prove who they are using **Ed25519 digital signatures** and a one-time random number (a **nonce**).  
   - *In simple words:* A digital signature proves the message came from the real satellite, and the fresh random nonce proves a hacker isn't replaying yesterday's recorded message.
3. **Stage 3 — Exchange (`STATE_EXCHANGE` — Sealed Envelopes Only):**  
   To protect business/military secrets, neither satellite ever shares its exact fuel in kilograms or percentage. Instead, each spacecraft sorts its fuel into one of **three rough buckets**:
   - **`LOW`**: under $1/3$ ($< 33.3\%$)
   - **`MEDIUM`**: between $1/3$ and $2/3$ ($33.3\%\text{–}66.7\%$)
   - **`HIGH`**: above $2/3$ ($\ge 66.7\%$)
   
   **How the Sealed Envelope works:** Each satellite picks a secret 16-byte random password (called a **salt**) and feeds `FuelCategory:Salt` into the **SHA-256 hash function**, producing a scrambled 64-character fingerprint (a **commitment hash**). In Stage 3, **ONLY the scrambled hash is transmitted** (`[SEALED_SHA256_COMMITMENT]`). Neither satellite sees the other's category until *both* have locked in their sealed envelopes! *(Earlier prototype code sent the plaintext category in Stage 3; that leak has been fixed in this software.)*
4. **Stage 4 — Reveal, Check & Negotiate (`ENVELOPE_REVEAL` + `BAA` + `Fairness`):**  
   Now both satellites open their envelopes by revealing `(FuelCategory, Salt)`. Each computer performs three checks:
   - **Check 1 (Hash Match):** Recomputes `SHA-256(FuelCategory:Salt)`. If it does not equal Stage 3's hash, the peer cheated mid-way and is rejected immediately (`REJECT_BYZANTINE`).
   - **Check 2 (BAA Check):** Compares the revealed fuel claim against recent manoeuvres independently observed by ground radar or the peer's own sensors (Section 3 below).
   - **Check 3 (Fairness Formula):** Runs the identical fairness formula on both satellites to compute a weight $W_A$ and $W_B$. **Whichever satellite has the lower weight moves.**
5. **Stage 5 — Commit (`CONSENSUS_LOCK`):**  
   Both satellites digitally sign the agreed mover ID and burn magnitude using Ed25519 so neither side can later deny agreeing.
6. **Stage 6 — Verify / Execute (`THRUSTER_CONFIRM`):**  
   The chosen satellite fires its thrusters. Both confirm via tracking that their separation increases safely past **5 km** ($P_c$ falls to $\sim 10^{-9}$), and both save a digitally signed audit log for human ground engineers to review later.

---

## 2. The Fairness Formula & Hard Physical Rules (Section 5.7.1)

### Simple Intuition
Think of each satellite's **Weight $W_i$** as a *"difficulty / protection score"*:
- **High score $W_i$** = expensive or dangerous for this satellite to move $\rightarrow$ **shield this satellite** from moving.
- **Low score $W_i$** = plenty of fuel and cheap to recover $\rightarrow$ **this satellite should perform the avoidance burn**.

### Exact Mathematical Equation

$$W_i = \alpha \cdot \text{cost\_move}_i + \beta \cdot w_{\text{fuel}}(\text{cat}_i) + \gamma \cdot \text{priority}_i + \delta \cdot \text{formation}_i + \eta \cdot \text{recovery}_i - \text{penalty}(\text{reputation}_i)$$

Where each symbol means:

| Term | Coefficient (Default) | What It Measures (Plain English) | How It Is Computed in Software |
|---|---:|---|---|
| **Maneuver Cost** | $\alpha = 0.25$ | How big of a velocity push ($\Delta v$) is needed right now | $\min(1.0,\ \Delta v / 2.0)$ |
| **Fuel Scarcity** | $\beta = 0.30$ | How low the satellite's fuel bucket is | `LOW` $= 0.9$, `MEDIUM` $= 0.5$, `HIGH` $= 0.1$ |
| **Mission Priority** | $\gamma = 0.20$ | How urgent/valuable its mission is (1–10 scale) | $\text{priority} / 10.0$ *(Registry-attested)* |
| **Formation Penalty** | $\delta = 0.15$ | Whether moving breaks a multi-satellite synchronized cluster | $0.0$ if solo, else $\text{coupling\_multiplier}$ (e.g. $3.4$) *(Registry-attested)* |
| **Recovery Cost** | $\eta = 0.10$ | Fuel/time needed afterwards to climb back to its slot | $\min(1.0,\ \text{recovery\_cost} / 1.5)$ *(Registry-attested)* |
| **Reputation Penalty** | $0.60$ | Trust deduction applied if the satellite lied in past encounters | $0.60 \times (1.0 - \text{trust\_score})$ subtracted from $W_i$ (clamped $\ge 0$) |

### Worked Example (In Plain Arithmetic)
Suppose **Satellite A (`STARLINK-3104`)** has `82%` fuel (`HIGH` $\Rightarrow w_{\text{fuel}} = 0.1$) and **Satellite B (`ONEWEB-0412`)** has `18%` fuel (`LOW` $\Rightarrow w_{\text{fuel}} = 0.9$), both with normal priority `5` ($\text{priority}/10 = 0.5$), no formation (`0`), recovery `0.35`, $\Delta v = 0.45\text{ m/s}$, and clean reputation (`1.0`):
- **Sat A:** $0.25(0.225) + 0.30(\mathbf{0.1}) + 0.20(0.5) + 0 + 0.10(0.233) - 0 = \mathbf{0.2096}$
- **Sat B:** $0.25(0.225) + 0.30(\mathbf{0.9}) + 0.20(0.5) + 0 + 0.10(0.233) - 0 = \mathbf{0.4496}$
- Because $W_A = 0.2096 < W_B = 0.4496$, **Satellite A (high fuel) automatically burns**, sparing low-fuel Satellite B!

### Absolute Overrides ($W_i = \infty$)
No math formula is ever allowed to push a dangerous or impossible manoeuvre. Three conditions force $W_i = \infty$ (strictly shielded):
1. **Crewed Spacecraft (`is_crewed`):** Astronauts on board (e.g. ISS, Tiangong, Crew Dragon) never move for an unmanned commercial craft.
2. **Non-Manoeuvrable / Debris (`is_defunct` or no thrusters):** Dead spacecraft cannot fire thrusters.
3. **Treaty-Locked GEO Slot (`is_geo` + `has_itu_constraint`):** Geostationary satellites hold tight ITU orbital boxes ($\pm 0.05^\circ$).  
*(If both satellites have $W_i = \infty$—for instance, a crewed vehicle meeting dead debris—the system reports `ESCALATE_GROUND_OPS` and notifies flight control immediately.)*

### Signed Registry Certificates & Why We Cannot Let Satellites Self-Declare Non-Fuel Terms
If satellites could just type `priority = 10` or `is_formation = True`, every satellite would lie about those numbers too and cheat **100% of the time** (`Section 6.4`). In S2SCAN, non-fuel attributes (`priority`, `is_formation`, `recovery_cost`, `is_geo`, `is_crewed`) must carry an **Ed25519 certificate signed by the Space Registry Authority** (`backend/registry_attestation.py`).  
**Connection to Economic Theory (Gibbard–Satterthwaite Theorem `[27]`):** That classic theorem proves *no voting/allocation rule with $\ge 3$ outcomes can ever be 100% cheat-proof and 100% efficient without money*. Because S2SCAN turns *"who moves"* into a **2-choice outcome** fed by Registry-verified inputs except for private fuel, **fuel is the only manipulable input**—so total formula manipulability is mathematically locked down to the Residual Lie Space $R(O)$!

### Rubinstein Time-Discounting ($D(t)$)
To discourage satellites from stalling until the last second, the utility/urgency discount shrinks exponentially as the deadline nears:

$$D(t) = \exp\!\left(-\frac{\lambda}{\text{TCA} - t}\right)$$

As elapsed time $t$ approaches $\text{TCA}$, $(\text{TCA} - t)$ shrinks, $D(t)$ plunges toward zero, and delay penalties climb steeply—forcing rational craft to agree in 1–2 rapid rounds rather than stalling.

---

## 3. Innovation 1: Behavioral Admissibility Attestation (BAA) & Zero-Knowledge Range Proofs

### The Commit-Reveal Loophole
Stage 3's sealed envelope catches a cheater who tries to **switch** their answer after peeking at the peer (`hash_matched == False`).  
**But what if Satellite B has 85% fuel (`HIGH`), writes `"LOW"` inside its sealed box right at Stage 3, and reveals `"LOW"` honestly with the matching salt at Stage 4?**  
- Hash verification **passes** (`SHA256("LOW:salt") == commit_hash`)!
- Commit-reveal alone detects **0%** of these pre-meditated lies, allowing a dishonest satellite to unfairly dump burns onto honest peers **`33.3%`** of the time!

### How BAA Solves It (Plain English + Math)
S2SCAN looks at the satellite's **independently witnessed recent actions** (for instance, big orbital burns recorded by ground Space Surveillance Networks or the other satellite's own radar over recent orbits):
1. Suppose independent tracking saw Satellite B fire large thrusters recently (establishing a minimum physical fuel capability lower bound $L_B \in \{\text{LOW}, \text{MEDIUM}, \text{HIGH}\}$).
2. Compare claimed category against $L_B$:
   - **Rule:** If $\text{Claim}_B < L_B$ (for example, claiming `LOW` right after firing enough propellant to require `MEDIUM` or `HIGH`), **the claim is physically impossible and rejected!**
3. **What if nobody happened to watch Satellite B recently?**  
   Then $L_B = \text{None}$, so BAA cannot reject the claim without risking false accusations. That remaining blind spot is called the **Residual Lie Space, $R(O)$**:

   $$R(O) = \frac{1}{3} \cdot (1 - p_{\text{obs}})$$

   where $p_{\text{obs}} \in [0, 1]$ is **Observation Richness** (the probability an independent monitor witnessed recent behaviour).
   - At $p_{\text{obs}} = 0$ (total blindness), $R(O) = 33.3\%$ (identical to unprotected commit-reveal).
   - At $p_{\text{obs}} = 1$ (100% monitored), $R(O) = 0.0\%$.
   - **Rational Deterrence Tipping Point:** For a rational satellite that only lies when expected benefit exceeds expected penalty/loss, once monitoring reaches **$p_{\text{obs}} \ge 0.50$**, expected dishonesty profit drops below zero—so **rational lying drops straight to `0.0%`** even though observations aren't 100%!
   - **Sensor Noise ($\varepsilon = 0.02$):** Real radar tracking is slightly noisy, causing an honest satellite to be falsely flagged roughly **`2%`** of the time—an honest trade-off noted in Chapter 7.

### Real Zero-Knowledge Proof Upgrade (Pedersen + Fiat-Shamir OR-Sigma NIZKP)
Alongside categorical BAA, how can a satellite prove it has at least enough fuel for the burn ($\text{true\_fuel\%} \ge \text{threshold\%}$, e.g. $\ge 15\%$) **without revealing its true fuel %**?  
- **Plain-English Analogy:** Imagine proving to a bouncer that your age minus 18 is $\ge 0$ by locking each binary digit (`0` or `1`) of your extra years inside locked Pedersen boxes, and proving each box holds *only* `0` or `1` without opening any box.
- **Software Implementation (`backend/anti_cheat_crypto.py`):** Uses a **7-bit Pedersen Bit-Decomposition + Fiat-Shamir 1-out-of-2 CDS OR-Sigma NIZKP** over the 1024-bit RFC 2409 safe prime ($p = 2q + 1$, generators $g = 2$ and $h$):
  1. Compute secret surplus $\Delta = \text{round}(\text{true\_fuel\%} - \text{threshold\%}) \in [0, 127]$.
  2. Commit to each bit $b_i \in \{0, 1\}$: $C_i = g^{b_i} h^{r_i} \pmod p$, and check homomorphic product $\prod_{i=0}^{6} C_i^{2^i} \equiv C_{\Delta} \pmod p$.
  3. Attach a non-interactive Fiat-Shamir OR-Sigma proof showing every $C_i$ is either $h^{r_i}$ (bit `0`) or $g \cdot h^{r_i}$ (bit `1`), revealing **zero bits of information** (`disclosed_secret = None`) while allowing instant independent verification (`verify_zkp_range_proof`).

---

## 4. Innovation 2: The State-Dependent Safe-Abort Supervisor & Formal Proofs

### Why Simple Fail-Safe Rules Fail
On board each satellite, S2SCAN splits software into two isolated processes (Report Figure 3):
1. **The Main Negotiation Logic** (handles Stages 1–6 network messages).
2. **A Simple, Independent Safety Supervisor (Watchdog)** that monitors the countdown to impact and intervenes automatically if messages vanish or time runs out.

- **Why the Naive Backup Rule Is Broken:** A naive watchdog uses a fixed tie-breaker like *"if the radio cuts out, the satellite with smaller orbital inclination moves, and the other stays put."* Because radio drops look identical to jamming, any satellite favoured by that tie-breaker can **intentionally drop the connection and skip burning fuel ~50% of the time** (`49.97%` empirical / `50.2%` report).

### S2SCAN's 4-Case State-Dependent Solution (`backend/safe_abort.py`)
The watchdog refuses to use one blind rule—instead, **its fallback depends on how far the negotiation progressed**:

| Abort Timing / Stage | Safe-Abort Supervisor Action | Fuel Spent `(A, B)` | Can Dropping Ever Pay Off? |
|---|---|---:|---|
| **Case 1 (`Stage >= 5`):** Dual-signed agreement already exists | Execute the signed agreement cleanly | Honest `(1, 0)` or `(0, 1)` | **No (`0%` gain)** |
| **Case 2 (`Stage == 4`):** Sealed commitments already opened & verified | Compute the exact honest formula winner from committed inputs and execute it | Identical to honest outcome | **No (`0%` gain)** |
| **Case 3 (`Stage <= 3`):** Link dies *before* commitments are locked | **Both satellites fire a symmetric mutual burn $m$** (`CASE_3_PRE_COMMIT_MUTUAL_BURN`) | `(m, m)` — total **$2m\times$** honest cost | Only at $m < 1.0$; at **$m = 1.0$, `0.0%` exploitable!** |
| **Case 4 (Near Deadline $\text{TCA}$):** Clock hits critical safety threshold | Immediate emergency collision-avoidance burn + signed incident log written post-hoc | Guaranteed physical separation | Non-exploitable if preceded by Case 3 ($m=1$) |

### The 3 Formal Verification Properties (IEEE Section VII-F)
Rather than picking arbitrary sweep parameters, the Safety Supervisor satisfies three analytical theorems jointly:
1. **PSA (Physical-Safety-under-Abort):** Every terminated trace (complete *or* aborted) achieves minimum safe orbital separation before TCA—*zero collisions*.
2. **ISA (Incentive-Safe-Abort):** For every rational satellite $i$, Utility(Abort) $\le$ Utility(Complete Honestly)—meaning **intentionally breaking the link can never leave a satellite better off** (achieved in Case 2 identically, and in Case 3 once mutual burn $m = 1.0$).
3. **AI (Attribution-Independence — *not* Artificial Intelligence):** Because real spacecraft cannot reliably tell solar/thermal noise from intentional packet dropping within milliseconds, **the fallback rule depends solely on prior committed protocol state, never on real-time blame guessing**. Accident and sabotage receive the exact same fail-safe response.

---

## 5. Innovation 3: Local Pairwise Reputation & Signed Gossip Defense

Even with BAA active, suppose an attacker tries a **Fuel-Draining Attack**: over 120 consecutive encounters, the same liar always claims `LOW` fuel hoping some encounters go unwitnessed ($1 - p_{\text{obs}}$) so the honest neighbour slowly burns down to `0%` fuel.

### How S2SCAN Stops It (`backend/reputation.py`)
1. **Strike Tracking:** Each satellite tracks a local database (persisted in SQLite `s2scan_reputation.db`) of prior negotiation partners. Whenever BAA proves a claim contradicted observed burns (`!admissible`), that peer receives **+1 strike** and loses trust (`trust_score -= 1 / 5`).
2. **Fairness Shielding Penalty:** Low `trust_score` reduces the peer's weight $W_i$ by $0.60 \times (1 - \text{trust\_score})$, making past cheaters *more* likely to take future burns.
3. **5-Strike Quarantine (`flagged = True`):** After `strikes >= 5`, offload is denied—the flagged repeat offender can no longer shift avoidance burns onto its honest neighbour (subject only to safety overrides like crew/debris).
4. **Lightweight Signed Gossip Sync:** Without heavy proof-of-work blockchains (`[19]`), peers can optionally exchange **Ed25519-signed snapshots** (`export_signed_snapshot` / `merge_peer_snapshot`) so strike counts merge monotonically (forged snapshots fail signature verification).
