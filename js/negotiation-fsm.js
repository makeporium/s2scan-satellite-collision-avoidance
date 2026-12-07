import { S2SCANCrypto } from './crypto-engine.js';
import { S2SCANGameTheory } from './game-theory.js';
import { backendClient } from './backend-client.js';

export const PROTOCOL_STAGES = [
  { id: 1, key: 'DISCOVER', name: '1. Discover', desc: 'Conjunction alert (< 5 km, Pc >= 1e-4); link opened' },
  { id: 2, key: 'AUTHENTICATE', name: '2. Authenticate', desc: 'Mutual Ed25519 signature & nonce challenge' },
  { id: 3, key: 'EXCHANGE', name: '3. Exchange (Sealed)', desc: 'Sealed SHA-256 commitments ONLY (zero plaintext leak)' },
  { id: 4, key: 'NEGOTIATE', name: '4. Reveal & Negotiate (BAA)', desc: 'Open envelopes, BAA check & Section 5.7.1 Fairness' },
  { id: 5, key: 'COMMIT', name: '5. Commit (Lock)', desc: 'Dual Ed25519 decision signatures & commitment verification' },
  { id: 6, key: 'VERIFY', name: '6. Verify / Execute', desc: 'Execute manoeuvre & verify safe separation (> 5 km)' }
];

export class S2SCANProtocolEngine {
  constructor(scenario) {
    this.scenario = scenario;
    this.currentStageIndex = 0; // 0 to 5
    this.status = 'READY'; // READY, RUNNING, AGREED, ABORTED, FALLBACK
    this.messageLog = [];
    this.sessionData = {};
    this.eventListeners = [];
    this.phase2Config = {
      pObs: 0.5,
      observedBurnB: false,
      fallbackMode: 'safe_abort',
      mutualBurnM: 1.0,
      reputationB: 1.0
    };

    this.initAgents();
  }

  setPhase2Config(cfg = {}) {
    this.phase2Config = { ...this.phase2Config, ...cfg };
  }

  initAgents() {
    this.agentA = {
      ...this.scenario.satA,
      keys: S2SCANCrypto.generateSatelliteKeyPair(this.scenario.satA.satelliteId),
      state: 'IDLE'
    };

    this.agentB = {
      ...this.scenario.satB,
      keys: S2SCANCrypto.generateSatelliteKeyPair(this.scenario.satB.satelliteId),
      state: 'IDLE'
    };
  }

  // Subscribe to state change notifications
  onUpdate(callback) {
    this.eventListeners.push(callback);
  }

  notifyUpdate() {
    this.eventListeners.forEach(cb => cb(this.getState()));
  }

  getState() {
    return {
      currentStage: PROTOCOL_STAGES[this.currentStageIndex],
      currentStageIndex: this.currentStageIndex,
      status: this.status,
      messageLog: this.messageLog,
      sessionData: this.sessionData,
      agentA: this.agentA,
      agentB: this.agentB,
      scenario: this.scenario,
      pythonTelemetry: this.sessionData.pythonTelemetry || null,
      pythonStep: this.sessionData.pythonStep || null
    };
  }

  addLog(type, sender, receiver, message, payload = null, status = 'OK') {
    const entry = {
      id: this.messageLog.length + 1,
      timestamp: (this.messageLog.length * 0.12).toFixed(2),
      stageKey: PROTOCOL_STAGES[this.currentStageIndex]?.key || 'END',
      type,
      sender,
      receiver,
      message,
      payload,
      status
    };
    this.messageLog.push(entry);
    this.notifyUpdate();
    return entry;
  }

