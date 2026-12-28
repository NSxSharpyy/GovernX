// src/milestones/day9_target_profile_selector.jsx
import React from "react";
import { DEFAULT_NIST_CSF_PILLARS } from "./day4_nist_pillars_grid";

export const TARGET_PROFILES = {
  BASELINE: {
    id: "BASELINE",
    label: "Baseline Enterprise",
    frameworkTag: "NIST CSF 2.0 Standard",
    targetScoreFloor: 90,
    description: "Standard corporate cloud & AI governance baseline across production endpoints.",
    kpiMetrics: {
      maturityTier: 3,
      maxMaturityTier: 4,
      maturityLabel: "Managed & Quantized",
      maturityDelta: "+1 Tier QoQ",
      valueAtRiskUsd: "$1,480,000",
      valueAtRiskDelta: "-34.2% Exposure",
      protectedAssetsCount: 42,
      activeControlGaps: 2,
      criticalGaps: 0,
      mediumGaps: 2,
    },
    pillarAdjustments: { GV: 0, ID: 0, PR: 0, DE: 0, RS: 0, RC: 0 },
  },
  FINTECH: {
    id: "FINTECH",
    label: "FinTech / Banking",
    frameworkTag: "PCI-DSS v4.0 • SOC2 Type II",
    targetScoreFloor: 96,
    description: "Strict financial transaction protection, cryptographic key rotation, and zero-leak enforcement.",
    kpiMetrics: {
      maturityTier: 3,
      maxMaturityTier: 4,
      maturityLabel: "Strict Financial Controls",
      maturityDelta: "PCI-DSS Audit Mode",
      valueAtRiskUsd: "$3,920,000",
      valueAtRiskDelta: "2 High-Priority Gaps",
      protectedAssetsCount: 42,
      activeControlGaps: 4,
      criticalGaps: 1,
      mediumGaps: 3,
    },
    pillarAdjustments: { GV: -1, ID: -2, PR: 0, DE: -1, RS: -3, RC: -4 },
  },
  HEALTHCARE: {
    id: "HEALTHCARE",
    label: "Healthcare / Life Sciences",
    frameworkTag: "HIPAA • HITECH PHI Guard",
    targetScoreFloor: 98,
    description: "Maximum ePHI privacy isolation, multi-region disaster recovery RPO, and strict prompt redaction.",
    kpiMetrics: {
      maturityTier: 2,
      maxMaturityTier: 4,
      maturityLabel: "Heightened PHI Compliance",
      maturityDelta: "HIPAA Hardening Req.",
      valueAtRiskUsd: "$5,150,000",
      valueAtRiskDelta: "6 Control Gaps Open",
      protectedAssetsCount: 42,
      activeControlGaps: 6,
      criticalGaps: 2,
      mediumGaps: 4,
    },
    pillarAdjustments: { GV: -2, ID: -4, PR: -1, DE: -2, RS: -4, RC: -6 },
  },
};

export function recalculatePillarsForProfile(profileKey) {
  const profile = TARGET_PROFILES[profileKey] || TARGET_PROFILES.BASELINE;
  return DEFAULT_NIST_CSF_PILLARS.map((pillar) => {
    const delta = profile.pillarAdjustments[pillar.id] || 0;
    const adjustedScore = Math.max(70, Math.min(100, pillar.score + delta));
    const meetsTarget = adjustedScore >= profile.targetScoreFloor;
    return {
      ...pillar,
      score: adjustedScore,
      status: meetsTarget ? "OPTIMAL" : adjustedScore >= profile.targetScoreFloor - 3 ? "ACTIVE" : "REVIEW",
    };
  });
}

export default function TargetProfileSelector({ selectedProfileId, onSelectProfile }) {
  const currentProfile = TARGET_PROFILES[selectedProfileId] || TARGET_PROFILES.BASELINE;

  return (
    <section
      aria-label="Target Compliance Profile Selector"
      className="mb-5 bg-obsidian-900 border border-obsidian-800 rounded-xl p-4 flex flex-col lg:flex-row lg:items-center lg:justify-between gap-4"
    >
      <div>
        <div className="flex flex-wrap items-center gap-2">
          <span className="text-[11px] font-mono uppercase tracking-widest text-sentinel-cyan">
            Day 9 • CISO Target Profile Switcher
          </span>
          <span className="px-2 py-0.5 rounded text-[11px] font-mono bg-obsidian-950 border border-obsidian-800 text-slate-300">
            {currentProfile.frameworkTag}
          </span>
          <span className="px-2 py-0.5 rounded text-[11px] font-mono bg-sentinel-cyan/15 text-sentinel-cyan border border-sentinel-cyan/30">
            Target Floor: ≥ {currentProfile.targetScoreFloor}%
          </span>
        </div>
        <p className="text-xs text-slate-400 mt-1.5">{currentProfile.description}</p>
      </div>

      {/* Profile Selector Dropdown + Quick Pills */}
      <div className="flex flex-wrap items-center gap-3 shrink-0">
        <label htmlFor="target-profile-select" className="text-xs font-mono text-slate-400">
          Active Profile:
        </label>
        <select
          id="target-profile-select"
          value={selectedProfileId}
          onChange={(e) => onSelectProfile(e.target.value)}
          className="bg-obsidian-950 border border-sentinel-cyan/50 focus:border-sentinel-cyan rounded-lg px-3.5 py-2 text-xs font-mono font-semibold text-white outline-none cursor-pointer"
        >
          {Object.values(TARGET_PROFILES).map((prof) => (
            <option key={prof.id} value={prof.id}>
              {prof.label} (≥ {prof.targetScoreFloor}%)
            </option>
          ))}
        </select>
      </div>
    </section>
  );
}
