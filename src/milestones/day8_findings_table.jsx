// src/milestones/day8_findings_table.jsx
import React, { useMemo, useState } from "react";

export const DEFAULT_AWS_FINDINGS = [
  {
    id: "FND-801",
    awsCheckId: "IAM.6",
    title: "Hardware MFA should be enabled for the root user account",
    resource: "arn:aws:iam::849201948210:root",
    region: "global",
    severity: "CRITICAL",
    nistId: "PR.AA-03",
    pillar: "PR",
    status: "OPEN",
    detectedAt: "14 mins ago",
  },
  {
    id: "FND-802",
    awsCheckId: "S3.8",
    title: "S3 Block Public Access setting should be enabled at bucket level",
    resource: "arn:aws:s3:::governx-model-training-staging",
    region: "ap-south-1",
    severity: "HIGH",
    nistId: "PR.DS-01",
    pillar: "PR",
    status: "OPEN",
    detectedAt: "42 mins ago",
  },
  {
    id: "FND-803",
    awsCheckId: "GUARDDUTY.1",
    title: "GuardDuty SIEM webhook escalation target missing retry dead-letter queue",
    resource: "arn:aws:events:ap-south-1:849201948210:rule/soc-alert-dispatch",
    region: "ap-south-1",
    severity: "MEDIUM",
    nistId: "RS.CO-03",
    pillar: "RS",
    status: "OPEN",
    detectedAt: "2 hrs ago",
  },
  {
    id: "FND-804",
    awsCheckId: "RDS.13",
    title: "Multi-region automated backup replication lag exceeds 15-minute RPO",
    resource: "arn:aws:rds:ap-south-2:849201948210:db:dr-standby-audit-db",
    region: "ap-south-2",
    severity: "MEDIUM",
    nistId: "RC.CO-02",
    pillar: "RC",
    status: "OPEN",
    detectedAt: "3 hrs ago",
  },
  {
    id: "FND-805",
    awsCheckId: "KMS.4",
    title: "AWS KMS key rotation should be enabled for telemetry archive keys",
    resource: "arn:aws:kms:ap-south-1:849201948210:key/91f4a2b8-77c1",
    region: "ap-south-1",
    severity: "HIGH",
    nistId: "GV.SC-07",
    pillar: "GV",
    status: "OPEN",
    detectedAt: "5 hrs ago",
  },
  {
    id: "FND-806",
    awsCheckId: "CLOUDTRAIL.5",
    title: "CloudTrail log file validation should be enabled on secondary trail",
    resource: "arn:aws:cloudtrail:ap-south-1:849201948210:trail/api-sentinel-audit",
    region: "ap-south-1",
    severity: "LOW",
    nistId: "DE.CM-06",
    pillar: "DE",
    status: "OPEN",
    detectedAt: "1 day ago",
  },
];

const SEVERITY_OPTIONS = ["ALL", "CRITICAL", "HIGH", "MEDIUM", "LOW"];