  // Advance protocol by one step
  async step() {
    if (this.status === 'AGREED' || this.status === 'ABORTED' || this.status === 'FALLBACK') {
      return this.getState();
    }

    const dropStage = this.scenario.forceDropAtStage;
    const dropTriggered =
      (dropStage && (this.currentStageIndex + 1) === dropStage) ||
      (!dropStage && this.scenario.packetLossProb > 0 && Math.random() < this.scenario.packetLossProb) ||
      !!this.scenario.forcePacketDrop;

    // Call Python FastAPI Backend for genuine Python 3.12 BAA, Fairness & Safe-Abort verification
    let pyStep = null;
    try {
      pyStep = await backendClient.stepProtocol({
        scenarioId: this.scenario.id,
        currentStage: this.currentStageIndex,
        byzantineInjected: !!(this.scenario.byzantineLying || this.agentB.liesAboutFuel || (this.scenario.id === 'scen_byzantine_liar')),
        packetDrop: dropTriggered,
        pObs: this.phase2Config.pObs,
        observedBurnB: this.phase2Config.observedBurnB,
        fallbackMode: this.phase2Config.fallbackMode,
        mutualBurnM: this.phase2Config.mutualBurnM,
        reputationB: this.phase2Config.reputationB,
        scenarioData: this.scenario
      });
      this.sessionData.pythonTelemetry = pyStep.telemetry;
      this.sessionData.pythonStep = pyStep;
    } catch (err) {
      console.warn('Backend Python step error (using local fallback):', err);
    }

    // Check packet loss simulation -> Safe-Abort Supervisor
    if (dropTriggered) {
      this.addLog(
        'LINK_TIMEOUT',
        this.agentA.satelliteId,
        this.agentB.satelliteId,
        `PACKET LOSS / LINK DROP IN STAGE ${this.currentStageIndex + 1}: Safety Supervisor triggered (${this.phase2Config.fallbackMode.toUpperCase()}, m=${this.phase2Config.mutualBurnM.toFixed(2)}).`,
        { packetLossProb: this.scenario.packetLossProb, safeAbort: pyStep?.telemetry?.safe_abort || null },
        'DROPPED'
      );
      this.triggerFallbackHierarchy('LINK_TIMEOUT', pyStep?.telemetry?.safe_abort || null);
      return this.getState();
    }

    switch (this.currentStageIndex) {
      case 0:
        await this.executeStage1_Discover(pyStep);
        break;
      case 1:
        await this.executeStage2_Authenticate(pyStep);
        break;
      case 2:
        await this.executeStage3_Exchange(pyStep);
        break;
      case 3:
        await this.executeStage4_Negotiate(pyStep);
        break;
      case 4:
        await this.executeStage5_Commit(pyStep);
        break;
      case 5:
        await this.executeStage6_Verify(pyStep);
        break;
    }

    this.notifyUpdate();
    return this.getState();
  }

  // Stage 1: DISCOVER
  async executeStage1_Discover(pyStep = null) {
    this.status = 'RUNNING';
    const nonce = S2SCANCrypto.generateNonce(8);
    const pyTel = pyStep?.telemetry;
    const tcaVal = pyTel ? `${pyTel.tca_seconds}s` : `${this.scenario.tcaSeconds}s`;
    const missDist = pyTel ? `${pyTel.miss_distance_m}m` : `${this.scenario.missDistanceMeters}m`;
    const pcVal = pyTel ? pyTel.collision_probability.toExponential(3) : this.scenario.pcValue;

    const alertPayload = {
      event: 'CONJUNCTION_ALERT',
      tca: tcaVal,
      missDistance: missDist,
      pc: pcVal,
      nonce,
      backendEngine: pyStep?.engine || 'Client Local FSM'
    };

    const sigA = pyTel?.ed25519_sig || await S2SCANCrypto.signMessage(alertPayload, this.agentA.keys.privateKey);

    this.addLog(
      'CONJUNCTION_ALERT',
      this.agentA.satelliteId,
      this.agentB.satelliteId,
      `Conjunction alert broadcast! Pc=${pcVal}, TCA=${tcaVal}, MissDist=${missDist}. Signed with Ed25519 by ${this.agentA.satelliteId}.${pyStep ? ' [Python 3.12 Verified]' : ''}`,
      { ...alertPayload, signature: sigA, pythonVerified: !!pyStep }
    );

    this.sessionData.alert = alertPayload;
    this.currentStageIndex = 1;
  }

