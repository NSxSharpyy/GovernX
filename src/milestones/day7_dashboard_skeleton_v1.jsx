// src/milestones/day4_nist_pillars_grid.jsx
import React, { useState } from "react";
import PillarDetailModal from "./day5_pillar_detail_modal";

export const DEFAULT_NIST_CSF_PILLARS = [
  {
    id: "GV",
    name: "Govern",
    score: 98,
    tier: "Tier 4",
    status: "OPTIMAL",
    controlsActive: "14 / 14",
    mappedModule: "Dynamic SOC Threshold API & SHA256 Model Locks",
    description: "Establishes enterprise AI risk appetite, policy hot-reloading, and cryptographic model governance.",
  },
  {
    id: "ID",
    name: "Identify",
    score: 96,
    tier: "Tier 3",
    status: "OPTIMAL",
    controlsActive: "12 / 12",
    mappedModule: "SIEM Telemetry Lineage & Asset Inventory",
    description: "Maintains real-time visibility across 42 API routes, model versions, and privacy-safe audit hashes.",
  },
  {
    id: "PR",
    name: "Protect",
    score: 99,
    tier: "Tier 4",
    status: "OPTIMAL",
    controlsActive: "18 / 18",
    mappedModule: "INT8 Threat Classifier & Adversarial Hardening",
    description: "Blocks SQLi, prompt injections, and obfuscated leetspeak payloads prior to upstream LLM execution.",
  },
  {
    id: "DE",
    name: "Detect",
    score: 98,
    tier: "Tier 4",
    status: "OPTIMAL",
    controlsActive: "15 / 15",
    mappedModule: "Canary Token & Outbound Toxicity Scanner",
    description: "Continuously inspects inbound requests and outbound responses under a strict <15ms P95 latency SLA.",
  },
  {
    id: "RS",
    name: "Respond",
    score: 95,
    tier: "Tier 3",
    status: "ACTIVE",
    controlsActive: "10 / 11",
    mappedModule: "Edge HTTP 403 Blocker & FastText Fallback",
    description: "Triggers instant automated containment, step-up challenges, and circuit-breaker failover on spikes.",
  },
  {
    id: "RC",
    name: "Recover",
    score: 92,
    tier: "Tier 3",
    status: "REVIEW",
    controlsActive: "8 / 9",
    mappedModule: "CPU Throttling Guard & Pre-Warmed Cold-Boot",
    description: "Restores full primary inference throughput automatically after container throttling or scale-up events.",
  },
];

export default function NistPillarsGrid({ pillars = DEFAULT_NIST_CSF_PILLARS }) {
  const [selectedPillarId, setSelectedPillarId] = useState("PR");
  const [drawerPillar, setDrawerPillar] = useState(null);

  const activePillar = pillars.find((p) => p.id === selectedPillarId) || pillars[0];

  const getStatusBadgeStyle = (status) => {
    if (status === "OPTIMAL") {
      return "bg-status-safe/15 text-status-safe border-status-safe/30";
    }
    if (status === "ACTIVE") {
      return "bg-sentinel-cyan/15 text-sentinel-cyan border-sentinel-cyan/30";
    }
    return "bg-status-warn/15 text-status-warn border-status-warn/30";
  };

  return (
    <section aria-label="NIST CSF 2.0 Six Core Pillars" className="mb-6">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-2 mb-4">
        <div>
          <span className="text-[11px] font-mono uppercase tracking-widest text-sentinel-cyan">
            NIST CSF 2.0 Framework • Live 6-Pillar Telemetry
          </span>
          <h3 className="text-base font-bold text-white mt-0.5">
            Six Core Security Pillars ({pillars.length} / 6 Active)
          </h3>
        </div>
        <span className="text-xs font-mono text-slate-400">
          Click any pillar card to open the Subcategory &amp; Cloud Asset Drawer
        </span>
      </div>

      {/* 6 Interactive Pillar Cards Grid */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
        {pillars.map((pillar) => {
          const isSelected = pillar.id === selectedPillarId;
          return (
            <button
              key={pillar.id}
              type="button"
              onClick={() => {
                setSelectedPillarId(pillar.id);
                setDrawerPillar(pillar);
              }}
              className={`text-left rounded-xl p-5 border transition cursor-pointer ${
                isSelected
                  ? "bg-obsidian-900 border-sentinel-cyan ring-1 ring-sentinel-cyan/40"
                  : "bg-obsidian-900/90 border-obsidian-800 hover:border-slate-600"
              }`}
            >
              <div className="flex items-center justify-between">
                <div className="flex items-center gap-2.5">
                  <span className="w-8 h-8 rounded-lg bg-obsidian-950 border border-obsidian-800 flex items-center justify-center text-xs font-mono font-bold text-sentinel-cyan">
                    {pillar.id}
                  </span>
                  <div>
                    <h4 className="text-sm font-bold text-white">{pillar.name}</h4>
                    <span className="text-[11px] font-mono text-slate-400">{pillar.tier}</span>
                  </div>
                </div>

                <span
                  className={`px-2 py-0.5 rounded text-[10px] font-mono border ${getStatusBadgeStyle(
                    pillar.status
                  )}`}
                >
                  {pillar.status}
                </span>
              </div>

              {/* Score & Progress Bar */}
              <div className="mt-4">
                <div className="flex items-center justify-between text-xs font-mono mb-1.5">
                  <span className="text-slate-400">Compliance Score</span>
                  <span className="text-white font-bold">{pillar.score}%</span>
                </div>
                <div className="w-full h-1.5 bg-obsidian-950 rounded-full overflow-hidden">
                  <div
                    className={`h-full rounded-full transition-all ${
                      pillar.score >= 96
                        ? "bg-status-safe"
                        : pillar.score >= 94
                        ? "bg-sentinel-cyan"
                        : "bg-status-warn"
                    }`}
                    style={{ width: `${pillar.score}%` }}
                  />
                </div>
              </div>

              <div className="mt-3 pt-3 border-t border-obsidian-800 flex items-center justify-between text-[11px] font-mono text-slate-400">
                <span>Controls: {pillar.controlsActive}</span>
                <span className="text-sentinel-cyan">Open Drawer →</span>
              </div>
            </button>
          );
        })}
      </div>

      {/* Selected Pillar Summary Banner */}
      <div className="mt-4 bg-obsidian-900 border border-obsidian-800 rounded-xl p-5 flex flex-col md:flex-row md:items-center md:justify-between gap-4">
        <div>
          <div className="flex items-center gap-2">
            <span className="text-xs font-mono px-2 py-0.5 rounded bg-sentinel-cyan/15 text-sentinel-cyan border border-sentinel-cyan/30">
              {activePillar.id} • {activePillar.name.toUpperCase()}
            </span>
            <span className="text-xs font-mono text-slate-400">
              Mapped Engine: <strong className="text-slate-200">{activePillar.mappedModule}</strong>
            </span>
          </div>
          <p className="text-xs text-slate-300 mt-2">{activePillar.description}</p>
        </div>

        <button
          type="button"
          onClick={() => setDrawerPillar(activePillar)}
          className="shrink-0 px-4 py-2 rounded-lg text-xs font-mono font-semibold bg-obsidian-800 hover:bg-slate-700 text-sentinel-cyan border border-sentinel-cyan/30 transition cursor-pointer"
        >
          Inspect Subcategories ({activePillar.controlsActive})
        </button>
      </div>

      {/* Day 5 Slide-Over Drill-Down Drawer */}
      <PillarDetailModal pillar={drawerPillar} onClose={() => setDrawerPillar(null)} />
    </section>
  );
}
