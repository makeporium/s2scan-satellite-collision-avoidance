# Part 1: Problem Worth, Real-World Stakes & Constraints

This document explains **why autonomous satellite-to-satellite negotiation matters right now**, what fails in today's human-operated collision avoidance workflow, and why standard computer-security intuition breaks down in Earth orbit.

---

## 1. The Growing Orbital Traffic Crisis (Real-World Numbers)

Low Earth Orbit (LEO) has transitioned from a sparsely populated domain of government missions to an industrial traffic corridor shared by commercial megaconstellations, sovereign defense satellites, crewed habitats, and tens of thousands of fragments of space debris.

### Key Empirical & Historical Facts Cited in the Report
- **Hypervelocity Encounters (~7–8 km/s):** Satellites in LEO orbit Earth at speeds around **7 to 8 km/s** (closing/relative velocities during crossing conjunctions regularly reach **10–15 km/s**, more than 10 times faster than a rifle bullet). At those speeds, even a centimeter-scale impact releases catastrophic kinetic energy.
- **Explosive Growth in Avoidance Manoeuvres:** According to SpaceX Semiannual Collision Avoidance Reports (`[1]`), Starlink satellites alone executed between **300,000 and 355,000 collision-avoidance manoeuvres in 2025**—averaging roughly **822 manoeuvres per day**. Industry projections indicate rates exceeding **1,000,000 avoidance manoeuvres per year by 2027** as additional commercial and national constellations deploy.
- **Populated Catalog & Risk Thresholds:** Over **18,000+ operational and tracked objects** (and tens of thousands of inactive payloads, spent rocket stages, and debris `[5]`) create frequent predicted close approaches (*conjunctions*). In aerospace practice (`[4]`), an alert threshold is typically triggered when predicted miss distance drops below roughly **5 km** or collision probability ($P_c$) exceeds roughly **1 in 10,000 ($10^{-4}$)**.
- **Historical Warning — Cosmos-2251 & Iridium-33 (2009) `[6]`:** An inactive Russian military satellite collided with an active commercial communications satellite at **~11.7 km/s**, instantly shattering both spacecraft into more than **1,800 tracked fragments** and thousands of smaller debris pieces. Each collision creates secondary debris that multiplies future conjunction risks—the cascading domino effect known as **Kessler Syndrome** (`[7]`).

> **Core Insight from Industry Policy Analysis (`[8]–[10]`):**  
> The primary bottleneck today is **not detecting** that two objects will come close—ground radar and Space Situational Awareness (SSA) networks already forecast conjunctions reasonably well (`[1]–[6]`). The true bottleneck is **deciding quickly, fairly, and verifiably *which* of two active satellites should burn fuel to move**, without trusting one another or waiting hours for human intervention.

---

## 2. How Collision Avoidance Works Today (And Why It Breaks)

Currently, satellite collision avoidance follows a centralized, manual, land-based loop:

```text
Ground Radar / SSA Tracking
        │  (computes predicted miss distance & Pc)
        ▼
Conjunction Data Message (CDM) generated
        │  (sent to Operator A & Operator B)
        ▼
Human Mission Operators coordinate via Email / Phone (45 min to several hours)
        │  (Who should burn fuel? What if operators distrust each other?)
        ▼
Approved Avoidance Command queued for Ground Station Pass
        │  (satellites only pass over ground dishes intermittently)
        ▼
Satellite Executes Burn (if TCA deadline has not already passed)
```

### Three Structural Failures of Today's System
1. **Manual Latency vs. Seconds Before Impact:** Coordinating across organizations via email and telephone commonly takes **45 minutes to several hours**. Yet late orbital updates, solar-activity atmospheric drag shifts, or close-range secondary debris often leave **under 30 minutes**—or only seconds—to negotiate before the Time of Closest Approach (TCA).
2. **Commercial & Military Confidentiality:** Burning thruster fuel directly shortens a satellite's operational revenue lifespan (and changes orbital phasing or imaging schedules). Operators are therefore unwilling—and for military/government missions legally forbidden—to reveal exact remaining propellant mass, delta-v efficiency, or mission objectives to rival companies or foreign governments.
3. **No Shared Arbiter Across Sovereign Boundaries:** A SpaceX Starlink satellite (USA), an Eutelsat OneWeb satellite (UK/EU), a commercial Chinese constellation craft, and a European research satellite have **no single worldwide arbiter, shared court, or shared payment currency** (`[29]`). If both operators claim moving would hurt their mission, manual coordination has no automated tie-breaker.