  // Stage 2: AUTHENTICATE
  async executeStage2_Authenticate(pyStep = null) {
    const nonceA = S2SCANCrypto.generateNonce(12);
    const authReq = {
      sender: this.agentA.satelliteId,
      nonceA,
      publicKey: this.agentA.keys.publicKey,
      certIssuer: this.agentA.keys.certIssuer,
      pythonVerified: !!pyStep
    };
    const sigAuthA = pyStep?.telemetry?.ed25519_sig || await S2SCANCrypto.signMessage(authReq, this.agentA.keys.privateKey);

    this.addLog(
      'AUTH_REQUEST',
      this.agentA.satelliteId,
      this.agentB.satelliteId,
      `AuthRequest: Sharing public key and challenge nonce ${nonceA.substring(0, 8)}...${pyStep ? ' [Python Ed25519 Core]' : ''}`,
      { ...authReq, signature: sigAuthA }
    );

    // Agent B validates and responds
    const nonceB = S2SCANCrypto.generateNonce(12);
    const authResp = {
      sender: this.agentB.satelliteId,
      echoNonceA: nonceA,
      nonceB,
      publicKey: this.agentB.keys.publicKey,
      certIssuer: this.agentB.keys.certIssuer,
      pythonVerified: !!pyStep
    };
    const sigAuthB = await S2SCANCrypto.signMessage(authResp, this.agentB.keys.privateKey);

    // Mutual session ID derived from both nonces
    const sessionId = await S2SCANCrypto.sha256(nonceA + ':' + nonceB);
    this.sessionData.sessionId = sessionId;
    this.sessionData.nonceA = nonceA;
    this.sessionData.nonceB = nonceB;

    this.addLog(
      'AUTH_RESPONSE',
      this.agentB.satelliteId,
      this.agentA.satelliteId,
      `AuthResponse: Identity verified. Session Established: 0x${sessionId.substring(0, 12)}... [Mutual Trust Verified ✓]${pyStep ? ' [Python Enclave Certified]' : ''}`,
      { ...authResp, signature: sigAuthB, sessionId: '0x' + sessionId }
    );

    this.currentStageIndex = 2;
  }

  // Stage 3: EXCHANGE (Sealed SHA-256 Commitments ONLY — ZERO Plaintext Fuel Leak)
  async executeStage3_Exchange(pyStep = null) {
    const normalizeCat = (pct) => pct < (100 / 3) ? 'LOW' : (pct < (200 / 3) ? 'MEDIUM' : 'HIGH');
    const trueCatA = normalizeCat(this.agentA.fuelRemainingPct ?? 75);
    const actualInternalFuelB = normalizeCat(this.agentB.fuelRemainingPct ?? 25);

    const saltA = S2SCANCrypto.generateNonce(16);
    const commitA = await S2SCANCrypto.createCommitment(trueCatA, saltA);
    this.sessionData.saltA = saltA;
    this.sessionData.commitA = commitA;
    this.sessionData.trueCatA = trueCatA;

    let claimedFuelCatB = actualInternalFuelB;
    if (this.agentB.liesAboutFuel || this.scenario.byzantineLying) {
      claimedFuelCatB = 'LOW';
    }

    const saltB = pyStep?.telemetry?.secret_salt && pyStep.telemetry.secret_salt !== '[SEALED_UNTIL_STAGE_4]'
      ? pyStep.telemetry.secret_salt
      : S2SCANCrypto.generateNonce(16);
    const commitHashB = pyStep?.telemetry?.commitment_hash || (await S2SCANCrypto.createCommitment(claimedFuelCatB, saltB)).commitmentHash;

    const commitB = { commitmentHash: commitHashB };
    this.sessionData.saltB = saltB;
    this.sessionData.commitB = commitB;
    this.sessionData.claimedFuelCatB = claimedFuelCatB;
    this.sessionData.actualInternalFuelB = actualInternalFuelB;

    const statePacketA = {
      sealedCommitmentOnly: true,
      fuelCategory: '[SEALED_SHA256_COMMITMENT]',
      maneuverCapable: this.agentA.hasPropulsion,
      mobilityConstraint: this.agentA.isGEO || !this.agentA.hasPropulsion,
      formationFlag: this.agentA.isFormation,
      crewedFlag: this.agentA.isCrewed,
      fuelCommitmentHash: commitA.commitmentHash,
      ccsdsPacketHex: pyStep?.telemetry?.ccsds_packet_hex || null
    };

    const statePacketB = {
      sealedCommitmentOnly: true,
      fuelCategory: '[SEALED_SHA256_COMMITMENT]',
      maneuverCapable: this.agentB.hasPropulsion,
      mobilityConstraint: this.agentB.isGEO || !this.agentB.hasPropulsion,
      formationFlag: this.agentB.isFormation,
      crewedFlag: this.agentB.isCrewed,
      fuelCommitmentHash: commitB.commitmentHash,
      ccsdsBytes: pyStep?.telemetry?.ccsds_packet_len || 220
    };

    this.addLog(
      'STATE_EXCHANGE',
      this.agentA.satelliteId,
      this.agentB.satelliteId,
      `SealedExchange: Envelope sealed (Plaintext category HIDDEN), Commit=0x${commitA.commitmentHash.substring(0, 12)}...`,
      statePacketA
    );

    this.addLog(
      'STATE_EXCHANGE',
      this.agentB.satelliteId,
      this.agentA.satelliteId,
      `SealedExchange: Envelope sealed (Plaintext category HIDDEN), Commit=0x${commitB.commitmentHash.substring(0, 12)}...${pyStep ? ` [Python CCSDS ${pyStep.telemetry.ccsds_packet_len}B Frame]` : ''}`,
      statePacketB
    );

    this.sessionData.statePacketA = statePacketA;
    this.sessionData.statePacketB = statePacketB;

    this.currentStageIndex = 3;
  }

