// S2SCAN Python Backend API Client
// Provides high-performance async bridge to the Python 3.12 FastAPI engine on port 8000
// Handles real-time telemetry streaming, Nash Bargaining calculations, Ed25519 signatures,
// SGP4 conjunction retrieval, and live UDP socket node control.

export class S2SCANBackendClient {
  constructor(baseUrl = '') {
    this.baseUrl = baseUrl; // Relative to current origin (works seamlessly with FastAPI StaticFiles)
    this.isOnline = false;
    this.latencyMs = 0;
    this.serverInfo = null;
    this.listeners = [];
    this._consecutiveStatusFailures = 0;
  }

  onStatusChange(callback) {
    this.listeners.push(callback);
  }

  notifyStatus() {
    this.listeners.forEach(cb => {
      try {
        cb({
          isOnline: this.isOnline,
          latencyMs: this.latencyMs,
          serverInfo: this.serverInfo
        });
      } catch (err) {
        console.error('Status callback error:', err);
      }
    });
  }

  // Probe server health and determine roundtrip latency
  async checkStatus() {
    const t0 = performance.now();
    try {
      const controller = new AbortController();
      const timeoutId = setTimeout(() => controller.abort(), 3500);

      const res = await fetch(`${this.baseUrl}/api/status`, {
        signal: controller.signal
      });
      clearTimeout(timeoutId);

      if (res.ok) {
        this._consecutiveStatusFailures = 0;
        this.latencyMs = Math.round(performance.now() - t0);
        this.serverInfo = await res.json();
        this.isOnline = true;
      } else {
        this._consecutiveStatusFailures += 1;
        if (this._consecutiveStatusFailures >= 2) {
          this.isOnline = false;
          this.serverInfo = null;
        }
      }
    } catch (err) {
      if (err?.name !== 'AbortError') {
        this._consecutiveStatusFailures += 1;
        if (this._consecutiveStatusFailures >= 2) {
          this.isOnline = false;
          this.serverInfo = null;
          this.latencyMs = -1;
        }
      }
    }

    this.notifyStatus();
    return {
      isOnline: this.isOnline,
      latencyMs: this.latencyMs,
      serverInfo: this.serverInfo
    };
  }

