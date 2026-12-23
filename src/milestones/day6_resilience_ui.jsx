// src/App.jsx
import React, { useEffect, useState } from "react";
import Day2DashboardShell from "./milestones/day2_dashboard_shell";
import ExecutiveKpiBar from "./milestones/day3_executive_kpi_bar";
import NistPillarsGrid from "./milestones/day4_nist_pillars_grid";
import { fetchExecutiveDashboardData } from "./milestones/day6_api_client";
import { ApiErrorBoundary, DashboardLoadingSkeleton } from "./milestones/day6_resilience_ui";

export default function App() {
  const [loading, setLoading] = useState(true);
  const [telemetryState, setTelemetryState] = useState(null);

  useEffect(() => {
    let mounted = true;
    fetchExecutiveDashboardData().then((res) => {
      if (mounted) {
        setTelemetryState(res);
        setLoading(false);
      }
    });
    return () => {
      mounted = false;
    };
  }, []);

  return (
    <ApiErrorBoundary>
      <Day2DashboardShell>
        {/* API Connection / Fallback Status Banner */}
        {telemetryState && (
          <div className="mb-4 flex items-center justify-between bg-obsidian-900/90 border border-obsidian-800 rounded-lg px-4 py-2.5 text-xs font-mono">
            <span className="text-slate-400">
              API CLIENT:{" "}
              <strong className={telemetryState.isMockFallback ? "text-status-warn" : "text-status-safe"}>
                {telemetryState.isMockFallback ? "MOCK FALLBACK ACTIVE" : "LIVE BACKEND CONNECTED"}
              </strong>
            </span>
            <span className="text-slate-400">
              Sync Time: <strong className="text-sentinel-cyan">{telemetryState.fetchLatencyMs}ms</strong>
            </span>
          </div>
        )}

        {loading ? (
          <DashboardLoadingSkeleton />
        ) : (
          <>
            <ExecutiveKpiBar metrics={telemetryState?.data?.kpiMetrics} />
            <NistPillarsGrid />
          </>
        )}
      </Day2DashboardShell>
    </ApiErrorBoundary>
  );
}
