// src/milestones/day7_dashboard_skeleton_v1.jsx
import React, { useEffect, useState, useCallback } from "react";
import { apiClient } from "./day6_api_client";
import Day2DashboardShell from "./day2_dashboard_shell";
import ExecutiveKpiBar from "./day3_executive_kpi_bar";
import NistPillarsGrid, { DEFAULT_NIST_CSF_PILLARS } from "./day4_nist_pillars_grid";
import { ApiErrorBoundary, DashboardLoadingSkeleton } from "./day6_resilience_ui";

const MEMBER3_MOCK_SNAPSHOT = {
  source: "Member-3-Mock-API-v1",
  endpoint: "/api/v1/dashboard/skeleton",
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
  pillars: DEFAULT_NIST_CSF_PILLARS,
};

export default function Day7DashboardSkeletonV1() {
  const [loading, setLoading] = useState(true);
  const [syncMeta, setSyncMeta] = useState({
    connectedToMember3: false,
    latencyMs: 0,
    lastSyncedAt: "Initializing...",
    endpointUrl: "http://localhost:8000/api/v1/dashboard/skeleton",
  });
  const [dashboardPayload, setDashboardPayload] = useState(MEMBER3_MOCK_SNAPSHOT);

  const loadMember3Feed = useCallback(async () => {
    setLoading(true);
    const t0 = performance.now();
    try {
      const response = await apiClient.get("/dashboard/skeleton");
      const elapsed = Math.round(performance.now() - t0);
      setDashboardPayload({
        ...MEMBER3_MOCK_SNAPSHOT,
        ...response.data,
      });
      setSyncMeta({
        connectedToMember3: true,
        latencyMs: elapsed,
        lastSyncedAt: new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit", second: "2-digit" }),
        endpointUrl: `${apiClient.defaults.baseURL}/dashboard/skeleton`,
      });
    } catch {
      // Seamless fallback when Member 3 local mock server is not running
      await new Promise((r) => setTimeout(r, 350));
      const elapsed = Math.round(performance.now() - t0);
      setDashboardPayload(MEMBER3_MOCK_SNAPSHOT);
      setSyncMeta({
        connectedToMember3: false,
        latencyMs: elapsed,
        lastSyncedAt: new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit", second: "2-digit" }),
        endpointUrl: `${apiClient.defaults.baseURL}/dashboard/skeleton (Fallback Mode)`,
      });
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadMember3Feed();
  }, [loadMember3Feed]);

  return (
    <ApiErrorBoundary>
      <Day2DashboardShell>
        {/* Week 1 UI Demo: Member 3 API Connection Telemetry Strip */}
        <div className="mb-5 bg-obsidian-900 border border-obsidian-800 rounded-xl p-4 flex flex-col md:flex-row md:items-center md:justify-between gap-3">
          <div className="flex flex-wrap items-center gap-2.5 text-xs font-mono">
            <span className="px-2.5 py-0.5 rounded bg-sentinel-cyan/15 text-sentinel-cyan border border-sentinel-cyan/30 font-bold">
              WEEK 1 DEMO • SKELETON V1
            </span>
            <span
              className={`px-2.5 py-0.5 rounded border ${
                syncMeta.connectedToMember3
                  ? "bg-status-safe/15 text-status-safe border-status-safe/30"
                  : "bg-status-warn/15 text-status-warn border-status-warn/30"
              }`}
            >
              {syncMeta.connectedToMember3
                ? "● MEMBER 3 MOCK SERVER LIVE"
                : "● MEMBER 3 SCHEMA SIMULATED (OFFLINE FALLBACK)"}
            </span>
            <span className="text-slate-400">
              Sync: <strong className="text-white">{syncMeta.latencyMs}ms</strong> • Updated: {syncMeta.lastSyncedAt}
            </span>
          </div>

          <button
            type="button"
            onClick={loadMember3Feed}
            disabled={loading}
            className="self-start md:self-auto px-3.5 py-1.5 rounded-lg text-xs font-mono font-semibold bg-obsidian-800 hover:bg-slate-700 text-sentinel-cyan border border-sentinel-cyan/30 transition cursor-pointer disabled:opacity-50"
          >
            {loading ? "⟳ Syncing..." : "↻ Re-Sync Member 3 Feed"}
          </button>
        </div>

        {/* Live Dashboard Content */}
        {loading ? (
          <DashboardLoadingSkeleton />
        ) : (
          <>
            <ExecutiveKpiBar metrics={dashboardPayload.kpiMetrics} />
            <NistPillarsGrid pillars={dashboardPayload.pillars} />
          </>
        )}
      </Day2DashboardShell>
    </ApiErrorBoundary>
  );
}
