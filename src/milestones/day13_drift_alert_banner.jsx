// src/milestones/day13_drift_alert_banner.jsx
import React, { useState } from "react";

const SIMULATED_DRIFT_EVENTS = [
  {
    id: "DRIFT-1301",
    pillarId: "PR",
    pillarName: "Protect",
    nistCode: "PR.DS-01",
    previousScore: 99,
    currentScore: 88,
    delta: -11,
    resource: "arn:aws:s3:::governx-model-training-staging",
    summary: "Public ACL policy drift detected on S3 staging bucket; Protect pillar downgraded by 11%.",
    detectedAt: "Just now",
  },
  {
    id: "DRIFT-1302",
    pillarId: "GV",
    pillarName: "Govern",
    nistCode: "GV.SC-07",
    previousScore: 98,
    currentScore: 89,
    delta: -9,
    resource: "arn:aws:kms:ap-south-1:849201948210:key/91f4a2b8",
    summary: "Automatic KMS key rotation disabled via IAM role override; Govern pillar downgraded by 9%.",
    detectedAt: "Just now",
  },
];

export default function DriftAlertBanner({ activeDrift, onSimulateDrift, onRemediateDrift }) {
  const [driftIndex, setDriftIndex] = useState(0);
  const [remediationToast, setRemediationToast] = useState(null);

  const handleTriggerDemoDrift = () => {
    const nextEvent = SIMULATED_DRIFT_EVENTS[driftIndex % SIMULATED_DRIFT_EVENTS.length];
    setDriftIndex((prev) => prev + 1);
    setRemediationToast(null);
    if (onSimulateDrift) {
      onSimulateDrift({
        ...nextEvent,
        detectedAt: new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit", second: "2-digit" }),
      });
    }
  };

  const handleResolveDrift = () => {
    if (!activeDrift) return;
    const resolvedPillar = `${activeDrift.pillarName} (${activeDrift.nistCode})`;
    if (onRemediateDrift) {
      onRemediateDrift(activeDrift);
    }
    setRemediationToast(`Configuration drift remediated — ${resolvedPillar} restored to ${activeDrift.previousScore}%`);
    setTimeout(() => setRemediationToast(null), 4000);
  };

  // State 1: Active Configuration Drift Alert Banner
  if (activeDrift) {
    return (
      <section
        role="alert"
        aria-live="assertive"
        aria-label="Configuration Drift Alert"
        className="mb-5 bg-status-block/15 border border-status-block/50 rounded-xl p-4 shadow-lg"
      >
        <div className="flex flex-col lg:flex-row lg:items-center lg:justify-between gap-4">
          <div className="space-y-1">
            <div className="flex flex-wrap items-center gap-2 text-xs font-mono">
              <span className="px-2.5 py-0.5 rounded bg-status-block text-white font-bold animate-pulse">
                ⚠ CONFIGURATION DRIFT DETECTED
              </span>
              <span className="px-2 py-0.5 rounded bg-obsidian-950 border border-status-block/40 text-status-block font-bold">
                {activeDrift.pillarId} • {activeDrift.pillarName} ({activeDrift.nistCode})
              </span>
              <span className="px-2 py-0.5 rounded bg-obsidian-950 border border-obsidian-800 text-white font-bold">
                Score Downgraded: {activeDrift.previousScore}% →{" "}
                <span className="text-status-block">{activeDrift.currentScore}% ({activeDrift.delta}%)</span>
              </span>
              <span className="text-slate-400">• {activeDrift.detectedAt}</span>
            </div>

            <p className="text-sm font-semibold text-white pt-1">{activeDrift.summary}</p>
            <p className="text-[11px] font-mono text-slate-300 break-all">
              Affected Resource: <span className="text-sentinel-cyan">{activeDrift.resource}</span>
            </p>
          </div>

          {/* Action Controls */}
          <div className="flex flex-wrap items-center gap-2.5 shrink-0">
            <button
              type="button"
              onClick={handleResolveDrift}
              className="px-4 py-2 rounded-lg text-xs font-mono font-bold bg-status-safe hover:bg-emerald-400 text-obsidian-950 transition cursor-pointer"
            >
              ✓ Remediate &amp; Restore Score
            </button>
          </div>
        </div>
      </section>
    );
  }

  // State 2: Healthy Baseline Strip with Live Drift Simulator Trigger
  return (
    <section
      aria-label="Configuration Drift Monitor Status"
      className="mb-5 bg-obsidian-900/90 border border-obsidian-800 rounded-xl px-4 py-3 flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3"
    >
      <div className="flex flex-wrap items-center gap-2.5 text-xs font-mono">
        <span className="px-2 py-0.5 rounded bg-status-safe/15 text-status-safe border border-status-safe/30 font-semibold">
          ● DRIFT GUARD: ZERO ACTIVE DRIFT
        </span>
        {remediationToast ? (
          <span className="text-status-safe font-semibold">✓ {remediationToast}</span>
        ) : (
          <span className="text-slate-400">
            Continuous cloud posture &amp; NIST score integrity verified across all 6 pillars
          </span>
        )}
      </div>

      <button
        type="button"
        onClick={handleTriggerDemoDrift}
        className="self-start sm:self-auto px-3 py-1.5 rounded-lg text-[11px] font-mono font-semibold bg-obsidian-800 hover:bg-slate-700 text-status-warn border border-status-warn/30 transition cursor-pointer"
      >
        ⚡ Simulate Drift Alert
      </button>
    </section>
  );
}