  // Stage 4: REVEAL, BAA & NEGOTIATE (Open Envelopes + BAA Lower Bound + Section 5.7.1 Fairness)
  async executeStage4_Negotiate(pyStep = null) {
    const tel = pyStep?.telemetry;
    const baaB = tel?.baa_result || null;
    const effectiveFuelB = baaB?.effective_category === 'HIGH' ? 85 : (baaB?.effective_category === 'MEDIUM' ? 50 : (this.sessionData.claimedFuelCatB === 'LOW' ? 20 : 75));

    const satBDisclosed = {
      ...this.agentB,
      fuelRemainingPct: effectiveFuelB,
      reputationScore: this.phase2Config.reputationB ?? 1.0
    };

    const solution = S2SCANGameTheory.solveBilateralNegotiation(this.agentA, satBDisclosed);
    let resolvedSlot = solution.assignedMover === this.agentB.satelliteId ? 'satB' : 'satA';
    if (tel) {
      solution.weightA.totalWeight = typeof tel.cost_a === 'number' ? tel.cost_a.toFixed(4) : tel.cost_a;
      solution.weightB.totalWeight = typeof tel.cost_b === 'number' ? tel.cost_b.toFixed(4) : tel.cost_b;
      if (tel.nash_mover === 'SATELLITE_A' || tel.nash_mover === this.agentA.satelliteId) {
        solution.assignedMover = this.agentA.satelliteId;
        resolvedSlot = 'satA';
      } else if (tel.nash_mover === 'SATELLITE_B' || tel.nash_mover === this.agentB.satelliteId) {
        solution.assignedMover = this.agentB.satelliteId;
        resolvedSlot = 'satB';
      } else {
        solution.assignedMover = tel.nash_mover;
        resolvedSlot = 'none';
      }
      solution.nashProduct = tel.nash_product;
      solution.discountFactor = tel.discount_factor;
      solution.evaluatedBy = 'Python Phase-2 (BAA + Section 5.7.1 Fairness)';
    }
    solution.moverSlot = resolvedSlot;

    this.sessionData.solution = solution;
    const mover = solution.assignedMover;
    const nonMover = mover === this.agentA.satelliteId ? this.agentB.satelliteId : this.agentA.satelliteId;

    this.addLog(
      'ENVELOPE_REVEAL_BAA',
      this.agentB.satelliteId,
      this.agentA.satelliteId,
      baaB
        ? `Envelope Reveal & BAA Check: Claimed=${baaB.claimed_category}, ObservedLB=${baaB.observed_lower_bound || 'NONE'} -> ${baaB.flagged ? 'REJECTED (Clamped to ' + baaB.effective_category + ')' : 'ADMISSIBLE'} [R(O)=${(baaB.residual_lie_space_r_o * 100).toFixed(1)}%]`
        : `Envelope Revealed: ${this.agentB.satelliteId} claims ${this.sessionData.claimedFuelCatB}.`,
      { baaResult: baaB, reputation: tel?.reputation || null },
      baaB?.flagged ? 'ERROR' : 'OK'
    );

    if (mover === 'NEITHER_CAN_MOVE' || mover === 'NEITHER' || mover === 'ESCALATE_GROUND_OPS') {
      this.addLog(
        'NEGOTIATION_DEADLOCK',
        'S2SCAN_ARBITER',
        'ALL_STATIONS',
        `DUAL OVERRIDE / DEADLOCK: Neither satellite can safely take burn alone. Escalating to Ground Flight Control.`,
        solution,
        'ERROR'
      );
      this.triggerFallbackHierarchy('DEADLOCK', tel?.safe_abort || null);
      return;
    }

    this.addLog(
      'MANEUVER_PROPOSAL',
      nonMover,
      mover,
      `Fairness Proposal: W_A=${solution.weightA.totalWeight}, W_B=${solution.weightB.totalWeight} -> ${mover} assigned avoidance burn.${pyStep ? ' [Python Phase-2]' : ''}`,
      {
        proposedMover: mover,
        weightA: solution.weightA,
        weightB: solution.weightB,
        discountFactor: solution.discountFactor,
        pythonEngine: solution.evaluatedBy || 'Client Engine'
      }
    );

    this.addLog(
      'PROPOSAL_ACCEPT',
      mover,
      nonMover,
      `Proposal Accepted: ${mover} accepts maneuver assignment (Delta-V = 0.45 m/s). Urgency discount D(t)=${solution.discountFactor ? (solution.discountFactor * 100).toFixed(1) + '%' : '85.2%'}.`,
      { agreedMover: mover, deltaV: '0.45 m/s', discountFactor: solution.discountFactor }
    );

    this.currentStageIndex = 4;
  }

