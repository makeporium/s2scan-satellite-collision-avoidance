# Part 5: Software Architecture, Physics Engine, Crypto & Honest Implementation Map

This document explains **how the software engineering pieces connect**—from the browser screen down to Python engines, binary UDP loopback packets, SGP4 orbital mechanics, cryptography, SQLite persistence, and Matplotlib charts—and clearly separates what is **live real execution** versus **simulated testbed models**.

---

## 1. End-to-End System Architecture

Unlike heavy web stacks that run separate frontend (`npm run dev`) and backend servers, S2SCAN runs **one unified FastAPI + Uvicorn server** on `http://127.0.0.1:8000` serving both static browser files and live Python computation endpoints:

```mermaid
flowchart TB
    UI["Browser Digital Twin (index.html + js/app.js)\n2D Radar + SGP4 RTN Inset | 3D Globe | Tabs 01-07 + Docs/Paper"]
    Client["js/backend-client.js (REST Calls)"]
    Server["backend/server.py (FastAPI Port 8000)"]

    subgraph Core["Python Protocol & Defense Engines"]
        GIM["game_theory_engine.py\nFairness W_i, Overrides, Rubinstein D(t)"]
        BAA["behavioral_admissibility.py\n3-Tier Quantization, Lower Bound, R(O)"]
        SA["safe_abort.py\nWatchdog Cases 1-4 vs Inclination"]
        REP["reputation.py\nSQLite s2scan_reputation.db + Gossip Sync"]
        REG["registry_attestation.py\nSigned ITU Attribute Certs"]
        CRY["anti_cheat_crypto.py\nEd25519 + SHA-256 + Pedersen NIZKP"]
    end

    subgraph NetOrb["Networking & Astrodynamics"]
        UDP["p2p_socket_node.py + packet_codec.py\nReal UDP Sockets + 128B CCSDS Frames"]
        ORB["orbital_pipeline.py\nCelesTrak TLEs + SGP4 + RK4 J2 Thrust"]
    end

    subgraph Bench["Monte Carlo & Verification"]
        MC["research_benchmarks.py\nN=200k & 2k x 120 Runs"]
        FIG["generate_report_figures.py\nAssets Figures 4-8 PNGs"]
        VER["verify_simulations.py\nSHA-256 Reproducibility Check"]
    end

    UI --> Client --> Server
    Server --> Core
    Server --> NetOrb
    Server --> Bench
```

---

## 2. File-by-File Code Map (What Every Module Does)

### Python Backend (`backend/`)

