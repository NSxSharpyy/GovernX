// src/milestones/day5_pillar_detail_modal.jsx
import React, { useEffect } from "react";

const PILLAR_DRILLDOWN_DATA = {
  GV: {
    subcategories: [
      { code: "GV.OC-01", title: "Organizational AI Risk Appetite & Threshold Policy", status: "PASS", latency: "1.2ms" },
      { code: "GV.RM-03", title: "Dynamic SOC Lockdown Webhook Authorization", status: "PASS", latency: "2.1ms" },
      { code: "GV.SC-07", title: "Cryptographic SHA-256 & HMAC Model Artifact Locking", status: "PASS", latency: "0.8ms" },
    ],
    affectedAssets: [
      { name: "api-sentinel-policy-engine-prod", region: "ap-south-1 (Mumbai)", type: "Kubernetes Service" },
      { name: "governx-model-registry-vault", region: "ap-south-1 (Mumbai)", type: "Immutable Artifact Store" },
    ],
  },
  ID: {
    subcategories: [
      { code: "ID.AM-01", title: "Automated AI Model & API Route Inventory", status: "PASS", latency: "1.5ms" },
      { code: "ID.RA-05", title: "Adversarial Hard-Negative Threat Modeling", status: "PASS", latency: "3.4ms" },
      { code: "ID.IM-02", title: "Privacy-Safe SHA256 Telemetry Lineage Hashing", status: "PASS", latency: "0.9ms" },
    ],
    affectedAssets: [
      { name: "edge-gateway-api-cluster-01", region: "ap-south-1 (Mumbai)", type: "API Gateway" },
      { name: "siem-telemetry-collector-stream", region: "ap-south-1 (Mumbai)", type: "Event Pipeline" },
    ],
  },
  PR: {
    subcategories: [
      { code: "PR.DS-01", title: "Inbound INT8 Transformer Threat Classification", status: "PASS", latency: "6.4ms" },
      { code: "PR.AA-03", title: "Canonical De-Leetspeak & Obfuscation Hardening", status: "PASS", latency: "1.1ms" },
      { code: "PR.PS-04", title: "Non-Root Slim Container Runtime Isolation", status: "PASS", latency: "0.5ms" },
    ],
    affectedAssets: [
      { name: "threat-classifier-onnx-worker-pool", region: "ap-south-1 (Mumbai)", type: "ECS Fargate Cluster" },
      { name: "edge-waf-proxy-interceptor", region: "ap-south-1 (Mumbai)", type: "Reverse Proxy" },
    ],
  },
  DE: {
    subcategories: [
      { code: "DE.CM-06", title: "Real-Time Outbound Toxicity & Harm Guardrail", status: "PASS", latency: "4.8ms" },
      { code: "DE.AE-02", title: "Canary Token & Cosine Semantic Leak Detection", status: "PASS", latency: "2.3ms" },
      { code: "DE.CM-09", title: "Sub-15ms P95 Tail Latency SLA Telemetry", status: "PASS", latency: "0.4ms" },
    ],
    affectedAssets: [
      { name: "outbound-guardrail-scanner-v1", region: "ap-south-1 (Mumbai)", type: "Sidecar Container" },
      { name: "llm-inference-egress-filter", region: "ap-south-1 (Mumbai)", type: "Egress Proxy" },
    ],
  },
  RS: {
    subcategories: [
      { code: "RS.MA-01", title: "Automated HTTP 403 Edge Payload Quarantine", status: "PASS", latency: "0.7ms" },
      { code: "RS.MI-02", title: "FastText Subword N-Gram Circuit-Breaker Failover", status: "PASS", latency: "0.9ms" },
      { code: "RS.CO-03", title: "Automated CISO SIEM Webhook Escalation", status: "FAIL", latency: "18.2ms" },
    ],
    affectedAssets: [
      { name: "fasttext-fallback-router-node", region: "ap-south-1 (Mumbai)", type: "Failover Microservice" },
      { name: "soc-alert-dispatcher-webhook", region: "ap-south-1 (Mumbai)", type: "Notification Queue" },
    ],
  },
  RC: {
    subcategories: [
      { code: "RC.RP-01", title: "Adaptive CPU Throttling Deadline Guard Recovery", status: "PASS", latency: "1.4ms" },
      { code: "RC.RP-04", title: "Pre-Warmed Cold-Boot Readiness Probe (/readyz)", status: "PASS", latency: "3.1ms" },
      { code: "RC.CO-02", title: "Multi-Region Replica Failback Synchronization", status: "FAIL", latency: "24.0ms" },
    ],
    affectedAssets: [
      { name: "onnx-autoscale-pod-group-ap1", region: "ap-south-1 (Mumbai)", type: "Kubernetes Deployment" },
      { name: "dr-standby-replica-ap2", region: "ap-south-2 (Hyderabad)", type: "Standby Cluster" },
    ],
  },
};