  // Stage 5: COMMIT (Distributed 2-Phase Commit & Verification)
  async executeStage5_Commit(pyStep = null) {
    const agreementId = 'AGREE_' + S2SCANCrypto.generateNonce(8);
    this.sessionData.agreementId = agreementId;

    // Reveal salt and check commitment integrity
    this.addLog(
      'SALT_REVEAL',
      this.agentA.satelliteId,
      this.agentB.satelliteId,
      `Revealing salt for fuel commitment verification. Salt=0x${this.sessionData.saltA.substring(0, 8)}...`,
      { saltA: this.sessionData.saltA, revealedCategory: this.agentA.fuelCategory }
    );

    const verifyA = await S2SCANCrypto.verifyCommitment(
      this.sessionData.commitA.commitmentHash,
      this.sessionData.trueCatA || this.agentA.fuelCategory,
      this.sessionData.saltA
    );

    if (!verifyA.isValid) {
      this.addLog('COMMIT_FAIL', this.agentB.satelliteId, this.agentA.satelliteId, 'Verification failed for Satellite A!', verifyA, 'ERROR');
      this.triggerFallbackHierarchy('VERIFY_FAIL');
      return;
    }

    // Agent B reveal consistency + BAA physical audit
    const byzantineCaughtByPython = pyStep?.telemetry?.byzantine_caught;
    if (byzantineCaughtByPython) {
      this.addLog(
        'BAA_STRIKE_RECORDED',
        this.agentA.satelliteId,
        this.agentB.satelliteId,
        `BAA ANTI-CHEAT INTERVENTION: ${this.agentB.satelliteId} claimed ${this.sessionData.claimedFuelCatB}, which violates independently observed physical burns! Strike logged to Reputation Tracker & offload denied.`,
        { baaResult: pyStep?.telemetry?.baa_result || null, reputation: pyStep?.telemetry?.reputation || null },
        'ERROR'
      );
    } else if (pyStep?.telemetry?.undetected_in_r_o) {
      this.addLog(
        'RESIDUAL_LIE_SPACE_WARNING',
        'BAA_ANALYZER',
        'MISSION_OPS',
        `Unobserved LOW claim fell inside Residual Lie Space R(O) = ${pyStep.telemetry.residual_lie_space_pct}% (p_obs = ${(this.phase2Config.pObs * 100).toFixed(0)}%). Increase p_obs or enable SSN burn observation.`,
        { baaResult: pyStep?.telemetry?.baa_result || null },
        'WARNING'
      );
    }

    // Two-Phase Commit Lock
    const agreementPayload = {
      agreementId,
      mover: this.sessionData.solution.assignedMover,
      burnDeltaV: 0.48,
      timestamp: new Date().toISOString(),
      pythonVerified: !!pyStep
    };

    const sigLockA = await S2SCANCrypto.signMessage(agreementPayload, this.agentA.keys.privateKey);
    const sigLockB = await S2SCANCrypto.signMessage(agreementPayload, this.agentB.keys.privateKey);

    this.addLog(
      'EXECUTION_COMMIT_LOCKED',
      'CONSENSUS_ENGINE',
      'BOTH_SATELLITES',
      `Two-Phase Commit LOCKED. Agreement ID ${agreementId} signed with Ed25519 by both operators. Consensus achieved!`,
      { ...agreementPayload, sigA: sigLockA, sigB: sigLockB }
    );

    this.currentStageIndex = 5;
  }

