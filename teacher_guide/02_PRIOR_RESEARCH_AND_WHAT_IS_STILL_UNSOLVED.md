# Part 2: Prior Research Landscape — What Is Already Solved vs What S2SCAN Solves

When presenting S2SCAN to a faculty committee, the most important academic question is:  
> *"What parts of this problem already have published research papers, and what exact gap does your project solve that none of those papers solved?"*

This document maps **every research stream cited in Chapter 3 / IEEE Section III** (`[11]`–`[29]`) directly against S2SCAN.

---

## 1. Existing Research Streams & Their Exact Gaps

### Stream A: Decentralised Multi-Agent Path & Collision Coordination (`[14], [15], [27], [28]`)
- **What is already solved:**  
  Decentralised coordination algorithms (`[28]`) allow aircraft, robots, and spacecraft to plan trajectories directly with each other without needing a central control tower. For selfish agents, *mechanism design* frameworks—rules crafted so cheating backfires—like **SPARCAS (`[14]`, Das et al., 2019)** and scalable MAPF mechanisms (**Friedrich et al., IJCAI 2024 `[15]`**) mathematically prove telling the truth gives the best payoff.
- **Why it does not solve S2SCAN's problem:**  
  1. Honest decentralised planners (`[28]`) **assume everyone tells the truth** about their remaining fuel/cost.  
  2. Payment-based mechanisms (`[14], [15]`) rely on *buying* honesty: either winners pay losers in a shared currency, or a trusted referee holds escrow money (`[27]`). Competing companies and rival nations in orbit have **no shared payment system and no shared referee**.

### Stream B: Privacy-Preserving Cryptographic Conjunction Assessment (`[16], [17], [18]`)
- **What is already solved:**  
  Recent cryptographic works (**Encrypted $P_c$ Computation, 2025 `[16]`** and **Blanton et al., ACM WiSec 2026 `[17]`**) use **Secure Multi-Party Computation (MPC)**—encrypted math where two sides compute an answer together without seeing each other's raw inputs—so satellites can check collision risk while keeping their exact positions secret. Separately, **Hirt et al. (`[18]`, Graceful Degradation in MPC)** define how ordinary protocols stop safely when a participant cheats.
- **Why it does not solve S2SCAN's problem:**  
  - MPC keeps a secret *while calculating*, NOT **whether the secret input was honest in the first place**! If Satellite B puts a lie (`"fuel = LOW"`) into an encrypted formula, the math faithfully gives the wrong winner.
  - Classical safe-abort (`[18]`) assumes stopping harms nobody—false in orbit where stopping risks a crash.

### Stream C: Covariance Realism, Unannounced Manoeuvre Detection & ML Anomaly Detectors (`[11], [12], [13], [23], [24], [25], [26]`)
- **What is already solved:**  
  Space surveillance statisticians and astrodynamicists have published strong tools to check *orbital behaviour*:
  - **Carpenter & Markley (NASA Goddard, 2010 `[23]`):** Uses a running statistical check (**SPRT**) on tracking errors to notice when a satellite quietly fired its engines without telling anyone.
  - **Hejduk / Vallado & Seago (`[11], [12]`):** Checks **covariance realism**—catching satellites that exaggerate how uncertain their orbit is so they appear riskier than they really are.
  - **Newman & Hejduk (NASA, 2024 `[13]`):** Automates routine manoeuvre-threshold guidelines.
  - **Roberts (MIT, 2021 `[24]`) & Franzblau et al. (2025 `[25]`):** Uses **machine learning** and change-detection math (**CuSum**) to guess when and what style of thruster firing took place.
  - **Bhargava (Purdue, 2019 `[26]`):** Proves anomaly detectors lose accuracy once a smart attacker learns how the detector works and avoids triggering it.
- **Why they do not solve S2SCAN's problem:**  
  Every single one of these detects **what a satellite physically did (or its position error)**—*none of them check whether a satellite's self-reported negotiation claim (`fuel = LOW`) is logically consistent with its observed thrust history*, nor do they close protocol-abort incentives! (However, S2SCAN explicitly builds *on top* of routine tracking observations produced by such systems, turning passive SSA data into an on-negotiation truth filter.)

### Stream D: Peer Reputation Systems & Satellite Blockchains (`[19], [20], [21], [22]`)
- **What is already solved:**  
  - **EigenTrust (`[22]`, Kamvar et al., 2003):** Calculates community trust scores from peer votes without a boss.
  - **Satellite Blockchain Proposals (`[20], [21]`):** Propose shared digital ledgers for LEO collaboration (`[20]`) and space-debris logs (`[21]`).
  - **Probert et al. (IEEE Access, 2025 `[19]`):** Tests distributed ledgers against satellite CPU/battery/storage limits—showing heavy blockchains (like Proof-of-Work mining) are far too slow and power-hungry for onboard flight computers.
