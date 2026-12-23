// src/milestones/day6_resilience_ui.jsx
import React from "react";

/**
 * Shimmering Loading Skeletons matching the Executive KPI & NIST Grid layout
 */
export function DashboardLoadingSkeleton() {
  return (
    <div aria-busy="true" aria-label="Loading CISO Telemetry" className="space-y-6 animate-pulse">
      {/* KPI Strip Skeleton */}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-5">
        {[1, 2, 3].map((idx) => (
          <div
            key={idx}
            className="bg-obsidian-900 border border-obsidian-800 rounded-xl p-5 space-y-3"
          >
            <div className="h-3 w-28 bg-obsidian-800 rounded" />
            <div className="h-8 w-36 bg-obsidian-800 rounded" />
            <div className="h-2 w-full bg-obsidian-800 rounded" />
            <div className="h-3 w-44 bg-obsidian-800 rounded" />
          </div>
        ))}
      </div>

      {/* Pillars Grid Skeleton */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
        {[1, 2, 3, 4, 5, 6].map((idx) => (
          <div
            key={idx}
            className="bg-obsidian-900 border border-obsidian-800 rounded-xl p-5 space-y-4"
          >
            <div className="flex items-center justify-between">
              <div className="h-8 w-32 bg-obsidian-800 rounded" />
              <div className="h-5 w-16 bg-obsidian-800 rounded" />
            </div>
            <div className="h-2 w-full bg-obsidian-800 rounded" />
            <div className="h-3 w-28 bg-obsidian-800 rounded" />
          </div>
        ))}
      </div>
    </div>
  );
}

/**
 * React Class Error Boundary to catch runtime rendering faults gracefully
 */
export class ApiErrorBoundary extends React.Component {
  constructor(props) {
    super(props);
    this.state = { hasError: false, errorMessage: "" };
  }

  static getDerivedStateFromError(error) {
    return {
      hasError: true,
      errorMessage: error?.message || "Unexpected telemetry rendering error",
    };
  }

  handleReset = () => {
    this.setState({ hasError: false, errorMessage: "" });
  };

  render() {
    if (this.state.hasError) {
      return (
        <div className="bg-obsidian-900 border border-status-block/40 rounded-xl p-6 text-center max-w-lg mx-auto my-10">
          <span className="px-3 py-1 rounded-full text-xs font-mono bg-status-block/15 text-status-block border border-status-block/30">
            UI GUARDRAIL • ERROR BOUNDARY TRIGGERED
          </span>
          <h3 className="text-lg font-bold text-white mt-3">
            Telemetry Component Interrupted
          </h3>
          <p className="text-xs font-mono text-slate-400 mt-2">
            {this.state.errorMessage}
          </p>
          <button
            type="button"
            onClick={this.handleReset}
            className="mt-5 px-4 py-2 rounded-lg text-xs font-mono font-semibold bg-sentinel-cyan text-obsidian-950 hover:bg-cyan-400 transition cursor-pointer"
          >
            ↻ Recover Dashboard State
          </button>
        </div>
      );
    }

    return this.props.children;
  }
}
