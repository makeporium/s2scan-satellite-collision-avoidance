// S2SCAN Orbital Conjunction Canvas Visualizer
// Aerospace-grade 2D/3D orbital projection with real-time TCA encounter,
// interactive zoom/pan, covariance uncertainty clouds, manual burn vectors,
// and collision impact simulation.

export class OrbitVisualizer {
  constructor(canvasId) {
    this.canvas = document.getElementById(canvasId);
    if (!canvasId || !this.canvas) return;
    this.ctx = this.canvas.getContext('2d');
    this.animationFrame = null;
    this.isRunning = true;
    this.simTime = 0.1; // 0 to 1 progress toward TCA
    this.timeDirection = 1;
    this.maneuverExecuted = false;
    this.scenario = null;

    // Interactive Controls State
    this.zoom = 1.0;
    this.panX = 0;
    this.panY = 0;
    this.showCovariance = true;
    this.showVelocityVectors = true;
    this.whoManeuvers = 'satA'; // 'satA', 'satB', 'both', 'none'
    this.maneuverMagnitude = 1.0; // delta-v scaling multiplier
    this.maneuverDirection = 'radial'; // 'radial', 'intrack', 'crosstrack'
    this.isManualTime = false;
    this.isPlaying = true;
    this.sgp4Trajectory = null;
    this.resolvedMissMeters = null;
    this.resolvedDeltaV = null;
    this.previewCollision = false;
    this._endHoldSec = 0;
    this._lastFrameTs = 0;
    this.onTimeUpdate = null;
    this.onPlayStateChange = null;
    this.onPreviewCollisionChange = null;

    this.resizeCanvas();
    window.addEventListener('resize', () => this.resizeCanvas());
    this.animate();
  }

  setScenario(scenario) {
    this.scenario = scenario;
    this.simTime = 0.12;
    this.maneuverExecuted = false;
    this.previewCollision = false;
    this._endHoldSec = 0;
    this.resolvedMissMeters = null;
    this.resolvedDeltaV = null;
    this.isManualTime = false;
    this.isPlaying = true;
    this._lastFrameTs = 0;
    if (this.onPlayStateChange) this.onPlayStateChange(true);
    if (this.onPreviewCollisionChange) this.onPreviewCollisionChange(false);
    const satA = scenario?.satA;
    const satB = scenario?.satB;
    if (satA?.isGEO || satA?.isCrewed || satA?.isDefunct || satA?.isFormation) {
      this.whoManeuvers = 'satB';
    } else if (satB?.isGEO || satB?.isCrewed || satB?.isDefunct) {
      this.whoManeuvers = 'satA';
    } else {
      this.whoManeuvers = (satA?.fuelRemainingPct ?? 50) >= (satB?.fuelRemainingPct ?? 50) ? 'satA' : 'satB';
    }
  }

  setSgp4Trajectory(traj) {
    this.sgp4Trajectory = traj;
  }

  setResolvedTelemetry({ missMeters = null, deltaV = null } = {}) {
    if (typeof missMeters === 'number' && Number.isFinite(missMeters)) {
      this.resolvedMissMeters = missMeters;
    }
    if (typeof deltaV === 'number' && Number.isFinite(deltaV)) {
      this.resolvedDeltaV = deltaV;
    }
  }

  setManeuverExecuted(status) {
    this.maneuverExecuted = status;
  }

  playManeuver() {
    this.maneuverExecuted = true;
    this.previewCollision = false;
    this.simTime = 0.14;
    this._endHoldSec = 0;
    this.isManualTime = false;
    this.isPlaying = true;
    this._lastFrameTs = 0;
    if (this.onPlayStateChange) this.onPlayStateChange(true);
    if (this.onPreviewCollisionChange) this.onPreviewCollisionChange(false);
  }

  setPreviewCollision(flag) {
    this.previewCollision = !!flag;
    this.simTime = 0.08;
    this._endHoldSec = 0;
    this.isManualTime = false;
    this.isPlaying = true;
    this._lastFrameTs = 0;
    if (this.onPlayStateChange) this.onPlayStateChange(true);
    if (this.onPreviewCollisionChange) this.onPreviewCollisionChange(this.previewCollision);
  }

  setWhoManeuvers(who) {
    this.whoManeuvers = who;
  }

  setManeuverMagnitude(mag) {
    this.maneuverMagnitude = Math.max(0.1, Math.min(5.0, mag));
  }

  setManeuverDirection(dir) {
    this.maneuverDirection = dir;
  }

  setManualTime(t) {
    this.simTime = Math.max(0.02, Math.min(0.98, t));
    this.isManualTime = true;
    this.isPlaying = false;
    if (this.onPlayStateChange) this.onPlayStateChange(false);
    if (this.onTimeUpdate) this.onTimeUpdate(this.simTime);
  }

  resumeAutoPlay() {
    if (this.simTime >= 0.90) {
      this.simTime = 0.06;
    }
    this._endHoldSec = 0;
    this.isManualTime = false;
    this.isPlaying = true;
    this._lastFrameTs = 0;
    if (this.onPlayStateChange) this.onPlayStateChange(true);
  }

  togglePlayPause() {
    if (this.isPlaying && !this.isManualTime) {
      this.isManualTime = true;
      this.isPlaying = false;
      if (this.onPlayStateChange) this.onPlayStateChange(false);
    } else {
      this.resumeAutoPlay();
    }
    return this.isPlaying;
  }

  setZoom(z) {
    this.zoom = Math.max(0.5, Math.min(3.0, z));
  }

  zoomIn() {
    this.setZoom(this.zoom + 0.2);
  }

  zoomOut() {
    this.setZoom(this.zoom - 0.2);
  }

  resetZoom() {
    this.zoom = 1.0;
    this.panX = 0;
    this.panY = 0;
  }

  toggleCovariance(show) {
    this.showCovariance = show;
  }

  toggleVelocityVectors(show) {
    this.showVelocityVectors = show;
  }

  resizeCanvas() {
    if (!this.canvas) return;
    const rect = this.canvas.getBoundingClientRect();
    if (rect.width < 10 || rect.height < 10) return;
    const dpr = window.devicePixelRatio || 1;
    this.canvas.width = rect.width * dpr;
    this.canvas.height = rect.height * dpr;
    this.ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    this.width = rect.width;
    this.height = rect.height;
  }

