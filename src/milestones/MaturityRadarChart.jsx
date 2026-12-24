import {
  RadarChart,
  PolarGrid,
  PolarAngleAxis,
  PolarRadiusAxis,
  Radar,
  Legend,
  Tooltip,
  ResponsiveContainer,
} from "recharts";

const maturityData = [
  { pillar: "Govern", current: 2, target: 4 },
  { pillar: "Identify", current: 2, target: 3 },
  { pillar: "Protect", current: 3, target: 4 },
  { pillar: "Detect", current: 1, target: 3 },
  { pillar: "Respond", current: 2, target: 4 },
  { pillar: "Recover", current: 2, target: 3 },
];

export default function MaturityRadarChart() {
  return (
    <div style={{ width: "100%", height: 450 }}>
      <h2>NIST CSF 2.0 - Maturity Radar</h2>

      <p>
        Current Maturity Tier vs Target Profile Tier
      </p>

      <ResponsiveContainer width="100%" height="85%">
        <RadarChart data={maturityData}>
          <PolarGrid />

          <PolarAngleAxis dataKey="pillar" />

          <PolarRadiusAxis
            angle={30}
            domain={[0, 4]}
            ticks={[1, 2, 3, 4]}
          />

          <Tooltip
            formatter={(value) => [
              `Tier ${value}`,
              "Maturity",
            ]}
          />

          <Legend />

          <Radar
            name="Current Maturity"
            dataKey="current"
            stroke="#2563eb"
            fill="#2563eb"
            fillOpacity={0.35}
          />

          <Radar
            name="Target Profile"
            dataKey="target"
            stroke="#16a34a"
            fill="#16a34a"
            fillOpacity={0.2}
          />
        </RadarChart>
      </ResponsiveContainer>

      <small>
        Illustrative mock data — not actual compliance scores.
      </small>
    </div>
  );
}