  // Evaluate scenario hazard, Nash equilibrium, and threat level instantly in Python
  async evaluateScenario(scenarioId, scenarioData = null) {
    const t0 = performance.now();
    const res = await fetch(`${this.baseUrl}/api/scenario/evaluate`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        scenario_id: scenarioId,
        scenario_data: scenarioData
      })
    });

    if (!res.ok) {
      const errText = await res.text();
      throw new Error(`Python Evaluation Error (${res.status}): ${errText}`);
    }

    const data = await res.json();
    data.latencyMs = Math.round(performance.now() - t0);
    return data;
  }

  // Advance protocol state via Python Phase-2 BAA, Fairness, Safe-Abort & Reputation Engine
  async stepProtocol({
    scenarioId = 'scen_leo_standard',
    currentStage = 0,
    byzantineInjected = false,
    packetDrop = false,
    pObs = 0.5,
    observedBurnB = false,
    fallbackMode = 'safe_abort',
    mutualBurnM = 1.0,
    reputationB = null,
    coeffs = null,
    scenarioData = null
  }) {
    const t0 = performance.now();
    const res = await fetch(`${this.baseUrl}/api/protocol/step`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        scenario_id: scenarioId,
        current_stage: currentStage,
        byzantine_injected: byzantineInjected,
        packet_drop: packetDrop,
        p_obs: pObs,
        observed_burn_b: observedBurnB,
        fallback_mode: fallbackMode,
        mutual_burn_m: mutualBurnM,
        reputation_b: reputationB,
        alpha: coeffs?.alpha ?? 0.25,
        beta: coeffs?.beta ?? 0.30,
        gamma: coeffs?.gamma ?? 0.20,
        delta: coeffs?.delta ?? 0.15,
        eta: coeffs?.eta ?? 0.10,
        scenario_data: scenarioData
      })
    });

    if (!res.ok) {
      const errText = await res.text();
      throw new Error(`Python Backend Error (${res.status}): ${errText}`);
    }

    const data = await res.json();
    data.latencyMs = Math.round(performance.now() - t0);
    return data;
  }

  // Solve multi-attribute Nash Bargaining & Rubinstein urgency in Python
  async solveGameTheory(params = {}) {
    const t0 = performance.now();
    const payload = {
      delta_v: params.deltaV ?? 0.45,
      fuel_a: params.fuelA ?? 75.0,
      fuel_b: params.fuelB ?? 25.0,
      priority_a: params.priorityA ?? 5,
      priority_b: params.priorityB ?? 6,
      formation_a: params.formationA ?? 1.0,
      formation_b: params.formationB ?? 1.0,
      is_geo_a: params.isGeoA ?? false,
      is_geo_b: params.isGeoB ?? false,
      is_crewed_a: params.isCrewedA ?? false,
      is_crewed_b: params.isCrewedB ?? false,
      is_defunct_a: params.isDefunctA ?? false,
      is_defunct_b: params.isDefunctB ?? false,
      tca_seconds: params.tcaSeconds ?? 94.0,
      current_t: params.currentT ?? 15.0,
      lambda_urgency: params.lambdaUrgency ?? 15.0,
      alpha: params.alpha ?? 0.25,
      beta: params.beta ?? 0.30,
      gamma: params.gamma ?? 0.20,
      delta: params.delta ?? 0.15,
      eta: params.eta ?? 0.10,
      reputation_a: params.reputationA ?? 1.0,
      reputation_b: params.reputationB ?? 1.0
    };

    const res = await fetch(`${this.baseUrl}/api/game_theory/solve`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload)
    });

    if (!res.ok) {
      const errText = await res.text();
      throw new Error(`Python Game Theory Solver Error (${res.status}): ${errText}`);
    }

    const data = await res.json();
    data.latencyMs = Math.round(performance.now() - t0);
    return data;
  }

  // Verify Ed25519 signatures and SHA-256 commitments in Python native cryptography
  async verifyCrypto(params = {}) {
    const t0 = performance.now();
    const payload = {
      category: params.category || 'HIGH',
      salt_hex: params.saltHex || null,
      commitment_hash: params.commitmentHash || null,
      tamper_claim: params.tamperClaim || null,
      true_fuel_pct: params.trueFuelPct ?? 85.0,
      observed_lower_bound: params.observedLowerBound ?? null,
      p_obs: params.pObs ?? 0.5
    };

    const res = await fetch(`${this.baseUrl}/api/crypto/verify`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload)
    });

    if (!res.ok) {
      const errText = await res.text();
      throw new Error(`Python Crypto Verification Error (${res.status}): ${errText}`);
    }

    const data = await res.json();
    data.latencyMs = Math.round(performance.now() - t0);
    return data;
  }

  // Execute authentic loopback UDP socket exchange with configurable drop rate & Safe-Abort
  async runSocketExchange(options = {}) {
    const t0 = performance.now();
    const payload = typeof options === 'number'
      ? {}
      : {
          drop_rate: options.dropRate ?? 0.0,
          drop_stage: options.dropStage ?? null,
          fallback_mode: options.fallbackMode ?? 'safe_abort',
          mutual_burn_m: options.mutualBurnM ?? 1.0,
          observed_burn_b: options.observedBurnB ?? false,
          b_lies: options.bLies ?? false,
          p_obs: options.pObs ?? 0.5
        };
    const res = await fetch(`${this.baseUrl}/api/socket/run_exchange`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload)
    });

    if (!res.ok) {
      const errText = await res.text();
      throw new Error(`Python Socket Node Error (${res.status}): ${errText}`);
    }

    const data = await res.json();
    data.latencyMs = Math.round(performance.now() - t0);
    return data;
  }

  // Fetch real CelesTrak SGP4 conjunction events calculated by Python
  async getOrbitalConjunctions() {
    const t0 = performance.now();
    const res = await fetch(`${this.baseUrl}/api/orbital/conjunctions`);
    if (!res.ok) {
      throw new Error(`Python Orbital Pipeline Error (${res.status})`);
    }
    const data = await res.json();
    data.latencyMs = Math.round(performance.now() - t0);
    return data;
  }

  // Fetch 200k Phase-2 Research Benchmarks + Generated Chart Paths
  async getResearchBenchmarks(regenerate = false) {
    const t0 = performance.now();
    const res = await fetch(`${this.baseUrl}/api/research/benchmarks?regenerate=${regenerate ? 'true' : 'false'}`);
    if (!res.ok) {
      throw new Error(`Python Research Benchmarks Error (${res.status})`);
    }
    const data = await res.json();
    data.latencyMs = Math.round(performance.now() - t0);
    return data;
  }

  // Execute live Section 5.9 reproducibility & boundary verification suite
  async runVerificationSuite() {
    const t0 = performance.now();
    const res = await fetch(`${this.baseUrl}/api/research/verify`, { method: 'POST' });
    if (!res.ok) {
      throw new Error(`Python Verification Error (${res.status})`);
    }
    const data = await res.json();
    data.latencyMs = Math.round(performance.now() - t0);
    return data;
  }

  // Reset session peer reputation strikes
  async resetReputation() {
    const res = await fetch(`${this.baseUrl}/api/reputation/reset`, { method: 'POST' });
    return res.ok ? await res.json() : null;
  }

  // Fetch SQLite-persisted peer reputation state
  async getReputationStatus() {
    const res = await fetch(`${this.baseUrl}/api/reputation/status`);
    return res.ok ? await res.json() : null;
  }

  // Export or merge signed peer reputation gossip snapshot
  async syncReputationSnapshot(snapshot = null) {
    const res = await fetch(`${this.baseUrl}/api/reputation/sync`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: snapshot ? JSON.stringify(snapshot) : 'null'
    });
    return res.ok ? await res.json() : null;
  }

  // Compute real SGP4 + RK4 J2 orbital encounter & thrust trajectory
  async getSgp4Trajectory(params = {}) {
    const res = await fetch(`${this.baseUrl}/api/orbital/trajectory`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        sat_a_name: params.satAName || 'STARLINK-3104',
        sat_b_name: params.satBName || 'ONEWEB-0412',
        delta_v_m_s: params.deltaVMps ?? 0.45,
        burn_direction: params.burnDirection || 'intrack',
        mover: params.mover || 'satA',
        tca_seconds: params.tcaSeconds ?? 94.0,
        miss_distance_m: params.missDistanceM ?? 142.0
      })
    });
    if (!res.ok) throw new Error(`SGP4 Trajectory Error (${res.status})`);
    return await res.json();
  }

  // Fetch Monte Carlo benchmark summary
  async getBenchmarksSummary() {
    const t0 = performance.now();
    const res = await fetch(`${this.baseUrl}/api/benchmarks/summary`);
    if (!res.ok) {
      throw new Error(`Python Benchmarks Error (${res.status})`);
    }
    const data = await res.json();
    data.latencyMs = Math.round(performance.now() - t0);
    return data;
  }

  // Fetch registered scenarios from Python backend
  async getScenarios() {
    const res = await fetch(`${this.baseUrl}/api/scenarios`);
    if (!res.ok) {
      throw new Error(`Python Scenarios Error (${res.status})`);
    }
    return await res.json();
  }
}

// Global singleton instance
export const backendClient = new S2SCANBackendClient();