export default function PillarDetailModal({ pillar, onClose }) {
  useEffect(() => {
    const handleKeyDown = (e) => {
      if (e.key === "Escape") onClose();
    };
    window.addEventListener("keydown", handleKeyDown);
    return () => window.removeEventListener("keydown", handleKeyDown);
  }, [onClose]);

  if (!pillar) return null;

  const details = PILLAR_DRILLDOWN_DATA[pillar.id] || { subcategories: [], affectedAssets: [] };
  const passCount = details.subcategories.filter((s) => s.status === "PASS").length;
  const failCount = details.subcategories.filter((s) => s.status === "FAIL").length;

  return (
    <div
      className="fixed inset-0 z-50 flex justify-end bg-black/70 backdrop-blur-xs"
      onClick={onClose}
      role="dialog"
      aria-modal="true"
      aria-labelledby="drawer-pillar-title"
    >
      {/* Slide-Over Drawer Panel */}
      <div
        className="w-full max-w-xl bg-obsidian-900 border-l border-obsidian-800 h-full overflow-y-auto p-6 flex flex-col justify-between shadow-2xl"
        onClick={(e) => e.stopPropagation()}
      >
        <div>
          {/* Drawer Header */}
          <div className="flex items-start justify-between border-b border-obsidian-800 pb-5">
            <div>
              <div className="flex items-center gap-2">
                <span className="px-2.5 py-0.5 rounded text-xs font-mono font-bold bg-sentinel-cyan/15 text-sentinel-cyan border border-sentinel-cyan/40">
                  NIST CSF 2.0 • {pillar.id}
                </span>
                <span className="text-xs font-mono text-slate-400">{pillar.tier}</span>
              </div>
              <h2 id="drawer-pillar-title" className="text-xl font-bold text-white mt-2">
                {pillar.name} Pillar — Control Drill-Down
              </h2>
              <p className="text-xs text-slate-400 mt-1">{pillar.description}</p>
            </div>

            <button
              type="button"
              onClick={onClose}
              className="px-3 py-1.5 rounded-lg bg-obsidian-800 hover:bg-slate-700 text-xs font-mono text-slate-200 cursor-pointer"
            >
              ESC ✕
            </button>
          </div>

          {/* Summary Strip */}
          <div className="grid grid-cols-3 gap-3 my-5">
            <div className="bg-obsidian-950 border border-obsidian-800 rounded-lg p-3">
              <p className="text-[10px] font-mono text-slate-400">COMPLIANCE</p>
              <p className="text-lg font-bold font-mono text-sentinel-cyan mt-0.5">{pillar.score}%</p>
            </div>
            <div className="bg-obsidian-950 border border-obsidian-800 rounded-lg p-3">
              <p className="text-[10px] font-mono text-slate-400">PASSED CHECKS</p>
              <p className="text-lg font-bold font-mono text-status-safe mt-0.5">{passCount} PASS</p>
            </div>
            <div className="bg-obsidian-950 border border-obsidian-800 rounded-lg p-3">
              <p className="text-[10px] font-mono text-slate-400">CONTROL GAPS</p>
              <p className={`text-lg font-bold font-mono mt-0.5 ${failCount > 0 ? "text-status-block" : "text-slate-300"}`}>
                {failCount} FAIL
              </p>
            </div>
          </div>

          {/* Section 1: NIST Subcategories Pass/Fail */}
          <div className="mt-6">
            <h3 className="text-xs font-mono uppercase tracking-wider text-slate-400 mb-3">
              NIST Subcategory Controls ({details.subcategories.length})
            </h3>
            <div className="space-y-2.5">
              {details.subcategories.map((sub) => {
                const isPass = sub.status === "PASS";
                return (
                  <div
                    key={sub.code}
                    className="bg-obsidian-950 border border-obsidian-800 rounded-lg p-3.5 flex items-center justify-between gap-3"
                  >
                    <div>
                      <div className="flex items-center gap-2">
                        <span className="text-xs font-mono font-bold text-sentinel-cyan">
                          {sub.code}
                        </span>
                        <span className="text-[11px] font-mono text-slate-500">
                          • Eval: {sub.latency}
                        </span>
                      </div>
                      <p className="text-xs text-slate-200 mt-1">{sub.title}</p>
                    </div>

                    <span
                      className={`shrink-0 px-2.5 py-1 rounded text-[11px] font-mono font-bold border ${
                        isPass
                          ? "bg-status-safe/15 text-status-safe border-status-safe/30"
                          : "bg-status-block/15 text-status-block border-status-block/30"
                      }`}
                    >
                      {sub.status}
                    </span>
                  </div>
                );
              })}
            </div>
          </div>

          {/* Section 2: Affected Cloud Assets */}
          <div className="mt-6">
            <h3 className="text-xs font-mono uppercase tracking-wider text-slate-400 mb-3">
              Affected Cloud Assets ({details.affectedAssets.length})
            </h3>
            <div className="space-y-2.5">
              {details.affectedAssets.map((asset) => (
                <div
                  key={asset.name}
                  className="bg-obsidian-950 border border-obsidian-800 rounded-lg p-3.5 flex items-center justify-between"
                >
                  <div>
                    <p className="text-xs font-mono font-semibold text-white">{asset.name}</p>
                    <p className="text-[11px] text-slate-400 mt-0.5">{asset.region}</p>
                  </div>
                  <span className="px-2.5 py-0.5 rounded text-[11px] font-mono bg-obsidian-900 border border-obsidian-800 text-slate-300">
                    {asset.type}
                  </span>
                </div>
              ))}
            </div>
          </div>
        </div>

        {/* Drawer Footer */}
        <div className="mt-8 pt-4 border-t border-obsidian-800 flex items-center justify-between">
          <span className="text-[11px] font-mono text-slate-400">
            Mapped Engine: {pillar.mappedModule}
          </span>
          <button
            type="button"
            onClick={onClose}
            className="px-4 py-2 rounded-lg text-xs font-mono font-semibold bg-sentinel-cyan text-obsidian-950 hover:bg-cyan-400 transition cursor-pointer"
          >
            Done
          </button>
        </div>
      </div>
    </div>
  );
}