| File | Plain-English Responsibility | Key Functions / Classes |
|---|---|---|
| `backend/server.py` | Main web server (`port 8000`) serving HTML/JS and handling 13 API routes. | `/api/protocol/step`, `/api/game_theory/solve`, `/api/crypto/verify`, `/api/socket/run_exchange`, `/api/orbital/trajectory`, `/api/research/benchmarks`, `/api/research/verify`, `/api/reputation/status` |
| `backend/behavioral_admissibility.py` | Sorts fuel into `LOW`, `MEDIUM`, `HIGH`, derives physical minimum fuel from observed burns, and flags impossible claims. | `quantize_fuel_pct`, `derive_observed_lower_bound`, `evaluate_claim`, `residual_lie_space_theoretical` |
| `backend/safe_abort.py` | Independent Watchdog deciding safe emergency burns on comms drop or near TCA (Cases 1–4 vs legacy inclination rule). | `evaluate_safe_abort`, `SafeAbortDecision`, `FallbackMode` |
| `backend/reputation.py` | Tracks per-satellite strike history (`STRIKES=5`), decays trust, applies fairness penalty, stores state in SQLite (`s2scan_reputation.db`), and syncs signed snapshots. | `ReputationTracker`, `export_signed_snapshot`, `merge_peer_snapshot`, `apply_fairness_penalty` |
| `backend/registry_attestation.py` | Issues and verifies Ed25519 certificates from a Space Registry root authority so satellites cannot spoof `mission_priority` or `is_formation`. | `RegistryAttestationAuthority`, `issue_certificate`, `verify_certificate` |
| `backend/anti_cheat_crypto.py` | Runs genuine **Ed25519** signing (`cryptography`), salted **SHA-256** envelopes (`hashlib`), **1024-bit Pedersen Fiat-Shamir OR-Sigma ZKP**, and combined Stage-4 auditing. | `S2SCANSecurityModule`, `generate_zkp_range_proof`, `verify_zkp_range_proof`, `audit_negotiation_claim` |
| `backend/game_theory_engine.py` | Computes Section 5.7.1 fairness weights with overrides, reputation deductions, Nash Bargaining product, and Rubinstein deadline discount $D(t)$. | `S2SCANGIMEngine`, `calculate_fairness_weight`, `resolve_fairness_comparison` |
| `backend/satellite_agent.py` | Full agent simulation tying together real Ed25519 signing, sealed Stage-3 packets (no plaintext fuel leak), BAA verification, reputation, and Safe-Abort. | `SatelliteAgent`, `export_state_packet`, `run_s2scan_negotiation` |
| `backend/packet_codec.py` & `backend/p2p_socket_node.py` | Encodes fixed binary **128-byte CCSDS Proximity-1 frames** and exchanges them between real UDP loopback sockets (`127.0.0.1`), supporting simulated drop-rate and stage fault injection. | `S2SCANPacket`, `S2SCANSocketNode`, `run_socket_exchange_simulation` |
| `backend/orbital_pipeline.py` | Downloads/caches real CelesTrak Starlink TLEs, propagates them with `sgp4` + `skyfield`, finds close approaches, and integrates 3D $\Delta v$ burns using RK4 + $J_2$ gravity. | `run_orbital_conjunction_detection`, `compute_sgp4_encounter_trajectory`, `estimate_pc` |
| `backend/research_benchmarks.py` | Executes the deterministic `200,000`-trial & `2,000 x 120` Monte Carlo suite (seeds `42, 99, 7, 11, 23`) and writes CSVs + JSON without wall-clock timestamps. | `run_a1_baa`, `run_a1_hardening`, `run_a3_safe_abort`, `run_a2_manipulability`, `run_b2_reputation_attrition`, `run_all_benchmarks` |
| `backend/generate_report_figures.py` | Generates crisp PNG graphs (`assets/figure4_*.png` .. `figure8_*.png`) straight from the computed benchmark JSON. | `plot_figure4_baa_results`, `plot_figure5_reputation_attrition`, `generate_all_figures` |
| `backend/verify_simulations.py` | Automated Section 5.9 verifier testing SHA-256 bit-exact determinism, boundary conditions, sensitivity bounds, and manual encounter traces. | `run_verification_suite` |

### Browser Frontend (`index.html`, `js/`, `css/`)

| File | Responsibility |
|---|---|
| `index.html` & `css/*` | Layout, navigation tabs (`CONSOLE`, `PRJ`, `VARIABLES`, `GAME THEORY`, `CRYPTO`, `DATASETS`, `ARCHITECTURE`, `RESEARCH RESULTS`, `PAPER`, `DOCS`, `VIVA DEFENSE DECK`), sliders, and responsive dark styling. |
| `js/app.js` | Master UI controller binding sliders/buttons, dispatching FastAPI calls, refreshing real SGP4 trajectories, and rendering Tables 4–9 + Figures 4–8. |
| `js/backend-client.js` | HTTP client talking cleanly to every `/api/*` endpoint and measuring real round-trip latency. |
| `js/negotiation-fsm.js` | Client-side 6-stage state machine syncing Python telemetry (`STAGE 3` sealed envelope -> `STAGE 4` BAA reveal -> `STAGE 5` lock -> `STAGE 6` burn or Safe-Abort). |
| `js/orbit-visualizer.js` & `js/globe-visualizer.js` | Interactive 2D Conjunction Radar (with **SGP4+RK4 RTN relative track inset**) and rotatable 3D Earth Globe plotting Python-computed ECI positions. |
| `js/what-inspector.js` & `js/why-verification.js` | Interactive plain-English `[WHAT]` popups and formula-level `[WHY]` step-by-step arithmetic proof modals. |
| `js/scenarios.js`, `js/variables-data.js`, `js/dataset-viewer.js` | 8 pre-built encounter scenarios, 105+ parameter catalog, and industry dataset schema cards. |
| `js/prj-report.js`, `js/academic-paper.js`, `js/docs-master.js`, `js/presentation-mode.js` | Built-in report viewer, manuscript view, beginner guide, and interactive Viva slide deck (all synced to Phase-2 `200,000`-trial results). |