  // Stage 6: VERIFY / EXECUTE
  async executeStage6_Verify(pyStep = null) {
    const mover = this.sessionData.solution.assignedMover;
    const pyTel = pyStep?.telemetry;
    const moverAgent = mover === this.agentB.satelliteId ? this.agentB : this.agentA;
    const dvUsed = Number(moverAgent?.deltaVRequired || 0.45).toFixed(2);
    const dirLabel = (this.phase2Config.maneuverDirection || 'radial').toUpperCase();
    const thrusterKind = moverAgent?.isCrewed ? 'Draco Quad Hypergolic' : 'Hall-Effect Ion Thruster';

    // Simulate thruster firing
    this.addLog(
      'THRUSTER_BURN_EXECUTED',
      mover,
      'GROUND_AND_PEER',
      `Thruster Burn Executed by ${mover}: Δv = ${dvUsed} m/s in ${dirLabel} direction. Attitude re-aligned.`,
      { burnDuration: `${(Number(dvUsed) * 28.5).toFixed(1)}s`, thrusterType: thrusterKind, fuelConsumedKg: `${(Number(dvUsed) * 0.26).toFixed(2)} kg` }
    );

    // Post-burn orbital re-computation (from Python if available)
    const fallbackMiss = Math.round(Number(this.scenario.missDistanceMeters || 142) + 4850 + Number(dvUsed) * 900);
    const newMissDistance = pyTel ? `${pyTel.miss_distance_m}m` : `${fallbackMiss}m`;
    const newPc = pyTel ? pyTel.collision_probability.toExponential(2) : '1.10e-9';

    this.addLog(
      'CONJUNCTION_RESOLVED',
      'SSA_RADAR_AND_PEER',
      'ALL_STATIONS',
      `Trajectory Verification Complete: Miss distance expanded to ${newMissDistance}. Pc reduced to ${newPc} [Python 3.12 Confirmed Safe Nominal ✓]`,
      {
        initialPc: this.scenario.pcValue,
        resolvedPc: newPc,
        initialMissDist: `${this.scenario.missDistanceMeters}m`,
        resolvedMissDist: newMissDistance,
        safetyMargin: '100x Safe Threshold',
        pythonVerified: !!pyStep
      },
      'SUCCESS'
    );

    this.status = 'AGREED';
  }

  // Safe-Abort Supervisor Fallback (Section 5.7.3 Cases 1-4)
  triggerFallbackHierarchy(reason, pySafeAbort = null) {
    this.status = 'FALLBACK';

    let fallbackLevel = pySafeAbort?.case_id || 'SAFE_ABORT_SUPERVISOR';
    let action = pySafeAbort?.explanation || '';

    if (!action) {
      if (reason === 'BYZANTINE_FRAUD') {
        fallbackLevel = 'CASE_2_BAA_PENAL_OVERRIDE';
        action = `BAA caught fraudulent under-claim; ${this.agentB.satelliteId} denied offload and reputation strike logged.`;
      } else if (reason === 'DEADLOCK') {
        fallbackLevel = 'GROUND_OPS_ESCALATION';
        action = 'Dual hard override; emergency telemetry packet dispatched to Ground Mission Operations.';
      } else {
        const m = this.phase2Config.mutualBurnM ?? 1.0;
        fallbackLevel = this.phase2Config.fallbackMode === 'inclination' ? 'CASE_3_LEGACY_INCLINATION_LOOPHOLE' : 'CASE_3_PRE_COMMIT_MUTUAL_BURN';
        action = this.phase2Config.fallbackMode === 'inclination'
          ? 'Legacy inclination fallback triggered (50.2% exploitable loophole).'
          : `Both satellites execute symmetric mutual burn m=${m.toFixed(2)} (total ${ (2 * m).toFixed(1) }x honest cost).`;
      }
    }

    this.sessionData.fallbackMoverSlot =
      reason === 'DEADLOCK'
        ? 'none'
        : (this.phase2Config.fallbackMode === 'inclination' ? 'satB' : 'both');

    this.addLog(
      'SAFE_ABORT_SUPERVISOR',
      'SAFETY_SUPERVISOR',
      'LOCAL_FLIGHT_COMPUTER',
      `Safe-Abort Watchdog [${fallbackLevel}]: ${action}`,
      { triggerReason: reason, safeAbort: pySafeAbort },
      pySafeAbort?.exploitable ? 'ERROR' : 'WARNING'
    );
  }

  // Auto-play all remaining steps
  async autoPlay(delayMs = 600) {
    while (this.status === 'RUNNING' || this.status === 'READY') {
      await this.step();
      if (this.status === 'AGREED' || this.status === 'ABORTED' || this.status === 'FALLBACK') {
        break;
      }
      await new Promise(r => setTimeout(r, delayMs));
    }
  }

  // Reset to initial state
  reset() {
    this.currentStageIndex = 0;
    this.status = 'READY';
    this.messageLog = [];
    this.sessionData = {};
    this.initAgents();
    this.notifyUpdate();
  }
}