---

## 3. Why Naively Automating P2P Negotiation Still Fails (The 3 Sub-Problems)

Suppose we replace emails with a fast satellite-to-satellite protocol (S2SCAN) running in under 2 seconds. Three subtle **adversarial** failures immediately emerge if the protocol is built naively:

### Failure 1: The Commitment–Truth Gap (Self-Reported Fuel Lies)
Because fuel is private, satellites cannot reveal exact kilogram reserves—so they share coarse fuel categories (`LOW`, `MEDIUM`, `HIGH`) inside a cryptographic **commit-reveal** envelope (SHA-256 hash in Stage 3, opened later in Stage 4/5).  
*Why that isn't enough:* A cryptographic commitment only proves **consistency** (that a satellite did not change its mind *after* seeing its peer's claim). Nothing stops a wealthy satellite with **`HIGH` (85%) fuel** from writing **`"LOW"`** into its sealed envelope *from the beginning*! In simulation (`Section 6.1`), sealed envelopes detect **0%** of such pre-determined lies, letting the liar offload its manoeuvre onto an honest neighbour **`33.3%`** of the time.

### Failure 2: "Just Stop" Causes a Physical Collision
In almost all classical computer security protocols (TLS handshakes, financial auctions, secure multi-party computation `[18]`), if a participant detects suspicious or dishonest behaviour, the safe response is **Abort**—terminate the session and walk away at zero physical risk.  
In orbital mechanics, **disengaging does not pause physics**. Both satellites keep hurtling toward each other at **>10 km/s**. If negotiation aborts without an autonomous fallback plan, the two spacecraft can collide.

### Failure 3: The Naive Fallback Rule Loophole
To prevent crashes if messages drop, engineers naturally add a fallback rule: *"If comms are lost, each satellite uses a pre-determined deterministic tie-breaker (for example, lower orbital inclination moves, higher inclination holds still)."*  
*The hidden exploit:* Radio crosslinks over orbital horizons genuinely suffer interference and dropped packets, and **a satellite cannot tell in real time whether a missing packet came from accidental interference or deliberate jamming/dropping**. Whenever Satellite A sees its fixed fallback outcome is *"stay still (0 fuel)"* while honest negotiation would require *"burn fuel"*, Satellite A strictly profits by cutting the connection! Simulation (`Section 6.3`) shows naive inclination fallback rewards breaking communications **`~50%`** of the time (`50.2%` reported / `49.97%` exact seed run).

---

## 4. Operational Deployment Constraints Shaped the Design

Every design choice in S2SCAN obeys five hard hardware and geopolitical constraints (Section 5.4):

1. **Strict Time Constraint:** Complete negotiation—authentication, commitments, fairness check, and commit lock—must finish comfortably before the collision window closes so thrusters have time to build miss separation.
2. **Lossy, Unattributable Links:** Inter-satellite links (ISLs) experience fading, pointing jitter, and interference; the protocol cannot assume real-time forensic proof of *why* a packet dropped (*accident vs malice*).
3. **No Universal Root Authority:** While any specific pair of satellites can cross-verify through mutually trusted registries or cross-signed certificates (`[29]`), no single global server or identity root is trusted by every government and commercial firm simultaneously.
4. **Confidentiality Preservation:** Neither exact fuel mass/percentage nor proprietary payload details may leave the spacecraft in clear text.
5. **Constrained Onboard Computing & Power:** Flight computers cannot run multi-minute proof-of-work blockchains or gigabyte consensus loops (`[19]`); all cryptography and arithmetic must complete within milliseconds/seconds using minimal energy.