  animate() {
    const now = performance.now();
    const dt = this._lastFrameTs ? Math.min(0.05, Math.max(0.004, (now - this._lastFrameTs) / 1000)) : 0.016;
    this._lastFrameTs = now;

    if (this.isRunning && !this.isManualTime && this.isPlaying) {
      if (this.simTime < 0.95) {
        // Frame-rate independent ~9.4s orbital pass (0.06 -> 0.95) across 60Hz/120Hz/144Hz displays
        this.simTime += dt * 0.095 * this.timeDirection;
        if (this.simTime >= 0.95) {
          this.simTime = 0.95;
          this._endHoldSec = 0;
        }
      } else {
        // Hold briefly at TCA / Post-TCA outcome so viewer sees Impact or New Path clearly, then loop
        this._endHoldSec = (this._endHoldSec || 0) + dt;
        if (this._endHoldSec >= 1.6) {
          this.simTime = 0.06;
          this._endHoldSec = 0;
        }
      }
      if (this.onTimeUpdate) this.onTimeUpdate(this.simTime);
    }
    this.draw();
    this.animationFrame = requestAnimationFrame(() => this.animate());
  }

  draw() {
    const ctx = this.ctx;
    if (!ctx) return;
    const w = this.width;
    const h = this.height;
    const isNight = document.body.classList.contains('night-theme');

    // Clean Daylight Aerospace Plot Canvas (or Night Mission Backdrop)
    const bgGrad = ctx.createRadialGradient(w * 0.45, h * 0.5, 40, w * 0.5, h * 0.5, Math.max(w, h) * 0.8);
    if (isNight) {
      bgGrad.addColorStop(0, '#0d1b36');
      bgGrad.addColorStop(1, '#060c1a');
    } else {
      bgGrad.addColorStop(0, '#fbfdff');
      bgGrad.addColorStop(0.65, '#f2f7fd');
      bgGrad.addColorStop(1, '#e7f0fa');
    }
    ctx.fillStyle = bgGrad;
    ctx.fillRect(0, 0, w, h);

    // Apply zoom and pan transform centered around screen center
    ctx.save();
    ctx.translate(w / 2 + this.panX, h / 2 + this.panY);
    ctx.scale(this.zoom, this.zoom);
    ctx.translate(-w / 2, -h / 2);

    // Subtle engineering coordinate grid
    ctx.strokeStyle = isNight ? 'rgba(148, 163, 184, 0.06)' : 'rgba(59, 130, 246, 0.07)';
    ctx.lineWidth = 1;
    const gridSize = 42;
    for (let x = -w * 0.5; x < w * 1.5; x += gridSize) {
      ctx.beginPath();
      ctx.moveTo(x, -h * 0.5);
      ctx.lineTo(x, h * 1.5);
      ctx.stroke();
    }
    for (let y = -h * 0.5; y < h * 1.5; y += gridSize) {
      ctx.beginPath();
      ctx.moveTo(-w * 0.5, y);
      ctx.lineTo(w * 1.5, y);
      ctx.stroke();
    }

    const cx = w * 0.45;
    const cy = h * 0.53;
    const earthRadius = Math.min(w, h) * 0.28;

    // Soft Earth Atmospheric Halo
    const earthGrad = ctx.createRadialGradient(cx - 28, cy - 28, earthRadius * 0.2, cx, cy, earthRadius * 1.28);
    if (isNight) {
      earthGrad.addColorStop(0, '#1e40af');
      earthGrad.addColorStop(0.72, '#0e2246');
      earthGrad.addColorStop(1, 'rgba(37, 99, 235, 0)');
    } else {
      earthGrad.addColorStop(0, 'rgba(96, 165, 250, 0.35)');
      earthGrad.addColorStop(0.75, 'rgba(147, 197, 253, 0.24)');
      earthGrad.addColorStop(1, 'rgba(219, 234, 254, 0)');
    }

    ctx.fillStyle = earthGrad;
    ctx.beginPath();
    ctx.arc(cx, cy, earthRadius * 1.25, 0, Math.PI * 2);
    ctx.fill();

    // Translucent Blue Marble Earth Body
    const sphereGrad = ctx.createRadialGradient(cx - earthRadius * 0.32, cy - earthRadius * 0.28, earthRadius * 0.12, cx, cy, earthRadius);
    if (isNight) {
      sphereGrad.addColorStop(0, '#2563eb');
      sphereGrad.addColorStop(0.7, '#102a56');
      sphereGrad.addColorStop(1, '#091734');
    } else {
      sphereGrad.addColorStop(0, '#dbeafe');
      sphereGrad.addColorStop(0.45, '#93c5fd');
      sphereGrad.addColorStop(1, '#60a5fa');
    }
    ctx.fillStyle = sphereGrad;
    ctx.beginPath();
    ctx.arc(cx, cy, earthRadius, 0, Math.PI * 2);
    ctx.fill();

    // Stylized Continental Shading Overlay
    ctx.save();
    ctx.beginPath();
    ctx.arc(cx, cy, earthRadius, 0, Math.PI * 2);
    ctx.clip();
    ctx.fillStyle = isNight ? 'rgba(96, 165, 250, 0.14)' : 'rgba(255, 255, 255, 0.35)';
    ctx.beginPath();
    ctx.ellipse(cx - earthRadius * 0.22, cy - earthRadius * 0.15, earthRadius * 0.42, earthRadius * 0.3, -0.4, 0, Math.PI * 2);
    ctx.fill();
    ctx.beginPath();
    ctx.ellipse(cx + earthRadius * 0.3, cy + earthRadius * 0.18, earthRadius * 0.34, earthRadius * 0.22, 0.5, 0, Math.PI * 2);
    ctx.fill();
    ctx.restore();

    // Earth Meridians / Parallels
    ctx.strokeStyle = isNight ? 'rgba(147, 197, 253, 0.2)' : 'rgba(37, 99, 235, 0.2)';
    ctx.lineWidth = 1.1;
    for (let r = earthRadius * 0.33; r < earthRadius; r += earthRadius * 0.33) {
      ctx.beginPath();
      ctx.ellipse(cx, cy, r, r * 0.44, 0, 0, Math.PI * 2);
      ctx.stroke();
    }

    // Crisp Atmospheric Limb
    ctx.strokeStyle = isNight ? 'rgba(56, 189, 248, 0.55)' : 'rgba(59, 130, 246, 0.48)';
    ctx.lineWidth = 1.8;
    ctx.beginPath();
    ctx.arc(cx, cy, earthRadius, 0, Math.PI * 2);
    ctx.stroke();

    // Orbital Radii & Analytical Converging Conjunction Geometry
    const satA = this.scenario?.satA || { satelliteId: 'SAT_A', satClass: 'LEO_COMM' };
    const satB = this.scenario?.satB || { satelliteId: 'SAT_B', satClass: 'LEO_COMM' };
    const isGeoScenario = !!(satA.isGEO || satB.isGEO);
    const orbitRadiusA = satA.isGEO ? (earthRadius + 92) : (earthRadius + 52);

    const posOnEllipse = (rx, ry, rot, th) => ({
      x: cx + Math.cos(rot) * rx * Math.cos(th) - Math.sin(rot) * ry * Math.sin(th),
      y: cy + Math.sin(rot) * rx * Math.cos(th) + Math.cos(rot) * ry * Math.sin(th)
    });

    const rxA = orbitRadiusA * (satA.isGEO ? 1.38 : 1.28);
    const ryA = orbitRadiusA * (satA.isGEO ? 0.34 : 0.72);
    const rotA = satA.isGEO ? 0.02 : -0.34;
    const thetaA_tca = satA.isGEO ? 0.14 : 0.24;

    const tcaPt = posOnEllipse(rxA, ryA, rotA, thetaA_tca);
    const tcaPointX = tcaPt.x;
    const tcaPointY = tcaPt.y;

    // Solve Orbit B parameters centered on Earth so Orbit A & Orbit B intersect at the EXACT pixel (tcaPointX, tcaPointY)
    const rotB = isGeoScenario ? 0.92 : 0.42;
    const eccB = 0.62;
    const dxT = tcaPointX - cx;
    const dyT = tcaPointY - cy;
    const lxT = dxT * Math.cos(rotB) + dyT * Math.sin(rotB);
    const lyT = -dxT * Math.sin(rotB) + dyT * Math.cos(rotB);
    const rxB = Math.hypot(lxT, lyT / eccB);
    const ryB = rxB * eccB;
    const thetaB_tca = Math.atan2(lyT / ryB, lxT / rxB);

    const pTca = 0.78;
    const pBurn = 0.36;
    const speedA = satA.isGEO ? 0.55 : 0.92;
    const speedB = isGeoScenario ? 1.05 : 0.98;
    const posBaseA = p => posOnEllipse(rxA, ryA, rotA, thetaA_tca - (pTca - p) * speedA);
    const posBaseB = p => posOnEllipse(rxB, ryB, rotB, thetaB_tca + (pTca - p) * speedB);

    const getDivert = p => {
      if (p <= pBurn) return { dx: 0, dy: 0 };
      const norm = Math.min(1.0, (p - pBurn) / (0.95 - pBurn));
      const span = Math.pow(norm, 1.2) * 44 * this.maneuverMagnitude;
      if (this.maneuverDirection === 'intrack') return { dx: span * 1.25, dy: span * 0.28 };
      if (this.maneuverDirection === 'crosstrack') return { dx: -span * 0.45, dy: -span * 1.35 };
      return { dx: span * 0.78, dy: -span * 1.15 }; // radial-out default
    };

    const progress = this.simTime;
    const isAvoided = this.maneuverExecuted && this.whoManeuvers !== 'none' && !this.previewCollision;
    const isNoProtocolCollision = !isAvoided;

    // Original Baseline Orbits (bright warning dashed before protocol, faint red ghost reference after S2SCAN alters path)
    ctx.save();
    ctx.translate(cx, cy);
    ctx.rotate(rotA);
    ctx.strokeStyle = isAvoided
      ? 'rgba(220, 38, 38, 0.28)'
      : (satA.isGEO ? 'rgba(217, 119, 6, 0.65)' : (isNight ? 'rgba(248, 113, 113, 0.55)' : 'rgba(220, 38, 38, 0.48)'));
    ctx.lineWidth = satA.isGEO ? 2.0 : 1.6;
    ctx.setLineDash([5, 5]);
    ctx.beginPath();
    ctx.ellipse(0, 0, rxA, ryA, 0, 0, Math.PI * 2);
    ctx.stroke();
    ctx.restore();

    ctx.save();
    ctx.translate(cx, cy);
    ctx.rotate(rotB);
    ctx.strokeStyle = isAvoided
      ? 'rgba(234, 88, 12, 0.28)'
      : (isNight ? 'rgba(251, 146, 60, 0.6)' : 'rgba(234, 88, 12, 0.52)');
    ctx.lineWidth = 1.6;
    ctx.setLineDash([5, 5]);
    ctx.beginPath();
    ctx.ellipse(0, 0, rxB, ryB, 0, 0, Math.PI * 2);
    ctx.stroke();
    ctx.restore();
    ctx.setLineDash([]);

    // Draw Solid Altered Safe Trajectory Curves + Burn Ignition Beacon when S2SCAN is active
    if (isAvoided) {
      const steps = 24;
      const drawDivertedArc = (getPosFn, sign, color, burnLabelColor) => {
        const burnPt = getPosFn(pBurn);
        ctx.save();
        ctx.strokeStyle = color;
        ctx.lineWidth = 2.8;
        ctx.beginPath();
        for (let i = 0; i <= steps; i++) {
          const s = pBurn + (0.95 - pBurn) * (i / steps);
          const bp = getPosFn(s);
          const d = getDivert(s);
          const px = bp.x + sign * d.dx;
          const py = bp.y + sign * d.dy;
          if (i === 0) ctx.moveTo(px, py);
          else ctx.lineTo(px, py);
        }
        ctx.stroke();

        // Ignition Beacon & BURN Δv marker on original path where diversion begins
        ctx.fillStyle = burnLabelColor;
        ctx.beginPath();
        ctx.arc(burnPt.x, burnPt.y, 4.2, 0, Math.PI * 2);
        ctx.fill();
        ctx.font = 'bold 8.5px JetBrains Mono, monospace';
        ctx.textAlign = 'center';
        ctx.fillText('BURN Δv', burnPt.x, burnPt.y - 9);

        // Separation tether between original TCA impact point and safe diverted TCA position
        const safeAtTca = getPosFn(pTca);
        const divAtTca = getDivert(pTca);
        const sx = safeAtTca.x + sign * divAtTca.dx;
        const sy = safeAtTca.y + sign * divAtTca.dy;
        ctx.strokeStyle = color;
        ctx.lineWidth = 1.3;
        ctx.setLineDash([2, 3]);
        ctx.beginPath();
        ctx.moveTo(tcaPointX, tcaPointY);
        ctx.lineTo(sx, sy);
        ctx.stroke();
        ctx.setLineDash([]);
        ctx.fillStyle = color;
        ctx.beginPath();
        ctx.arc(sx, sy, 3.5, 0, Math.PI * 2);
        ctx.fill();
        ctx.restore();
      };

      if (this.whoManeuvers === 'satA' || this.whoManeuvers === 'both') {
        drawDivertedArc(posBaseA, +1, '#059669', '#10b981');
      }
      if (this.whoManeuvers === 'satB' || this.whoManeuvers === 'both') {
        drawDivertedArc(posBaseB, -1, this.whoManeuvers === 'both' ? '#d97706' : '#059669', '#f59e0b');
      }
    }

    // Current Satellite Coordinates (clamp at exact impact point during collision shockwave!)
    const pCur = (isNoProtocolCollision && progress >= pTca) ? pTca : progress;
    const baseA = posBaseA(pCur);
    const baseB = posBaseB(pCur);
    let satAx = baseA.x;
    let satAy = baseA.y;
    let satBx = baseB.x;
    let satBy = baseB.y;

    let isColliding = false;
    if (isAvoided) {
      const d = getDivert(progress);
      if (this.whoManeuvers === 'satA' || this.whoManeuvers === 'both') {
        satAx += d.dx;
        satAy += d.dy;
      }
      if (this.whoManeuvers === 'satB' || this.whoManeuvers === 'both') {
        satBx -= d.dx;
        satBy -= d.dy;
      }
    } else if (progress >= 0.72) {
      isColliding = true;
      const flash = Math.sin(Date.now() * 0.02) > 0;

      ctx.strokeStyle = flash ? '#dc2626' : 'rgba(220, 38, 38, 0.35)';
      ctx.lineWidth = 3;
      ctx.beginPath();
      ctx.arc(tcaPointX, tcaPointY, 32 + (Date.now() % 500) * 0.08, 0, Math.PI * 2);
      ctx.stroke();

      ctx.fillStyle = 'rgba(239, 68, 68, 0.24)';
      ctx.beginPath();
      ctx.arc(tcaPointX, tcaPointY, 24, 0, Math.PI * 2);
      ctx.fill();

      ctx.fillStyle = '#dc2626';
      ctx.font = 'bold 11.5px JetBrains Mono, monospace';
      ctx.textAlign = 'center';
      ctx.fillText('NO S2SCAN ACTIVE: ORBITAL COLLISION AT TCA!', tcaPointX, tcaPointY - 46);
    }

    // Draw Conjunction Covariance Uncertainty Ellipsoid at TCA
    if (this.showCovariance && !isColliding) {
      ctx.save();
      ctx.translate(tcaPointX, tcaPointY);
      ctx.strokeStyle = isAvoided ? 'rgba(5, 150, 105, 0.7)' : 'rgba(220, 38, 38, 0.75)';
      ctx.fillStyle = isAvoided ? 'rgba(16, 185, 129, 0.12)' : 'rgba(239, 68, 68, 0.14)';
      ctx.lineWidth = 1.6;
      ctx.setLineDash([4, 4]);
      ctx.beginPath();
      ctx.ellipse(0, 0, 48, 36, 0.25, 0, Math.PI * 2);
      ctx.stroke();
      ctx.fill();
      ctx.setLineDash([]);

      // Threat center dot
      ctx.fillStyle = isAvoided ? '#059669' : '#dc2626';
      ctx.beginPath();
      ctx.arc(0, 0, 3.5, 0, Math.PI * 2);
      ctx.fill();

      // Clean white/dark pill badge placed clear of Sat A / Sat B callout boxes
      const realMiss = this.scenario?.missDistanceMeters || 142;
      let label = `TCA THREAT ZONE (${realMiss} m)`;
      if (isAvoided) {
        if (this.whoManeuvers === 'both') {
          label = 'SAFE-ABORT MUTUAL EVASION';
        } else {
          const safeMissM = this.resolvedMissMeters || this.sgp4Trajectory?.post_burn_miss_m || (3200 * this.maneuverMagnitude);
          label = `TCA EXPANDED (${(safeMissM / 1000).toFixed(1)} km - SAFE)`;
        }
      }
      ctx.font = 'bold 9.5px JetBrains Mono, monospace';
      const tw = ctx.measureText(label).width + 16;
      const distSqToCraft = (candX, candY) => {
        const ax = tcaPointX + candX - satAx;
        const ay = tcaPointY + candY - satAy;
        const bx = tcaPointX + candX - satBx;
        const by = tcaPointY + candY - satBy;
        return Math.min(ax * ax + ay * ay, bx * bx + by * by);
      };
      const slots = [
        { cx: 0, cy: 48 },
        { cx: 0, cy: -58 },
        { cx: -80, cy: 0 }
      ];
      let bestSlot = slots[0];
      let bestScore = -1;
      for (const s of slots) {
        const scDist = distSqToCraft(s.cx, s.cy);
        if (scDist > bestScore) {
          bestScore = scDist;
          bestSlot = s;
        }
      }
      const badgeCx = bestSlot.cx;
      const badgeY = bestSlot.cy;
      const badgeX = badgeCx - tw / 2;
      ctx.fillStyle = isNight ? 'rgba(15, 23, 42, 0.92)' : '#ffffff';
      ctx.strokeStyle = isAvoided ? '#059669' : '#dc2626';
      ctx.lineWidth = 1.2;
      ctx.beginPath();
      ctx.roundRect(badgeX, badgeY, tw, 18, 4);
      ctx.fill();
      ctx.stroke();

      ctx.fillStyle = isAvoided ? (isNight ? '#34d399' : '#047857') : (isNight ? '#f87171' : '#b91c1c');
      ctx.textAlign = 'center';
      ctx.fillText(label, badgeCx, badgeY + 12);
      ctx.restore();
    }

    // Velocity Vectors
    if (this.showVelocityVectors) {
      ctx.strokeStyle = isNight ? '#38bdf8' : '#2563eb';
      ctx.lineWidth = 1.8;
      ctx.beginPath();
      ctx.moveTo(satAx, satAy);
      ctx.lineTo(satAx + 30, satAy - 16);
      ctx.stroke();

      ctx.strokeStyle = isNight ? '#fb923c' : '#ea580c';
      ctx.beginPath();
      ctx.moveTo(satBx, satBy);
      ctx.lineTo(satBx - 28, satBy + 15);
      ctx.stroke();
    }

    // ISL Crosslink Beam & Packet
    if (!isColliding) {
      ctx.strokeStyle = isNight ? 'rgba(56, 189, 248, 0.7)' : 'rgba(37, 99, 235, 0.5)';
      ctx.lineWidth = 1.4;
      ctx.setLineDash([4, 4]);
      ctx.beginPath();
      ctx.moveTo(satAx, satAy);
      ctx.lineTo(satBx, satBy);
      ctx.stroke();
      ctx.setLineDash([]);

      const packetProgress = (Date.now() % 1000) / 1000;
      const packetX = satAx + (satBx - satAx) * packetProgress;
      const packetY = satAy + (satBy - satAy) * packetProgress;
      ctx.fillStyle = isNight ? '#38bdf8' : '#1d4ed8';
      ctx.beginPath();
      ctx.arc(packetX, packetY, 3.2, 0, Math.PI * 2);
      ctx.fill();
    }

    // Draw Spacecraft Showcases with callout collision avoidance near TCA
    const inBurnPhase = this.simTime >= pBurn;
    const isBurningA = isAvoided && inBurnPhase && (this.whoManeuvers === 'satA' || this.whoManeuvers === 'both');
    const isBurningB = isAvoided && inBurnPhase && (this.whoManeuvers === 'satB' || this.whoManeuvers === 'both');
    const dvA = (this.whoManeuvers === 'satA' && this.resolvedDeltaV)
      ? this.resolvedDeltaV * this.maneuverMagnitude
      : ((satA.deltaVRequired ?? 0.45) * this.maneuverMagnitude);
    const dvB = (this.whoManeuvers === 'satB' && this.resolvedDeltaV)
      ? this.resolvedDeltaV * this.maneuverMagnitude
      : ((satB.deltaVRequired ?? 0.45) * this.maneuverMagnitude);

    const cardW = 166;
    const xA = (satAx + 20 + cardW > w - 12) ? (satAx - cardW - 22) : (satAx + 20);
    const xB = (satBx + 20 + cardW > w - 12) ? (satBx - cardW - 22) : (satBx + 20);
    let offsetYA = 0;
    let offsetYB = 0;
    if (Math.abs(xA - xB) < (cardW + 8) && Math.abs(satAy - satBy) < 56) {
      if (satAy <= satBy) {
        offsetYA = -14;
        offsetYB = 16;
      } else {
        offsetYA = 16;
        offsetYB = -14;
      }
    }

    this.drawSpacecraftShowcase(ctx, satAx, satAy, isNight ? '#38bdf8' : '#2563eb', satA, isBurningA, isColliding, dvA, false, w, offsetYA);
    this.drawSpacecraftShowcase(ctx, satBx, satBy, isNight ? '#fb923c' : '#ea580c', satB, isBurningB, isColliding, dvB, true, w, offsetYB);

    // If 3-Way Cluster: Draw Satellite C (Defunct Debris)
    if (this.scenario?.is3Way && this.scenario?.satC) {
      const satCx = tcaPointX + 105 * (1 - this.simTime * 0.25);
      const satCy = tcaPointY - 95 * (1 - this.simTime * 0.3);

      // Exclusion Zone Circle around Debris
      ctx.strokeStyle = 'rgba(255, 69, 58, 0.5)';
      ctx.fillStyle = 'rgba(255, 69, 58, 0.08)';
      ctx.lineWidth = 1.5;
      ctx.setLineDash([3, 3]);
      ctx.beginPath();
      ctx.arc(satCx, satCy, 38, 0, Math.PI * 2);
      ctx.stroke();
      ctx.fill();
      ctx.setLineDash([]);

      // Secondary Hazard Vector from Sat A to Sat C
      ctx.strokeStyle = 'rgba(255, 204, 0, 0.6)';
      ctx.lineWidth = 1.2;
      ctx.setLineDash([2, 4]);
      ctx.beginPath();
      ctx.moveTo(satAx, satAy);
      ctx.lineTo(satCx, satCy);
      ctx.stroke();
      ctx.setLineDash([]);

      this.drawSpacecraftShowcase(ctx, satCx, satCy, '#ff453a', this.scenario.satC, false, isColliding, 0, false);
    }

    ctx.restore(); // Restore zoom/pan

    // HUD Stats Overlay in top-left corner
    this.drawHUDOverlay(ctx, w, h, isAvoided, isColliding);
  }

