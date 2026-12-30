// src/milestones/day7_dashboard_skeleton_v1.jsx
import React, { useEffect, useState, useCallback, useMemo } from "react";
import { apiClient } from "./day6_api_client";
import Day2DashboardShell from "./day2_dashboard_shell";
import ExecutiveKpiBar from "./day3_executive_kpi_bar";
import NistPillarsGrid from "./day4_nist_pillars_grid";
import FindingsTable from "./day8_findings_table";
import TargetProfileSelector, {
  TARGET_PROFILES,
  recalculatePillarsForProfile,
} from "./day9_target_profile_selector";
import ProfileGapView from "./day10_profile_gap_view";
import VisualizationGridLayout from "./day11_visualization_grid";
import { ApiErrorBoundary, DashboardLoadingSkeleton } from "./day6_resilience_ui";

export default function Day7DashboardSkeletonV1() {
  const [loading, setLoading] = useState(true);
  const [selectedProfileId, setSelectedProfileId] = useState("BASELINE");
  const [syncMeta, setSyncMeta] = useState({
    connectedToMember3: false,
    latencyMs: 0,
    lastSyncedAt: "Initializing...",
  });

  const loadMember3Feed = useCallback(async () => {
    setLoading(true);
    const t0 = performance.now();
    try {
      await apiClient.get("/dashboard/skeleton");
      const elapsed = Math.round(performance.now() - t0);
      setSyncMeta({
        connectedToMember3: true,
        latencyMs: elapsed,
        lastSyncedAt: new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit", second: "2-digit" }),
      });
    } catch {
      await new Promise((r) => setTimeout(r, 300));
      const elapsed = Math.round(performance.now() - t0);
      setSyncMeta({
        connectedToMember3: false,
        latencyMs: elapsed,
        lastSyncedAt: new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit", second: "2-digit" }),
      });
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadMember3Feed();
  }, [loadMember3Feed]);

  const activeProfile = TARGET_PROFILES[selectedProfileId] || TARGET_PROFILES.BASELINE;
  const recalculatedPillars = useMemo(
    () => recalculatePillarsForProfile(selectedProfileId),
    [selectedProfileId]
  );

  return (
    <ApiErrorBoundary>
      <Day2DashboardShell>
        {/* Member 3 API Connection Telemetry Strip */}
        <div className="mb-4 bg-obsidian-900 border border-obsidian-800 rounded-xl p-4 flex flex-col md:flex-row md:items-center md:justify-between gap-3">
          <div className="flex flex-wrap items-center gap-2.5 text-xs font-mono">
            <span className="px-2.5 py-0.5 rounded bg-sentinel-cyan/15 text-sentinel-cyan border border-sentinel-cyan/30 font-bold">
              GOVERNX • LIVE CISO TELEMETRY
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

        {/* Day 9 CISO Target Profile Selector */}
        <TargetProfileSelector
          selectedProfileId={selectedProfileId}
          onSelectProfile={setSelectedProfileId}
        />

        {/* Live Recalculated Dashboard Content */}
        {loading ? (
          <DashboardLoadingSkeleton />
        ) : (
          <>
            <ExecutiveKpiBar metrics={activeProfile.kpiMetrics} />
            <VisualizationGridLayout
              selectedProfileId={selectedProfileId}
              pillars={recalculatedPillars}
            />
            <NistPillarsGrid pillars={recalculatedPillars} />
            <ProfileGapView
              selectedProfileId={selectedProfileId}
              pillars={recalculatedPillars}
            />
            <FindingsTable />
          </>
        )}
      </Day2DashboardShell>
    </ApiErrorBoundary>
  );
}
