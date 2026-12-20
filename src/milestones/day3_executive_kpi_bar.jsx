// src/milestones/day3_executive_kpi_bar.jsx
import React from "react";

const DEFAULT_KPI_METRICS = {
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
};

export default function ExecutiveKpiBar({ metrics = DEFAULT_KPI_METRICS }) {
  const {
    maturityTier,
    maxMaturityTier,
    maturityLabel,
    maturityDelta,
    valueAtRiskUsd,
    valueAtRiskDelta,
    protectedAssetsCount,
    activeControlGaps,
    criticalGaps,
    mediumGaps,
  } = metrics;

  return (
    <section aria-label="Executive KPI Summary Strip" className="mb-6">
      <div className="grid grid-cols-1 md:grid-cols-3 gap-5">
        {/* Card 1: Overall Maturity Tier (1–4) */}
        <div className="bg-obsidian-900 border border-obsidian-800 hover:border-sentinel-cyan/50 rounded-xl p-5 transition">
          <div className="flex items-center justify-between">
            <span className="text-[11px] font-mono uppercase tracking-wider text-slate-400">
              Overall Maturity Tier
            </span>
            <span className="px-2 py-0.5 rounded text-[11px] font-mono bg-sentinel-cyan/15 text-sentinel-cyan border border-sentinel-cyan/30">
              {maturityDelta}
            </span>
          </div>

          <div className="mt-3 flex items-baseline gap-2">
            <span className="text-3xl font-bold font-mono text-white">
              Tier {maturityTier}
            </span>
            <span className="text-sm font-mono text-slate-400">
              / {maxMaturityTier}
            </span>
          </div>

          {/* 4-Step Visual Maturity Progress Bar */}
          <div className="mt-3 grid grid-cols-4 gap-1.5">
            {[1, 2, 3, 4].map((step) => (
              <div
                key={step}
                className={`h-1.5 rounded-full ${
                  step <= maturityTier ? "bg-sentinel-cyan" : "bg-obsidian-800"
                }`}
              />
            ))}
          </div>

          <p className="mt-3 text-xs text-slate-400">
            Stage: <span className="text-slate-200 font-medium">{maturityLabel}</span>
          </p>
        </div>

        {/* Card 2: Total Value at Risk ($) */}
        <div className="bg-obsidian-900 border border-obsidian-800 hover:border-status-safe/50 rounded-xl p-5 transition">
          <div className="flex items-center justify-between">
            <span className="text-[11px] font-mono uppercase tracking-wider text-slate-400">
              Total Value at Risk ($)
            </span>
            <span className="px-2 py-0.5 rounded text-[11px] font-mono bg-status-safe/15 text-status-safe border border-status-safe/30">
              {valueAtRiskDelta}
            </span>
          </div>

          <div className="mt-3 flex items-baseline gap-2">
            <span className="text-3xl font-bold font-mono text-white">
              {valueAtRiskUsd}
            </span>
            <span className="text-xs font-mono text-slate-400">USD</span>
          </div>

          <div className="mt-3 w-full bg-obsidian-800 h-1.5 rounded-full overflow-hidden">
            <div className="bg-status-safe h-full w-[66%] rounded-full" />
          </div>

          <p className="mt-3 text-xs text-slate-400">
            Across <span className="text-slate-200 font-mono">{protectedAssetsCount}</span> monitored AI &amp; API endpoints
          </p>
        </div>

        {/* Card 3: Active Control Gaps */}
        <div className="bg-obsidian-900 border border-obsidian-800 hover:border-status-warn/50 rounded-xl p-5 transition">
          <div className="flex items-center justify-between">
            <span className="text-[11px] font-mono uppercase tracking-wider text-slate-400">
              Active Control Gaps
            </span>
            <span className="px-2 py-0.5 rounded text-[11px] font-mono bg-status-warn/15 text-status-warn border border-status-warn/30">
              {criticalGaps === 0 ? "0 CRITICAL" : `${criticalGaps} CRITICAL`}
            </span>
          </div>

          <div className="mt-3 flex items-baseline gap-2">
            <span className="text-3xl font-bold font-mono text-status-warn">
              {activeControlGaps}
            </span>
            <span className="text-sm font-mono text-slate-400">
              Open Policy Gaps
            </span>
          </div>

          <div className="mt-3 flex items-center gap-2 text-[11px] font-mono">
            <span className="px-2 py-0.5 rounded bg-obsidian-950 border border-obsidian-800 text-status-safe">
              Critical: {criticalGaps}
            </span>
            <span className="px-2 py-0.5 rounded bg-obsidian-950 border border-obsidian-800 text-status-warn">
              Medium: {mediumGaps}
            </span>
          </div>

          <p className="mt-2.5 text-xs text-slate-400">
            95.4% automated control coverage active
          </p>
        </div>
      </div>
    </section>
  );
}
