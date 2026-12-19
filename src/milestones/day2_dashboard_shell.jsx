// src/milestones/day2_dashboard_shell.jsx
import React, { useState } from "react";

const NAV_ITEMS = [
  { id: "overview", label: "Executive Overview", badge: "LIVE" },
  { id: "scanner", label: "Live Threat Scanner", badge: "INT8" },
  { id: "guardrails", label: "Outbound Guardrails", badge: "ACTIVE" },
  { id: "audit", label: "Compliance & Audit", badge: "98%" },
  { id: "settings", label: "SOC Policy Thresholds", badge: null },
];

export default function Day2DashboardShell({ children }) {
  const [activeNav, setActiveNav] = useState("overview");
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);
  const [isScanning, setIsScanning] = useState(false);
  const [lastScanTime, setLastScanTime] = useState("Just now");
  const [exportStatus, setExportStatus] = useState(null);

  const handleTriggerScan = () => {
    setIsScanning(true);
    setTimeout(() => {
      setIsScanning(false);
      const now = new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit", second: "2-digit" });
      setLastScanTime(now);
    }, 900);
  };

  const handleExportPDF = () => {
    setExportStatus("CISO_Audit_Report_2026.pdf Ready");
    setTimeout(() => setExportStatus(null), 3500);
  };

  return (
    <div className="min-h-screen bg-obsidian-950 text-slate-100 flex flex-col md:flex-row">
      {/* Mobile Top Bar */}
      <div className="md:hidden flex items-center justify-between bg-obsidian-900 border-b border-obsidian-800 px-4 py-3">
        <span className="font-bold tracking-tight text-sentinel-cyan">GOVERNX • SOC</span>
        <button
          onClick={() => setMobileMenuOpen(!mobileMenuOpen)}
          className="px-3 py-1.5 rounded-lg bg-obsidian-800 text-xs font-mono text-slate-200"
        >
          {mobileMenuOpen ? "CLOSE ✕" : "MENU ☰"}
        </button>
      </div>

      {/* Executive Sidebar */}
      <aside
        className={`${
          mobileMenuOpen ? "block" : "hidden"
        } md:flex md:w-68 md:flex-col bg-obsidian-900 border-r border-obsidian-800 p-5 justify-between shrink-0`}
      >
        <div>
          <div className="hidden md:block pb-6 border-b border-obsidian-800">
            <span className="text-[11px] font-mono uppercase tracking-widest text-sentinel-cyan">
              GovernX • Day 2 Shell
            </span>
            <h1 className="text-xl font-bold mt-1 tracking-tight">API-Sentinel SOC</h1>
            <p className="text-xs text-slate-400 mt-1">Enterprise AI Governance</p>
          </div>

          <nav className="mt-6 space-y-1.5">
            {NAV_ITEMS.map((item) => {
              const isActive = activeNav === item.id;
              return (
                <button
                  key={item.id}
                  onClick={() => {
                    setActiveNav(item.id);
                    setMobileMenuOpen(false);
                  }}
                  className={`w-full flex items-center justify-between px-3.5 py-2.5 rounded-lg text-sm font-medium transition ${
                    isActive
                      ? "bg-sentinel-cyan/15 text-sentinel-cyan border border-sentinel-cyan/40"
                      : "text-slate-300 hover:bg-obsidian-800/70 hover:text-white"
                  }`}
                >
                  <span>{item.label}</span>
                  {item.badge && (
                    <span className="text-[10px] font-mono px-2 py-0.5 rounded bg-obsidian-950 border border-obsidian-800 text-slate-300">
                      {item.badge}
                    </span>
                  )}
                </button>
              );
            })}
          </nav>
        </div>

        {/* Sidebar Bottom Telemetry Card */}
        <div className="mt-8 pt-4 border-t border-obsidian-800">
          <div className="bg-obsidian-950 border border-obsidian-800 rounded-lg p-3.5">
            <div className="flex items-center justify-between text-xs font-mono">
              <span className="text-slate-400">ONNX ENGINE</span>
              <span className="text-status-safe">● ONLINE</span>
            </div>
            <p className="text-[11px] font-mono text-slate-400 mt-2">
              Model: INT8-v1.0 • P95: 9.8ms
            </p>
          </div>
        </div>
      </aside>

      {/* Main Content Area + Top CISO Summary Header */}
      <div className="flex-1 flex flex-col min-w-0">
        <header className="bg-obsidian-900/80 backdrop-blur border-b border-obsidian-800 px-6 py-4 flex flex-col lg:flex-row lg:items-center lg:justify-between gap-4">
          <div>
            <div className="flex items-center gap-2.5">
              <h2 className="text-lg font-bold capitalize">
                {NAV_ITEMS.find((n) => n.id === activeNav)?.label}
              </h2>
              <span className="px-2.5 py-0.5 rounded-full text-[11px] font-mono bg-status-safe/15 text-status-safe border border-status-safe/30">
                POSTURE: 98.0% CERTIFIED
              </span>
            </div>
            <p className="text-xs font-mono text-slate-400 mt-1">
              Last Sweep: {lastScanTime} • Active Policy: BALANCED (Block ≥ 0.75)
            </p>
          </div>

          {/* Action Controls: Scan Trigger & PDF Export */}
          <div className="flex flex-wrap items-center gap-3">
            {exportStatus && (
              <span className="text-xs font-mono text-status-safe bg-status-safe/10 border border-status-safe/30 px-3 py-1.5 rounded-lg">
                ✓ {exportStatus}
              </span>
            )}

            <button
              onClick={handleExportPDF}
              className="px-4 py-2 rounded-lg text-xs font-mono font-semibold bg-obsidian-800 hover:bg-slate-700 text-slate-100 border border-slate-700 transition cursor-pointer"
            >
              📄 Export PDF Report
            </button>

            <button
              onClick={handleTriggerScan}
              disabled={isScanning}
              className="px-4 py-2 rounded-lg text-xs font-mono font-semibold bg-sentinel-cyan hover:bg-cyan-400 text-obsidian-950 transition cursor-pointer disabled:opacity-60"
            >
              {isScanning ? "⟳ Scanning Endpoints..." : "⚡ Trigger Live Scan"}
            </button>
          </div>
        </header>

        {/* Dynamic Dashboard Body */}
        <main className="flex-1 p-6 max-w-7xl w-full mx-auto">
          {children || (
            <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
              <div className="bg-obsidian-900 border border-obsidian-800 rounded-xl p-6">
                <p className="text-xs font-mono text-slate-400">ACTIVE NAVIGATION VIEW</p>
                <p className="text-xl font-bold mt-2 text-sentinel-cyan uppercase">{activeNav}</p>
                <p className="text-xs text-slate-400 mt-2">
                  Responsive CISO command shell ready for Day 3 KPI & telemetry cards.
                </p>
              </div>

              <div className="bg-obsidian-900 border border-obsidian-800 rounded-xl p-6">
                <p className="text-xs font-mono text-slate-400">THREATS BLOCKED (24H)</p>
                <p className="text-xl font-bold mt-2 text-status-block">1,428 Payloads</p>
                <p className="text-xs text-slate-400 mt-2">SQLi, Prompt Injection & Canary Leaks</p>
              </div>

              <div className="bg-obsidian-900 border border-obsidian-800 rounded-xl p-6">
                <p className="text-xs font-mono text-slate-400">MEDIAN PROXY LATENCY</p>
                <p className="text-xl font-bold mt-2 text-status-safe">4.2 ms</p>
                <p className="text-xs text-slate-400 mt-2">Strictly below 15.0 ms SLA ceiling</p>
              </div>
            </div>
          )}
        </main>
      </div>
    </div>
  );
}
