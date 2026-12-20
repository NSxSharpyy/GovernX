// src/App.jsx
import React from "react";
import Day2DashboardShell from "./milestones/day2_dashboard_shell";
import ExecutiveKpiBar from "./milestones/day3_executive_kpi_bar";

export default function App() {
  return (
    <Day2DashboardShell>
      <ExecutiveKpiBar />
    </Day2DashboardShell>
  );
}