- **Why they do not solve S2SCAN's problem:**  
  EigenTrust assumes *majority peer opinion equals truth* (vulnerable to small colluding groups), and blockchains are a *storage medium*, not a method to verify whether a spacecraft's fuel assertion contradicts physical laws or to neutralize link-drop evasion. S2SCAN avoids heavy global blockchain overhead altogether by maintaining local persisted pairwise reputation + signed audit snapshots.

---

## 2. Prior Work Gap Matrix (Report Table 1 & Table 2)

### Prior Quantitative Results vs. This Project (Table 1)

| Study / Method | What It Measures | Key Reported Finding | Exact Gap Closed by S2SCAN |
|---|---|---|---|
| **Carpenter & Markley (`[23]`)** | SPRT on tracked position residuals | Flags unannounced manoeuvres once enough position error accumulates | Detects *that* a burn occurred, not whether a negotiated fuel/priority claim is honest |
| **ValladCodeSprintIo & Seago; Hejduk (`[11, 12]`)** | Covariance realism | Identifies inflated positional uncertainty vs tracking residuals | Audits position uncertainty estimates, not fuel reserves or protocol abort |
| **Roberts; Franzblau et al. (`[24, 25]`)** | ML & CuSum manoeuvre classifiers | Automatically detects & classifies manoeuvre occurrence | Identifies trajectory shifts, does not validate negotiation assertions |
| **Bhargava (`[26]`)** | Adversarial anomaly detection | Detection drops when an adversary adapts to a known detector | Highlights limits of empirical detection—acknowledged explicitly via S2SCAN's $R(O)$ |
| **Kamvar et al. — EigenTrust (`[22]`)** | P2P community reputation | Reduces malicious interactions if colluders remain a minority | Relies on peer consensus rather than physical observation checks |
| **Probert et al. (`[19]`)** | DLT feasibility on satellites | Heavy PoW blockchains fail spacecraft latency/energy budgets | Storage design guidance, not a negotiation/anti-cheat verification protocol |
| **Das, Nath & Saha — SPARCAS (`[14]`)** | Payment-based truthful path finding | Truthful reporting is optimal under side-payments | Requires shared monetary payments unavailable across nations/operators |
| **This Project — S2SCAN** | **BAA + Safe-Abort + Local Reputation** | **Residual lie space $R(O)$ drops `33.3% -> 0.0%`; rational deterrence past $p_{\text{obs}} = 0.5$; `50.2% -> 0%` fallback loophole closed** | **First integrated, non-monetary, decentralised protocol verifying physical claim consistency and incentive-safe abort** |

### Feature Comparison Across Paradigms (Table 2)

| Approach | No Central Controller | Honest Without Payment | Checks Physical Truth | Proven Safe & Unexploitable if Negotiation Fails |
|---|:---:|:---:|:---:|:---:|
| Ground-mediated (today's system) | No | N/A | No | N/A |
| Decentralised cooperative negotiation (`[28]`) | **Yes** | No | No | No |
| Payment-based mechanisms (`[14, 15]`) | **Yes** | No *(needs currency)* | No | No |
| Privacy-preserving MPC (`[16, 17]`) | **Yes** | Partial *(inputs unverified)* | No | No |
| Satellite blockchains (`[20, 21]`) | **Yes** | No | No | Not addressed |
| **S2SCAN (This Project)** | **Yes** | **Yes *(within bound $R(O)$)*** | **Yes *(via BAA + Registry)*** | **Yes *(PSA, ISA, AI proven)*** |

---

## 3. Explicit Threat Model (Report & IEEE Section IV)

To keep proofs honest, S2SCAN states clearly what an attacker **can** and **cannot** do:

- **Adversary Capabilities (What the software assumes a dishonest satellite CAN do):**
  1. Behave rationally and selfishly—it will lie about fuel, attempt to distort weights, or intentionally break communications *if and only if* doing so lowers its expected burn cost.
  2. Correctly execute formatting, SHA-256 hashing, and Ed25519 signatures (the adversary attacks *semantic truthfulness* and *channel timing*, not cryptography primitives).
  3. Trigger silent communication loss that is locally indistinguishable from natural radio/pointing noise.
- **Cryptographic & Environmental Boundaries (What the adversary CANNOT do):**
  1. Forge another satellite's Ed25519 digital signature or break a SHA-256 commitment before reveal ($2^{-256}$).
  2. Control external ground/peer SSA sensors (which are modelled as honest external monitors available with probability $p_{\text{obs}}$, with occasional ~2% sensor overestimation noise $\varepsilon$).
