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
import LiveSyncControls from "./day12_live_sync_controls";
import DriftAlertBanner from "./day13_drift_alert_banner";
import MidProjectUiVerificationSignoff from "./day14_15_ui_verification_signoff";
import { ApiErrorBoundary, DashboardLoadingSkeleton } from "./day6_resilience_ui";

export default function Day7DashboardSkeletonV1() {
  const [loading, setLoading] = useState(true);
  const [selectedProfileId, setSelectedProfileId] = useState("BASELINE");
  const [activeDrift, setActiveDrift] = useState(null);
  const [syncMeta, setSyncMeta] = useState({
    connectedToMember3: false,
    latencyMs: 0,
    lastSyncedAt: "Initializing...",
  });

  const loadMember3Feed = useCallback(async (silent = false) => {
    if (!silent) setLoading(true);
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
      await new Promise((r) => setTimeout(r, 250));
      const elapsed = Math.round(performance.now() - t0);
      setSyncMeta({
        connectedToMember3: false,
        latencyMs: elapsed,
        lastSyncedAt: new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit", second: "2-digit" }),
      });
    } finally {
      if (!silent) setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadMember3Feed(false);
  }, [loadMember3Feed]);

  const activeProfile = TARGET_PROFILES[selectedProfileId] || TARGET_PROFILES.BASELINE;

  const recalculatedPillars = useMemo(() => {
    const basePillars = recalculatePillarsForProfile(selectedProfileId);
    if (!activeDrift) return basePillars;

    return basePillars.map((pillar) =>
      pillar.id === activeDrift.pillarId
        ? {
            ...pillar,
            score: activeDrift.currentScore,
            status: "REVIEW",
          }
        : pillar
    );
  }, [selectedProfileId, activeDrift]);

  return (
    <ApiErrorBoundary>
      <Day2DashboardShell>
        {/* Days 14-15 Mid-Project Audit UI Verification Sign-Off */}
        <MidProjectUiVerificationSignoff
          selectedProfileId={selectedProfileId}
          pillars={recalculatedPillars}
          activeDrift={activeDrift}
        />

        {/* Day 13 Real-Time Configuration Drift Alert Banner */}
        <DriftAlertBanner
          activeDrift={activeDrift}
          onSimulateDrift={(driftEvent) => setActiveDrift(driftEvent)}
          onRemediateDrift={() => setActiveDrift(null)}
        />

        {/* Day 12 Live Polling & Compliance Scan Ingestion Controls */}
        <LiveSyncControls
          connectedToServer={syncMeta.connectedToMember3}
          syncLatencyMs={syncMeta.latencyMs}
          lastSyncedAt={syncMeta.lastSyncedAt}
          onRefreshData={() => loadMember3Feed(true)}
        />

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