  drawSpacecraftShowcase(ctx, x, y, themeColor, sat, isBurning, isColliding, burnDv, isSatB, canvasW = 800, cardYOffset = 0) {
    ctx.save();
    ctx.translate(x, y);

    const isDefunct = sat.isDefunct || sat.satClass === 'NON_MANEUVERABLE';
    const isGEO = sat.isGEO;
    const isCrewed = sat.isCrewed;
    const isFormation = sat.isFormation;
    const isByzantine = sat.liesAboutFuel || (this.scenario?.id === 'scen_byzantine_liar' && isSatB);

    // --- 1. CRAFT GRAPHICS ---
    if (isDefunct) {
      // 1. Defunct Object / Space Debris (Tumbling jagged shard)
      const tumbleAngle = ((Date.now() * 0.0012) % (Math.PI * 2));
      ctx.save();
      ctx.rotate(tumbleAngle);

      // Hazard aura
      ctx.fillStyle = 'rgba(255, 59, 48, 0.25)';
      ctx.beginPath();
      ctx.arc(0, 0, 18, 0, Math.PI * 2);
      ctx.fill();

      // Jagged metallic fragment
      ctx.fillStyle = '#64748b';
      ctx.strokeStyle = '#ef4444';
      ctx.lineWidth = 1.8;
      ctx.beginPath();
      ctx.moveTo(-10, -8);
      ctx.lineTo(6, -11);
      ctx.lineTo(12, 4);
      ctx.lineTo(2, 10);
      ctx.lineTo(-9, 5);
      ctx.closePath();
      ctx.fill();
      ctx.stroke();

      // Broken jagged solar boom stump
      ctx.strokeStyle = '#cbd5e1';
      ctx.lineWidth = 2;
      ctx.beginPath();
      ctx.moveTo(6, -11);
      ctx.lineTo(16, -16);
      ctx.stroke();
      ctx.restore();

    } else if (isGEO) {
      // 2. Geostationary High-Power Craft (Massive gold body + dual long solar arrays + dishes)
      // Dashed ITU ±0.05° orbital slot boundary box
      ctx.save();
      ctx.strokeStyle = 'rgba(234, 179, 8, 0.45)';
      ctx.setLineDash([3, 3]);
      ctx.lineWidth = 1;
      ctx.strokeRect(-28, -24, 56, 48);
      ctx.restore();

      // Deployable Solar Wings
      ctx.fillStyle = '#0284c7';
      ctx.strokeStyle = '#38bdf8';
      ctx.lineWidth = 1;
      // Left solar wing
      ctx.fillRect(-30, -5, 18, 10);
      ctx.strokeRect(-30, -5, 18, 10);
      // Right solar wing
      ctx.fillRect(12, -5, 18, 10);
      ctx.strokeRect(12, -5, 18, 10);

      // Gold MLI bus
      ctx.fillStyle = '#eab308';
      ctx.strokeStyle = '#ca8a04';
      ctx.lineWidth = 1.5;
      ctx.fillRect(-8, -8, 16, 16);
      ctx.strokeRect(-8, -8, 16, 16);

      // Twin Parabolic Dish Antennas
      ctx.strokeStyle = '#f8fafc';
      ctx.lineWidth = 1.8;
      ctx.beginPath();
      ctx.arc(-4, -10, 5, Math.PI * 0.8, Math.PI * 1.8);
      ctx.stroke();
      ctx.beginPath();
      ctx.arc(4, -10, 5, Math.PI * 1.2, Math.PI * 2.2);
      ctx.stroke();

    } else if (isCrewed) {
      // 3. Crewed Spacecraft (Crew Dragon: conical capsule + blue human life shield)
      // Glowing blue Human Safety Halo
      const pulse = 18 + Math.sin(Date.now() * 0.005) * 3;
      ctx.fillStyle = 'rgba(56, 189, 248, 0.28)';
      ctx.beginPath();
      ctx.arc(0, 0, pulse, 0, Math.PI * 2);
      ctx.fill();

      // White aerodynamic capsule cone
      ctx.fillStyle = '#f8fafc';
      ctx.strokeStyle = '#38bdf8';
      ctx.lineWidth = 1.5;
      ctx.beginPath();
      ctx.moveTo(0, -12); // nosecone
      ctx.lineTo(8, 6);
      ctx.lineTo(-8, 6);
      ctx.closePath();
      ctx.fill();
      ctx.stroke();

      // Dark service trunk
      ctx.fillStyle = '#334155';
      ctx.fillRect(-7, 6, 14, 6);
      ctx.strokeRect(-7, 6, 14, 6);

      // Docking port hatch dot
      ctx.fillStyle = '#0284c7';
      ctx.beginPath();
      ctx.arc(0, -7, 2, 0, Math.PI * 2);
      ctx.fill();

    } else if (isFormation) {
      // 4. Formation Cluster (3 synchronized satellites with cyan baseline links)
      // Inter-satellite baseline triad
      ctx.strokeStyle = 'rgba(0, 229, 255, 0.6)';
      ctx.lineWidth = 1.2;
      ctx.setLineDash([2, 2]);
      ctx.beginPath();
      ctx.moveTo(0, -8);
      ctx.lineTo(-12, 8);
      ctx.lineTo(12, 8);
      ctx.closePath();
      ctx.stroke();
      ctx.setLineDash([]);

      // 3 satellite nodes
      const nodes = [{x: 0, y: -8}, {x: -12, y: 8}, {x: 12, y: 8}];
      nodes.forEach((n, idx) => {
        ctx.fillStyle = idx === 0 ? themeColor : '#38bdf8';
        ctx.beginPath();
        ctx.arc(n.x, n.y, 4, 0, Math.PI * 2);
        ctx.fill();
      });

    } else if (isByzantine) {
      // 5. Byzantine Rogue Satellite (Stealth dark angular body + pulsing red deception signature)
      const flash = Math.sin(Date.now() * 0.008) > 0;
      ctx.fillStyle = flash ? 'rgba(239, 68, 68, 0.3)' : 'rgba(239, 68, 68, 0.1)';
      ctx.beginPath();
      ctx.arc(0, 0, 16, 0, Math.PI * 2);
      ctx.fill();

      // Dark diamond stealth hull
      ctx.fillStyle = '#0f172a';
      ctx.strokeStyle = '#ef4444';
      ctx.lineWidth = 1.8;
      ctx.beginPath();
      ctx.moveTo(0, -10);
      ctx.lineTo(9, 0);
      ctx.lineTo(0, 10);
      ctx.lineTo(-9, 0);
      ctx.closePath();
      ctx.fill();
      ctx.stroke();

      // Crimson core
      ctx.fillStyle = '#ef4444';
      ctx.beginPath();
      ctx.arc(0, 0, 3, 0, Math.PI * 2);
      ctx.fill();

    } else {
      // 6. Commercial LEO Satellite (Modern rectangular bus + solar wings)
      // Solar array panels
      ctx.fillStyle = '#0284c7';
      ctx.strokeStyle = '#38bdf8';
      ctx.lineWidth = 1;
      ctx.fillRect(-22, -3, 14, 6);
      ctx.strokeRect(-22, -3, 14, 6);
      ctx.fillRect(8, -3, 14, 6);
      ctx.strokeRect(8, -3, 14, 6);

      // Central bus body
      ctx.fillStyle = themeColor;
      ctx.strokeStyle = '#ffffff';
      ctx.lineWidth = 1.5;
      ctx.fillRect(-6, -6, 12, 12);
      ctx.strokeRect(-6, -6, 12, 12);

      // Phased array optical face
      ctx.fillStyle = '#0f172a';
      ctx.fillRect(-3, -3, 6, 6);
    }

    // --- 2. THRUSTER PLUME (If Burning) ---
    if (isBurning) {
      ctx.strokeStyle = 'rgba(0, 255, 200, 0.9)';
      ctx.lineWidth = 2.5;
      ctx.beginPath();
      ctx.moveTo(0, 10);
      ctx.lineTo(0, 22);
      ctx.stroke();

      ctx.fillStyle = 'rgba(0, 255, 200, 0.8)';
      ctx.beginPath();
      ctx.arc(0, 20, 4, 0, Math.PI * 2);
      ctx.fill();
    }

    // --- 3. TELEMETRY & SPEC CALLOUT CARD (flip left if close to right canvas edge) ---
    const isNight = document.body.classList.contains('night-theme');
    const cardW = 166;
    const cardH = 48;
    const cardX = (x + 20 + cardW > canvasW - 12) ? (-cardW - 22) : 20;
    const cardY = -24 + cardYOffset;

    ctx.fillStyle = isNight
      ? 'rgba(13, 25, 48, 0.94)'
      : (isSatB ? '#fff7ed' : '#eff6ff');
    ctx.strokeStyle = themeColor;
    ctx.lineWidth = 1.25;
    ctx.beginPath();
    ctx.roundRect(cardX, cardY, cardW, cardH, 6);
    ctx.fill();
    ctx.stroke();

    // Name & Class badge
    ctx.fillStyle = isNight ? '#f8fafc' : '#0f172a';
    ctx.font = 'bold 10px JetBrains Mono, monospace';
    ctx.textAlign = 'left';
    ctx.fillText(sat.satelliteId, cardX + 8, cardY + 14);

    // Dynamic Altitude & Velocity
    let altVel = '550 km | 7.59 km/s';
    if (isGEO) altVel = '35,786 km (GEO) | 0.35 km/s';
    else if (isCrewed) altVel = '410 km | 7.66 km/s';
    else if (isDefunct) altVel = '550 km | 14.2 km/s (DEAD)';

    ctx.fillStyle = isNight ? '#94a3b8' : '#475569';
    ctx.font = '8.5px JetBrains Mono, monospace';
    ctx.fillText(altVel, cardX + 8, cardY + 26);

    // Status / Constraint Description
    let statusDesc = isDefunct
      ? 'NO PROPULSION (DEFUNCT)'
      : (isCrewed ? '4 CREW (WEIGHT = INF)' : (isGEO ? 'ITU SLOT RESTRICTED' : (isByzantine ? 'FRAUD / ADVERSARIAL' : (isFormation ? '3-SAT (3.4x COUPLING)' : `PROP: ${sat.fuelRemainingPct}% (${sat.fuelCategory})`))));

    if (isBurning) {
      statusDesc = `BURNING Δv: ${burnDv.toFixed(2)} m/s`;
    } else if (isColliding) {
      statusDesc = 'COLLISION COURSE!';
    }

    ctx.fillStyle = isBurning
      ? (isNight ? '#4ade80' : '#047857')
      : (isDefunct || isColliding || isByzantine ? (isNight ? '#f87171' : '#b91c1c') : (isNight ? themeColor : (isSatB ? '#c2410c' : '#1d4ed8')));
    ctx.font = 'bold 8.5px JetBrains Mono, monospace';
    ctx.fillText(statusDesc, cardX + 8, cardY + 39);

    ctx.restore();
  }