---

## 3. How the Real SGP4 + RK4 $J_2$ Trajectory Physics Works (`orbital_pipeline.py`)

When the dashboard loads a scenario or changes burn direction (`Radial`, `In-Track`, `Cross-Track`) or $\Delta v$:
1. **Pre-Burn Real Orbits (SGP4):** Python loads real CelesTrak Starlink TLE lines from `backend/starlink_sample.tle` and propagates true Earth-Centered Inertial (ECI) position/velocity vectors $(x, y, z, v_x, v_y, v_z)$ across 61 timestamps around Time of Closest Approach using `Satrec.sgp4`.
2. **Conversion to Satellite-Centered Frame (RTN):** At each instant, ECI coordinates are rotated into **Radial ($\hat{R}$)**, **In-Track ($\hat{T}$)**, and **Cross-Track ($\hat{N}$)** axes centered on the target satellite.
3. **3D Burn & Post-Burn Integration (RK4 + $J_2$):** At $t_{\text{burn}}$ (~15% into the encounter window), Python applies the impulsive $\Delta\vec{v}$ vector along the selected axis, automatically evaluates $\pm$ polarity to pick the trajectory maximizing miss distance, and integrates the perturbed orbit forward using a **4th-order Runge–Kutta integrator** with Earth gravity plus **$J_2$ oblateness perturbation** ($\mu = 398600.44\text{ km}^3/\text{s}^2$, $J_2 = 1.0826\times 10^{-3}$).
4. **Live Browser Rendering:** The 61 computed frames (`pre_burn_miss_m`, `post_burn_miss_m`, ECI coords, and RTN coords) stream back in JSON and render both in the **3D Globe** and the **2D SGP4+RK4 RTN Inset**.

---

## 4. Transparent Check: What Is Real vs What Is Modeled

| Feature | Implementation Reality | Honest Note for Examiners |
|---|---|---|
| Cryptography (`Ed25519`, `SHA-256`, `Pedersen ZKP`) | **100% Real** in Python (`cryptography`, `hashlib`, 1024-bit `pow()`). *(Browser-only offline mode uses simplified fallback if Python server is stopped.)* | With `python backend/server.py` running, every signature, hash, registry cert, and bit-decomposition OR-Sigma ZKP is genuine math. |
| Inter-Satellite Packets (`UDP`) | **100% Real** `AF_INET` UDP loopback sockets transmitting serialized 128-byte CCSDS binary packets on `127.0.0.1`. | Loopback localhost ports simulate real satellite RF propagation delays & configurable drop/jamming rates without physical space transceivers. |
| Single-Encounter Orbit Propagation | **Real SGP4 + RK4 $J_2$** physics computed in Python over CelesTrak TLEs and streamed to the 2D RTN inset & 3D Globe. | Background schematic ellipses on the outer 2D radar remain scaled for readability alongside the exact RTN inset. |
| 200,000-Trial Benchmark Suite | **Real deterministic NumPy experiments** (`seeds 42, 99, 7, 11, 23`) computing every table and Matplotlib PNG dynamically. | Uses categorical uniform fuel models (`U(0,1)`) because real operator fuel levels are confidential trade secrets. |
| Reputation Persistence & Gossip | **Real SQLite DB** (`backend/s2scan_reputation.db`) + Ed25519-signed peer snapshot merging (`/api/reputation/sync`). | Tested locally between node instances in Python; inter-constellation radio discovery would sit on top in hardware deployment. |
| Hardware Sensor Input (`HSM` telemetry reading) | Modeled (`generate_hardware_attested_telemetry`) because actual onboard fuel gauges/avionics hardware are physical spacecraft components. | Software simulates sensor noise ($\varepsilon = 0.02$) and external tracking probability ($p_{\text{obs}}$). |
