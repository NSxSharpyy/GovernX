// src/milestones/day10_profile_gap_view.jsx
import React, { useMemo, useState } from "react";
import { TARGET_PROFILES } from "./day9_target_profile_selector";

const PILLAR_BUDGET_ESTIMATES_USD = {
  GV: 45000,
  ID: 60000,
  PR: 95000,
  DE: 85000,
  RS: 110000,
  RC: 140000,
};

const PILLAR_REMEDIATION_INITIATIVES = {
  GV: "Automated Policy-as-Code & HSM Key Rotation",
  ID: "Real-Time Shadow AI & Cloud Asset Discovery",
  PR: "Zero-Trust IAM Hardware MFA & S3 Bucket Lockdown",
  DE: "24/7 SIEM Behavioral Telemetry & Canary Expansion",
  RS: "SOAR Automated Incident Containment Playbooks",
  RC: "Active-Active Multi-Region Disaster Recovery Failover",
};

function scoreToTier(score) {
  if (score >= 97) return 4;
  if (score >= 92) return 3;
  if (score >= 85) return 2;
  return 1;
}

export default function ProfileGapView({ selectedProfileId = "BASELINE", pillars = [] }) {
  const [showDeficitsOnly, setShowDeficitsOnly] = useState(false);

  const activeProfile = TARGET_PROFILES[selectedProfileId] || TARGET_PROFILES.BASELINE;
  const targetFloor = activeProfile.targetScoreFloor;
  const targetTier = scoreToTier(targetFloor);

  const comparisonRows = useMemo(() => {
    return pillars.map((pillar) => {
      const currentTier = scoreToTier(pillar.score);
      const scoreDelta = pillar.score - targetFloor;
      const tierDelta = currentTier - targetTier;
      const isDeficit = scoreDelta < 0 || tierDelta < 0;
      const budgetRequired = isDeficit ? PILLAR_BUDGET_ESTIMATES_USD[pillar.id] || 50000 : 0;

      return {
        ...pillar,
        currentTier,
        targetTier,
        targetFloor,
        scoreDelta,
        tierDelta,
        isDeficit,
        budgetRequired,
        initiative: PILLAR_REMEDIATION_INITIATIVES[pillar.id] || "Control Hardening",
      };
    });
  }, [pillars, targetFloor, targetTier]);

  const displayedRows = useMemo(() => {
    return showDeficitsOnly ? comparisonRows.filter((r) => r.isDeficit) : comparisonRows;
  }, [comparisonRows, showDeficitsOnly]);

  const deficitCount = comparisonRows.filter((r) => r.isDeficit).length;
  const totalBudgetUsd = comparisonRows.reduce((acc, row) => acc + row.budgetRequired, 0);

  return (
    <section aria-label="Current vs Target Tier Gap Comparison Matrix" className="mb-8">
      {/* Header & Budget Summary Bar */}
      <div className="bg-obsidian-900 border border-obsidian-800 rounded-t-xl p-5 flex flex-col lg:flex-row lg:items-center lg:justify-between gap-4">
        <div>
          <div className="flex flex-wrap items-center gap-2">
            <span className="text-[11px] font-mono uppercase tracking-widest text-sentinel-cyan">
              Day 10 • Current Tier vs. Target Tier Matrix
            </span>
            <span
              className={`px-2 py-0.5 rounded text-[11px] font-mono border ${
                deficitCount > 0
                  ? "bg-status-block/15 text-status-block border-status-block/30"
                  : "bg-status-safe/15 text-status-safe border-status-safe/30"
              }`}
            >
              {deficitCount} DEFICIT {deficitCount === 1 ? "CATEGORY" : "CATEGORIES"}
            </span>
          </div>
          <h3 className="text-base font-bold text-white mt-1">
            Profile Gap &amp; Immediate Budget Allocation ({activeProfile.label})
          </h3>
        </div>

        {/* Immediate Budget Callout + Toggle */}
        <div className="flex flex-wrap items-center gap-4">
          <div className="bg-obsidian-950 border border-obsidian-800 rounded-lg px-4 py-2 text-right">
            <p className="text-[10px] font-mono uppercase text-slate-400">
              Immediate Budget Required
            </p>
            <p
              className={`text-lg font-bold font-mono ${
                totalBudgetUsd > 0 ? "text-status-warn" : "text-status-safe"
              }`}
            >
              ${totalBudgetUsd.toLocaleString("en-US")}
            </p>
          </div>

          <button
            type="button"
            onClick={() => setShowDeficitsOnly((prev) => !prev)}
            className={`px-3.5 py-2 rounded-lg text-xs font-mono font-semibold border transition cursor-pointer ${
              showDeficitsOnly
                ? "bg-status-block/20 text-status-block border-status-block/40"
                : "bg-obsidian-800 hover:bg-slate-700 text-slate-200 border-slate-700"
            }`}
          >
            {showDeficitsOnly ? "● Showing Deficits Only" : "Filter: Deficits Only"}
          </button>
        </div>
      </div>

      {/* Comparison Matrix Table */}
      <div className="bg-obsidian-900 border-x border-b border-obsidian-800 rounded-b-xl overflow-x-auto">
        {displayedRows.length === 0 ? (
          <div className="p-8 text-center">
            <p className="text-sm font-semibold text-status-safe">
              ✓ All NIST CSF 2.0 Pillars Meet or Exceed {activeProfile.label} Targets
            </p>
            <p className="text-xs font-mono text-slate-400 mt-1">
              Zero immediate remediation budget required for this target profile.
            </p>
          </div>
        ) : (
          <table className="w-full text-left border-collapse">
            <thead>
              <tr className="border-b border-obsidian-800 bg-obsidian-950/60 text-[11px] font-mono uppercase text-slate-400">
                <th className="py-3 px-4">NIST Domain</th>
                <th className="py-3 px-4">Current Tier</th>
                <th className="py-3 px-4">Target Tier</th>
                <th className="py-3 px-4">Maturity Delta</th>
                <th className="py-3 px-4">Required Initiative</th>
                <th className="py-3 px-4 text-right">Immediate Budget</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-obsidian-800 text-xs">
              {displayedRows.map((row) => (
                <tr
                  key={row.id}
                  className={`transition ${
                    row.isDeficit ? "bg-status-block/[0.04] hover:bg-status-block/[0.08]" : "hover:bg-obsidian-950/50"
                  }`}
                >
                  {/* Pillar Name */}
                  <td className="py-3.5 px-4 whitespace-nowrap">
                    <div className="flex items-center gap-2.5">
                      <span className="w-7 h-7 rounded bg-obsidian-950 border border-obsidian-800 flex items-center justify-center font-mono font-bold text-sentinel-cyan">
                        {row.id}
                      </span>
                      <div>
                        <span className="font-bold text-white block">{row.name}</span>
                        <span className="text-[11px] font-mono text-slate-400">
                          Current: {row.score}% / Target: {row.targetFloor}%
                        </span>
                      </div>
                    </div>
                  </td>

                  {/* Current Tier */}
                  <td className="py-3.5 px-4 font-mono whitespace-nowrap">
                    <span className="px-2.5 py-1 rounded bg-obsidian-950 border border-obsidian-800 text-slate-200">
                      Tier {row.currentTier}
                    </span>
                  </td>

                  {/* Target Tier */}
                  <td className="py-3.5 px-4 font-mono whitespace-nowrap">
                    <span className="px-2.5 py-1 rounded bg-sentinel-cyan/15 border border-sentinel-cyan/30 text-sentinel-cyan font-semibold">
                      Tier {row.targetTier}
                    </span>
                  </td>

                  {/* Deficit / Delta Badge */}
                  <td className="py-3.5 px-4 font-mono whitespace-nowrap">
                    {row.isDeficit ? (
                      <span className="px-2.5 py-1 rounded text-[11px] font-bold bg-status-block/15 text-status-block border border-status-block/30">
                        DEFICIT ({row.scoreDelta}%)
                      </span>
                    ) : (
                      <span className="px-2.5 py-1 rounded text-[11px] font-bold bg-status-safe/15 text-status-safe border border-status-safe/30">
                        ON TARGET (+{row.scoreDelta}%)
                      </span>
                    )}
                  </td>

                  {/* Recommended Initiative */}
                  <td className="py-3.5 px-4 text-slate-300">
                    {row.isDeficit ? (
                      <span>{row.initiative}</span>
                    ) : (
                      <span className="text-slate-500 font-mono text-[11px]">
                        Maintain continuous monitoring
                      </span>
                    )}
                  </td>

                  {/* Immediate Budget Allocation */}
                  <td className="py-3.5 px-4 text-right font-mono whitespace-nowrap">
                    {row.isDeficit ? (
                      <span className="px-2.5 py-1 rounded font-bold bg-status-warn/15 text-status-warn border border-status-warn/30">
                        ${row.budgetRequired.toLocaleString("en-US")}
                      </span>
                    ) : (
                      <span className="text-slate-500">$0</span>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>
    </section>
  );
}
