import {
  PieChart,
  Pie,
  Cell,
  ResponsiveContainer,
  Tooltip,
} from "recharts";

const maturityScore = 68;

const tierData = [
  { name: "Current Maturity", value: maturityScore },
  { name: "Remaining", value: 100 - maturityScore },
];

const COLORS = ["#2563eb", "#e5e7eb"];

const getTier = (score) => {
  if (score >= 76) return "Tier 4 - Adaptive";
  if (score >= 51) return "Tier 3 - Repeatable";
  if (score >= 26) return "Tier 2 - Risk Informed";
  return "Tier 1 - Partial";
};

export default function TierGaugeChart() {
  return (
    <div style={{ width: "100%", height: 350 }}>
      <h2>GovernX Aggregate Maturity</h2>

      <ResponsiveContainer width="100%" height="85%">
        <PieChart>
          <Pie
            data={tierData}
            dataKey="value"
            startAngle={180}
            endAngle={0}
            innerRadius="65%"
            outerRadius="90%"
            paddingAngle={2}
            stroke="none"
          >
            {tierData.map((entry, index) => (
              <Cell key={entry.name} fill={COLORS[index]} />
            ))}
          </Pie>

          <Tooltip formatter={(value) => `${value}%`} />
        </PieChart>
      </ResponsiveContainer>

      <div style={{ textAlign: "center", marginTop: "-90px" }}>
        <h1>{maturityScore}%</h1>
        <p>{getTier(maturityScore)}</p>
      </div>

      <p style={{ textAlign: "center", fontSize: "12px" }}>
        Illustrative mock score — not actual compliance data.
      </p>
    </div>
  );
}