  drawHUDOverlay(ctx, w, h, isAvoided, isColliding) {
    const isNight = document.body.classList.contains('night-theme');
    const sc = this.scenario || {};
    const tcaSec = sc.tcaSeconds || 94.0;
    const missDistM = sc.missDistanceMeters || 142.0;
    const relSpeed = sc.relativeSpeedKmS || 14.82;
    const pcVal = sc.pcValue || '1.84e-3';

    const keGj = (0.5 * 500.0 * Math.pow(relSpeed * 1000.0, 2) / 1e9).toFixed(1);
    const tntTons = (keGj / 4.184).toFixed(1);
    const isHighThreat = parseFloat(pcVal) >= 1e-4 || missDistM < 100 || sc.satB?.isDefunct || sc.satB?.isCrewed;

    ctx.save();
    ctx.fillStyle = isNight ? 'rgba(13, 25, 48, 0.92)' : 'rgba(255, 255, 255, 0.95)';
    ctx.strokeStyle = isColliding ? '#dc2626' : (isNight ? 'rgba(56, 189, 248, 0.35)' : '#cbd5e1');
    ctx.lineWidth = isColliding ? 1.8 : 1.1;
    ctx.beginPath();
    ctx.roundRect(14, 14, 272, 102, 8);
    ctx.fill();
    ctx.stroke();

    ctx.fillStyle = isColliding ? '#dc2626' : (isHighThreat ? (isNight ? '#fbbf24' : '#b45309') : (isNight ? '#38bdf8' : '#0e2246'));
    ctx.font = 'bold 9.5px JetBrains Mono, monospace';
    ctx.textAlign = 'left';
    ctx.fillText(
      isColliding
        ? 'CRITICAL IMPACT DETECTED!'
        : (isHighThreat ? '▲ NASA RED-ALERT CONJUNCTION' : 'ORBITAL CONJUNCTION RADAR'),
      24, 31
    );

    const timeRemaining = Math.max(0, (tcaSec * (1 - this.simTime / 0.78))).toFixed(1);
    ctx.fillStyle = isNight ? '#cbd5e1' : '#334155';
    ctx.font = '9.5px JetBrains Mono, monospace';
    ctx.fillText(`TCA Countdown: ${timeRemaining} s | Rel: ${relSpeed} km/s`, 24, 48);
    ctx.fillText(`Kinetic Energy: ${keGj} GJ (~${tntTons} Tons TNT)`, 24, 63);

    let missDistText = `${missDistM} m (NO S2SCAN -> COLLISION!)`;
    let missColor = isNight ? '#f87171' : '#dc2626';
    if (isColliding) {
      missDistText = '0.0 m (IMPACT COLLISION — NO S2SCAN!)';
    } else if (isAvoided) {
      const resolvedPost = this.resolvedMissMeters;
      const realPost = this.sgp4Trajectory?.post_burn_miss_m;
      if (this.whoManeuvers === 'both') {
        missDistText = resolvedPost && resolvedPost > 500
          ? `${resolvedPost.toFixed(1)} m (SAFE-ABORT MUTUAL)`
          : 'SAFE-ABORT MUTUAL EVASION';
        missColor = isNight ? '#fbbf24' : '#b45309';
      } else if (resolvedPost && resolvedPost > 500) {
        missDistText = `${resolvedPost.toFixed(1)} m (RESOLVED SAFE SEP)`;
        missColor = isNight ? '#4ade80' : '#047857';
      } else if (realPost) {
        missDistText = `${realPost.toFixed(1)} m (SGP4+RK4 SAFE SEP)`;
        missColor = isNight ? '#4ade80' : '#047857';
      } else {
        missDistText = `${(3200 * this.maneuverMagnitude).toFixed(0)} m (SAFE SEPARATION)`;
        missColor = isNight ? '#4ade80' : '#047857';
      }
    }

    ctx.fillStyle = missColor;
    ctx.font = 'bold 9.5px JetBrains Mono, monospace';
    ctx.fillText(`Miss Distance: ${missDistText}`, 24, 79);

    ctx.fillStyle = isNight ? '#94a3b8' : '#64748b';
    ctx.font = '8.5px JetBrains Mono, monospace';
    const propLabel = this.sgp4Trajectory ? 'SGP4+RK4 J2' : 'Python 3.12 GIM';
    ctx.fillText(`Zoom: ${this.zoom.toFixed(1)}x | Mode: ${this.maneuverDirection.toUpperCase()} | ${propLabel}`, 24, 96);

    // Top-Right Scenario Outcome Pill
    const satAName = sc.satA?.satelliteId || 'SAT A';
    const satBName = sc.satB?.satelliteId || 'SAT B';
    let pillText = 'NO S2SCAN • CONVERGING TO COLLISION';
    let pillBorder = isNight ? '#f87171' : '#dc2626';
    let pillBg = isNight ? 'rgba(69, 10, 10, 0.86)' : 'rgba(254, 242, 242, 0.96)';
    let pillFg = isNight ? '#fca5a5' : '#b91c1c';

    if (isColliding) {
      pillText = 'NO S2SCAN • COLLISION IMPACT (0 m)';
      pillBorder = '#dc2626';
      pillBg = isNight ? 'rgba(69, 10, 10, 0.94)' : '#fef2f2';
      pillFg = '#dc2626';
    } else if (isAvoided) {
      if (this.whoManeuvers === 'both') {
        pillText = 'SAFE-ABORT • MUTUAL BURN (BOTH)';
        pillBorder = '#d97706';
        pillBg = isNight ? 'rgba(13, 25, 48, 0.92)' : '#fffbeb';
        pillFg = isNight ? '#fbbf24' : '#b45309';
      } else {
        const moverLabel = this.whoManeuvers === 'satB' ? `${satBName} (SAT B)` : `${satAName} (SAT A)`;
        pillText = this.simTime >= 0.72
          ? `AVOIDED • ${moverLabel} PATH CHANGED`
          : `BURNING • ${moverLabel} DODGES`;
        pillBorder = '#059669';
        pillBg = isNight ? 'rgba(6, 78, 59, 0.9)' : '#ecfdf5';
        pillFg = isNight ? '#34d399' : '#047857';
      }
    }

    ctx.font = 'bold 9px JetBrains Mono, monospace';
    const pTw = ctx.measureText(pillText).width + 20;
    const pX = w - pTw - 14;
    ctx.fillStyle = pillBg;
    ctx.strokeStyle = pillBorder;
    ctx.lineWidth = 1.2;
    ctx.beginPath();
    ctx.roundRect(pX, 14, pTw, 24, 12);
    ctx.fill();
    ctx.stroke();
    ctx.fillStyle = pillFg;
    ctx.textAlign = 'center';
    ctx.fillText(pillText, pX + pTw / 2, 29);

    ctx.restore();

    if (this.sgp4Trajectory?.frames?.length) {
      this.drawSgp4RtnInset(ctx, w, h, isAvoided);
    }
  }

