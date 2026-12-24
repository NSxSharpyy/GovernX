import MaturityRadarChart from "./MaturityRadarChart";

export default function App() {
  return (
    <main style={{ padding: "24px", fontFamily: "Arial, sans-serif" }}>
      <h1>GovernX Dashboard</h1>
      <p>Automated NIST CSF 2.0 Compliance Engine</p>

      <section style={{ marginTop: "30px" }}>
        <MaturityRadarChart />
      </section>
    </main>
  );
}