export default function FindingsTable({ initialFindings = DEFAULT_AWS_FINDINGS }) {
  const [findings, setFindings] = useState(initialFindings);
  const [searchQuery, setSearchQuery] = useState("");
  const [selectedSeverity, setSelectedSeverity] = useState("ALL");
  const [selectedPillar, setSelectedPillar] = useState("ALL");

  const filteredFindings = useMemo(() => {
    const q = searchQuery.trim().toLowerCase();
    return findings.filter((item) => {
      const matchesSeverity = selectedSeverity === "ALL" || item.severity === selectedSeverity;
      const matchesPillar = selectedPillar === "ALL" || item.pillar === selectedPillar;
      const matchesQuery =
        !q ||
        item.awsCheckId.toLowerCase().includes(q) ||
        item.title.toLowerCase().includes(q) ||
        item.resource.toLowerCase().includes(q) ||
        item.nistId.toLowerCase().includes(q);
      return matchesSeverity && matchesPillar && matchesQuery;
    });
  }, [findings, searchQuery, selectedSeverity, selectedPillar]);

  const handleToggleQueue = (id) => {
    setFindings((prev) =>
      prev.map((row) =>
        row.id === id
          ? { ...row, status: row.status === "OPEN" ? "REMEDIATION_QUEUED" : "OPEN" }
          : row
      )
    );
  };

  const getSeverityBadge = (severity) => {
    switch (severity) {
      case "CRITICAL":
        return "bg-status-block/20 text-status-block border-status-block/40";
      case "HIGH":
        return "bg-orange-500/15 text-orange-400 border-orange-500/30";
      case "MEDIUM":
        return "bg-status-warn/15 text-status-warn border-status-warn/30";
      default:
        return "bg-sentinel-cyan/15 text-sentinel-cyan border-sentinel-cyan/30";
    }
  };

  return (
    <section aria-label="Technical Findings and Control Gaps Table" className="mb-8">
      {/* Section Header */}
      <div className="flex flex-col md:flex-row md:items-center md:justify-between gap-3 mb-4">
        <div>
          <span className="text-[11px] font-mono uppercase tracking-widest text-sentinel-cyan">
            Day 8 • AWS Security Hub &amp; NIST CSF 2.0 Gap Ledger
          </span>
          <h3 className="text-base font-bold text-white mt-0.5">
            Technical Findings &amp; Failed AWS Checks ({filteredFindings.length} of {findings.length})
          </h3>
        </div>

        {/* Severity Filter Pills */}
        <div className="flex flex-wrap items-center gap-1.5">
          {SEVERITY_OPTIONS.map((sev) => {
            const active = selectedSeverity === sev;
            return (
              <button
                key={sev}
                type="button"
                onClick={() => setSelectedSeverity(sev)}
                className={`px-2.5 py-1 rounded-lg text-[11px] font-mono font-semibold border transition cursor-pointer ${
                  active
                    ? "bg-sentinel-cyan text-obsidian-950 border-sentinel-cyan"
                    : "bg-obsidian-900 text-slate-300 border-obsidian-800 hover:border-slate-600"
                }`}
              >
                {sev}
              </button>
            );
          })}
        </div>
      </div>

      {/* Search & Pillar Filter Controls */}
      <div className="bg-obsidian-900 border border-obsidian-800 rounded-t-xl p-4 flex flex-col sm:flex-row gap-3">
        <div className="flex-1 relative">
          <input
            type="text"
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
            placeholder="Search by AWS Check ID (IAM.6, S3.8), NIST ID (PR.AA-03), or ARN..."
            className="w-full bg-obsidian-950 border border-obsidian-800 focus:border-sentinel-cyan rounded-lg px-3.5 py-2 text-xs font-mono text-slate-100 placeholder-slate-500 outline-none"
          />
          {searchQuery && (
            <button
              type="button"
              onClick={() => setSearchQuery("")}
              className="absolute right-2.5 top-2 text-xs font-mono text-slate-400 hover:text-white cursor-pointer"
            >
              ✕
            </button>
          )}
        </div>

        <select
          value={selectedPillar}
          onChange={(e) => setSelectedPillar(e.target.value)}
          aria-label="Filter by NIST Pillar"
          className="bg-obsidian-950 border border-obsidian-800 focus:border-sentinel-cyan rounded-lg px-3 py-2 text-xs font-mono text-slate-200 outline-none cursor-pointer"
        >
          <option value="ALL">All NIST Pillars (6)</option>
          <option value="GV">GV • Govern</option>
          <option value="ID">ID • Identify</option>
          <option value="PR">PR • Protect</option>
          <option value="DE">DE • Detect</option>
          <option value="RS">RS • Respond</option>
          <option value="RC">RC • Recover</option>
        </select>
      </div>

      {/* Responsive Findings Data Table */}
      <div className="bg-obsidian-900 border-x border-b border-obsidian-800 rounded-b-xl overflow-x-auto">
        {filteredFindings.length === 0 ? (
          <div className="p-8 text-center">
            <p className="text-sm font-semibold text-slate-200">No matching failed AWS checks found</p>
            <p className="text-xs font-mono text-slate-400 mt-1">
              Try clearing your search filter or switching severity back to ALL.
            </p>
          </div>
        ) : (
          <table className="w-full text-left border-collapse">
            <thead>
              <tr className="border-b border-obsidian-800 bg-obsidian-950/60 text-[11px] font-mono uppercase text-slate-400">
                <th className="py-3 px-4">AWS Check</th>
                <th className="py-3 px-4">Severity</th>
                <th className="py-3 px-4">NIST ID</th>
                <th className="py-3 px-4">Failed Control &amp; Affected Resource</th>
                <th className="py-3 px-4 text-right">Remediation</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-obsidian-800 text-xs">
              {filteredFindings.map((row) => {
                const isQueued = row.status === "REMEDIATION_QUEUED";
                return (
                  <tr key={row.id} className="hover:bg-obsidian-950/50 transition">
                    <td className="py-3.5 px-4 font-mono font-bold text-white whitespace-nowrap">
                      {row.awsCheckId}
                      <span className="block text-[10px] font-normal text-slate-500">{row.region}</span>
                    </td>

                    <td className="py-3.5 px-4 whitespace-nowrap">
                      <span
                        className={`px-2 py-0.5 rounded text-[10px] font-mono font-bold border ${getSeverityBadge(
                          row.severity
                        )}`}
                      >
                        {row.severity}
                      </span>
                    </td>

                    <td className="py-3.5 px-4 font-mono whitespace-nowrap">
                      <span className="px-2 py-0.5 rounded bg-obsidian-950 border border-obsidian-800 text-sentinel-cyan">
                        {row.nistId}
                      </span>
                    </td>

                    <td className="py-3.5 px-4">
                      <p className="font-medium text-slate-100">{row.title}</p>
                      <p className="text-[11px] font-mono text-slate-400 mt-0.5 break-all">
                        {row.resource}
                      </p>
                    </td>

                    <td className="py-3.5 px-4 text-right whitespace-nowrap">
                      <button
                        type="button"
                        onClick={() => handleToggleQueue(row.id)}
                        className={`px-3 py-1.5 rounded-lg text-[11px] font-mono font-semibold border transition cursor-pointer ${
                          isQueued
                            ? "bg-status-safe/15 text-status-safe border-status-safe/30"
                            : "bg-obsidian-800 hover:bg-slate-700 text-slate-200 border-slate-700"
                        }`}
                      >
                        {isQueued ? "✓ Queued" : "Queue Fix"}
                      </button>
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        )}
      </div>
    </section>
  );
}