  drawSgp4RtnInset(ctx, w, h, isAvoided) {
    const isNight = document.body.classList.contains('night-theme');
    const frames = this.sgp4Trajectory.frames;
    const boxW = 216;
    const boxH = 110;
    const bx = 14;
    const by = h - boxH - 14;

    ctx.save();
    ctx.fillStyle = isNight ? 'rgba(13, 25, 48, 0.94)' : 'rgba(255, 255, 255, 0.95)';
    ctx.strokeStyle = isNight ? 'rgba(56, 189, 248, 0.45)' : '#cbd5e1';
    ctx.lineWidth = 1.1;
    ctx.beginPath();
    ctx.roundRect(bx, by, boxW, boxH, 8);
    ctx.fill();
    ctx.stroke();

    ctx.fillStyle = isNight ? '#38bdf8' : '#0e2246';
    ctx.font = 'bold 8.5px JetBrains Mono, monospace';
    ctx.textAlign = 'left';
    const satTag = (this.scenario?.satA?.satelliteId || 'SAT-A').slice(0, 14);
    ctx.fillText(`SGP4+RK4 RTN (${satTag})`, bx + 9, by + 15);

    let maxSpan = 0.05;
    frames.forEach(f => {
      maxSpan = Math.max(maxSpan, Math.abs(f.rel_pre_rtn_km[0]), Math.abs(f.rel_pre_rtn_km[1]), Math.abs(f.rel_post_rtn_km[0]), Math.abs(f.rel_post_rtn_km[1]));
    });
    const cx = bx + boxW / 2;
    const cy = by + 62;
    const scale = 36 / maxSpan;

    ctx.fillStyle = isNight ? '#38bdf8' : '#2563eb';
    ctx.beginPath();
    ctx.arc(cx, cy, 3.5, 0, Math.PI * 2);
    ctx.fill();

    ctx.strokeStyle = isNight ? 'rgba(248, 113, 113, 0.78)' : '#dc2626';
    ctx.lineWidth = 1.4;
    ctx.setLineDash([3, 3]);
    ctx.beginPath();
    frames.forEach((f, idx) => {
      const px = cx + f.rel_pre_rtn_km[1] * scale;
      const py = cy - f.rel_pre_rtn_km[0] * scale;
      if (idx === 0) ctx.moveTo(px, py); else ctx.lineTo(px, py);
    });
    ctx.stroke();
    ctx.setLineDash([]);

    if (isAvoided) {
      ctx.strokeStyle = '#059669';
      ctx.lineWidth = 1.8;
      ctx.beginPath();
      frames.forEach((f, idx) => {
        const px = cx + f.rel_post_rtn_km[1] * scale;
        const py = cy - f.rel_post_rtn_km[0] * scale;
        if (idx === 0) ctx.moveTo(px, py); else ctx.lineTo(px, py);
      });
      ctx.stroke();
    }

    const fIdx = Math.min(frames.length - 1, Math.max(0, Math.floor(this.simTime * (frames.length - 1))));
    const curF = frames[fIdx];
    const relPt = isAvoided ? curF.rel_post_rtn_km : curF.rel_pre_rtn_km;
    ctx.fillStyle = isAvoided ? '#059669' : '#ea580c';
    ctx.beginPath();
    ctx.arc(cx + relPt[1] * scale, cy - relPt[0] * scale, 4, 0, Math.PI * 2);
    ctx.fill();

    ctx.fillStyle = isNight ? '#94a3b8' : '#475569';
    ctx.font = '8.5px JetBrains Mono, monospace';
    const dNow = isAvoided ? curF.post_burn_dist_m : curF.pre_burn_dist_m;
    ctx.fillText(`t=${curF.t_rel_s}s | Sep=${dNow.toFixed(0)}m`, bx + 9, by + boxH - 8);
    ctx.restore();
  }
}

