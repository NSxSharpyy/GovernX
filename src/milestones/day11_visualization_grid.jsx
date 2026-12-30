// src/milestones/day11_visualization_grid.jsx
import React, { useMemo } from "react";
import { TARGET_PROFILES } from "./day9_target_profile_selector";

/**
 * Helper: Computes SVG polygon coordinates for the 6-axis NIST CSF 2.0 Radar Chart
 */
function buildRadarPoints(values, radius = 78, cx = 110, cy = 105) {
  return values
    .map((val, idx) => {
      const angle = (Math.PI * 2 * idx) / values.length - Math.PI / 2;
      const r = (Math.max(0, Math.min(100, val)) / 100) * radius;
      const x = cx + r * Math.cos(angle);
      const y = cy + r * Math.sin(angle);
      return `${x.toFixed(1)},${y.toFixed(1)}`;
    })
    .join(" ");
}

export default function VisualizationGridLayout({
  selectedProfileId = "BASELINE",
  pillars = [],
  customSlots = {},
}) {
  const activeProfile = TARGET_PROFILES[selectedProfileId] || TARGET_PROFILES.BASELINE;
  const targetFloor = activeProfile.targetScoreFloor;

  const radarData = useMemo(() => {
    const orderedIds = ["GV", "ID", "PR", "DE", "RS", "RC"];
    const scores = orderedIds.map(
      (id) => pillars.find((p) => p.id === id)?.score ?? 90
    );
    const targets = orderedIds.map(() => targetFloor);

    return {
      labels: orderedIds,
      currentPolygon: buildRadarPoints(scores),
      targetPolygon: buildRadarPoints(targets),
      outerRing: buildRadarPoints([100, 100, 100, 100, 100, 100]),
      midRing: buildRadarPoints([75, 75, 75, 75, 75, 75]),
      avgScore: Math.round(scores.reduce((a, b) => a + b, 0) / scores.length),
    };
  }, [pillars, targetFloor]);

  // Monte Carlo curve parameters scaled dynamically by active Target Profile
  const monteCarloStats = useMemo(() => {
    if (selectedProfileId === "HEALTHCARE") {
      return {
        p50Loss: "$1.85M",
        p95VaR: "$5.15M",
        iterations: "10,000 Runs",
        curvePath: "M 18 145 Q 65 30, 125 85 T 265 148",
        areaPath: "M 18 145 Q 65 30, 125 85 T 265 148 L 265 155 L 18 155 Z",
      };
    }
    if (selectedProfileId === "FINTECH") {
      return {
        p50Loss: "$1.32M",
        p95VaR: "$3.92M",
        iterations: "10,000 Runs",
        curvePath: "M 18 145 Q 58 42, 115 95 T 265 148",
        areaPath: "M 18 145 Q 58 42, 115 95 T 265 148 L 265 155 L 18 155 Z",
      };
    }
    return {
      p50Loss: "$540K",
      p95VaR: "$1.48M",
      iterations: "10,000 Runs",
      curvePath: "M 18 145 Q 48 52, 100 108 T 265 148",
      areaPath: "M 18 145 Q 48 52, 100 108 T 265 148 L 265 155 L 18 155 Z",
    };
  }, [selectedProfileId]);

  const maturityPct = Math.round((activeProfile.kpiMetrics.maturityTier / 4) * 100);
  const gaugeCircumference = 251.2; // 2 * pi * 40
  const gaugeOffset = gaugeCircumference - (maturityPct / 100) * gaugeCircumference;

  return (
    <section aria-label="Member 6 Executive Visualization Grid" className="mb-8">
      {/* Section Header */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-2 mb-4">
        <div>
          <span className="text-[11px] font-mono uppercase tracking-widest text-sentinel-cyan">
            Day 11 • Member 6 Analytics &amp; Visualization Slots
          </span>
          <h3 className="text-base font-bold text-white mt-0.5">
            Executive Risk &amp; Maturity Visualization Grid
          </h3>
        </div>
        <span className="text-xs font-mono text-slate-400">
          3 Dedicated Responsive Chart Slots • Profile: <strong className="text-slate-200">{activeProfile.label}</strong>
        </span>
      </div>

      {/* Responsive 3-Slot Visualization Grid */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-5">
        {/* SLOT 1: NIST CSF 2.0 6-Pillar Radar Chart */}
        <div
          data-slot-id="member6-slot-nist-radar"
          className="bg-obsidian-900 border border-obsidian-800 rounded-xl p-5 flex flex-col justify-between"
        >
          <div className="flex items-center justify-between border-b border-obsidian-800 pb-3">
            <div>
              <span className="text-[10px] font-mono uppercase text-sentinel-cyan">
                SLOT 01 • RADAR TELEMETRY
              </span>
              <h4 className="text-sm font-bold text-white mt-0.5">
                NIST 6-Pillar Coverage Radar
              </h4>
            </div>
            <span className="px-2 py-0.5 rounded text-[10px] font-mono bg-obsidian-950 border border-obsidian-800 text-slate-300">
              AVG {radarData.avgScore}%
            </span>
          </div>

          {/* Mount custom Member 6 Radar Chart if passed, else render live SVG preview */}
          <div className="my-4 flex items-center justify-center">
            {customSlots.radarChart ? (
              customSlots.radarChart
            ) : (
              <svg viewBox="0 0 220 210" className="w-52 h-48 overflow-visible" role="img" aria-label="NIST Radar Preview">
                {/* Concentric Hex Rings */}
                <polygon points={radarData.outerRing} fill="none" stroke="#1E293B" strokeWidth="1" />
                <polygon points={radarData.midRing} fill="none" stroke="#1E293B" strokeDasharray="3 3" strokeWidth="1" />
                {/* Target Floor Polygon */}
                <polygon
                  points={radarData.targetPolygon}
                  fill="rgba(245, 158, 11, 0.08)"
                  stroke="#F59E0B"
                  strokeDasharray="4 2"
                  strokeWidth="1.5"
                />
                {/* Current Score Polygon */}
                <polygon
                  points={radarData.currentPolygon}
                  fill="rgba(6, 182, 212, 0.22)"
                  stroke="#06B6D4"
                  strokeWidth="2"
                />
                {/* Axis Labels */}
                {[
                  { id: "GV", x: 110, y: 16 },
                  { id: "ID", x: 192, y: 62 },
                  { id: "PR", x: 192, y: 154 },
                  { id: "DE", x: 110, y: 202 },
                  { id: "RS", x: 26, y: 154 },
                  { id: "RC", x: 26, y: 62 },
                ].map((axis) => (
                  <text
                    key={axis.id}
                    x={axis.x}
                    y={axis.y}
                    textAnchor="middle"
                    fill="#94A3B8"
                    fontSize="10"
                    fontFamily="JetBrains Mono, monospace"
                    fontWeight="bold"
                  >
                    {axis.id}
                  </text>
                ))}
              </svg>
            )}
          </div>

          <div className="pt-3 border-t border-obsidian-800 flex items-center justify-between text-[11px] font-mono">
            <span className="text-sentinel-cyan">■ Current ({radarData.avgScore}%)</span>
            <span className="text-status-warn">┄ Target Floor ({targetFloor}%)</span>
          </div>
        </div>

        {/* SLOT 2: Monte Carlo Financial Loss Exceedance Curve */}
        <div
          data-slot-id="member6-slot-monte-carlo"
          className="bg-obsidian-900 border border-obsidian-800 rounded-xl p-5 flex flex-col justify-between"
        >
          <div className="flex items-center justify-between border-b border-obsidian-800 pb-3">
            <div>
              <span className="text-[10px] font-mono uppercase text-sentinel-cyan">
                SLOT 02 • MONTE CARLO SIMULATION
              </span>
              <h4 className="text-sm font-bold text-white mt-0.5">
                Loss Exceedance Curve (VaR)
              </h4>
            </div>
            <span className="px-2 py-0.5 rounded text-[10px] font-mono bg-obsidian-950 border border-obsidian-800 text-slate-300">
              {monteCarloStats.iterations}
            </span>
          </div>

          <div className="my-4">
            {customSlots.monteCarloChart ? (
              customSlots.monteCarloChart
            ) : (
              <svg viewBox="0 0 280 165" className="w-full h-44" role="img" aria-label="Monte Carlo Loss Curve">
                <defs>
                  <linearGradient id="mcGradient" x1="0" y1="0" x2="0" y2="1">
                    <stop offset="0%" stopColor="#EF4444" stopOpacity="0.35" />
                    <stop offset="100%" stopColor="#06B6D4" stopOpacity="0.02" />
                  </linearGradient>
                </defs>
                {/* Grid Baselines */}
                <line x1="18" y1="155" x2="265" y2="155" stroke="#1E293B" strokeWidth="1.5" />
                <line x1="18" y1="20" x2="18" y2="155" stroke="#1E293B" strokeWidth="1.5" />
                <line x1="165" y1="25" x2="165" y2="155" stroke="#EF4444" strokeDasharray="3 3" strokeWidth="1" />
                {/* Distribution Curve */}
                <path d={monteCarloStats.areaPath} fill="url(#mcGradient)" />
                <path d={monteCarloStats.curvePath} fill="none" stroke="#06B6D4" strokeWidth="2.5" />
                <text x="170" y="36" fill="#EF4444" fontSize="9" fontFamily="JetBrains Mono, monospace">
                  95% VaR ({monteCarloStats.p95VaR})
                </text>
              </svg>
            )}
          </div>

          <div className="pt-3 border-t border-obsidian-800 flex items-center justify-between text-[11px] font-mono">
            <span className="text-slate-400">Median Loss: <strong className="text-white">{monteCarloStats.p50Loss}</strong></span>
            <span className="text-status-block">95% VaR: <strong>{monteCarloStats.p95VaR}</strong></span>
          </div>
        </div>

        {/* SLOT 3: Executive Maturity & Inference SLA Gauges */}
        <div
          data-slot-id="member6-slot-maturity-gauges"
          className="bg-obsidian-900 border border-obsidian-800 rounded-xl p-5 flex flex-col justify-between"
        >
          <div className="flex items-center justify-between border-b border-obsidian-800 pb-3">
            <div>
              <span className="text-[10px] font-mono uppercase text-sentinel-cyan">
                SLOT 03 • MATURITY &amp; SLA GAUGES
              </span>
              <h4 className="text-sm font-bold text-white mt-0.5">
                Executive Readiness Gauge
              </h4>
            </div>
            <span className="px-2 py-0.5 rounded text-[10px] font-mono bg-status-safe/15 text-status-safe border border-status-safe/30">
              SLA PASS
            </span>
          </div>

          <div className="my-3 flex flex-col items-center justify-center">
            {customSlots.maturityGauges ? (
              customSlots.maturityGauges
            ) : (
              <>
                <div className="relative w-28 h-28 flex items-center justify-center">
                  <svg className="w-28 h-28 -rotate-90" viewBox="0 0 100 100">
                    <circle
                      cx="50"
                      cy="50"
                      r="40"
                      fill="none"
                      stroke="#1E293B"
                      strokeWidth="9"
                    />
                    <circle
                      cx="50"
                      cy="50"
                      r="40"
                      fill="none"
                      stroke="#10B981"
                      strokeWidth="9"
                      strokeDasharray={gaugeCircumference}
                      strokeDashoffset={gaugeOffset}
                      strokeLinecap="round"
                    />
                  </svg>
                  <div className="absolute text-center font-mono">
                    <span className="text-lg font-bold text-white block">
                      Tier {activeProfile.kpiMetrics.maturityTier}
                    </span>
                    <span className="text-[10px] text-status-safe">{maturityPct}%</span>
                  </div>
                </div>

                {/* Secondary SLA Sub-Bars */}
                <div className="w-full mt-3 space-y-2 text-[11px] font-mono">
                  <div>
                    <div className="flex justify-between text-slate-400 mb-1">
                      <span>INT8 Detection Proof</span>
                      <span className="text-status-safe">98.0%</span>
                    </div>
                    <div className="w-full h-1.5 bg-obsidian-950 rounded-full overflow-hidden">
                      <div className="h-full bg-status-safe w-[98%]" />
                    </div>
                  </div>
                  <div>
                    <div className="flex justify-between text-slate-400 mb-1">
                      <span>P95 Latency Budget (15ms)</span>
                      <span className="text-sentinel-cyan">9.8ms</span>
                    </div>
                    <div className="w-full h-1.5 bg-obsidian-950 rounded-full overflow-hidden">
                      <div className="h-full bg-sentinel-cyan w-[65%]" />
                    </div>
                  </div>
                </div>
              </>
            )}
          </div>

          <div className="pt-3 border-t border-obsidian-800 flex items-center justify-between text-[11px] font-mono text-slate-400">
            <span>Slot Ready: Member 6</span>
            <span className="text-status-safe">● Synchronized</span>
          </div>
        </div>
      </div>
    </section>
  );
}
