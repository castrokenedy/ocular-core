import { useState } from "react";
import PageHeader from "@/components/feature/PageHeader";
import ConnectorsPanel from "./components/ConnectorsPanel";
import IngestionPanel from "./components/IngestionPanel";
import JobsPanel from "./components/JobsPanel";
import EventLogPanel from "./components/EventLogPanel";
import SimulatorPanel from "./components/SimulatorPanel";

const tabs = [
  { key: "connectors", label: "Conectores", icon: "ri-router-line" },
  { key: "simulator", label: "Simulador", icon: "ri-terminal-box-line" },
  { key: "ingestion", label: "Ingestão", icon: "ri-download-cloud-2-line" },
  { key: "jobs", label: "Processamento", icon: "ri-stack-line" },
  { key: "events", label: "Event Log", icon: "ri-list-check-2" },
] as const;

type TabKey = (typeof tabs)[number]["key"];

export default function Connectors() {
  const [tab, setTab] = useState<TabKey>("connectors");

  return (
    <div className="mx-auto max-w-[1400px]">
      <PageHeader
        crumbs={[{ label: "Integração" }, { label: "Conectores & Gateway" }]}
        title="Conectores & Gateway"
        subtitle="Agentes de ingestão, pipeline assíncrono e observabilidade"
      />

      <div className="mb-5 inline-flex flex-wrap items-center rounded-full border border-background-200 bg-background-100 px-1 py-1">
        {tabs.map((t) => (
          <button
            key={t.key}
            type="button"
            onClick={() => setTab(t.key)}
            className={`whitespace-nowrap rounded-full px-4 py-1.5 text-sm font-semibold transition-colors ${
              tab === t.key
                ? "bg-background-50 text-foreground-900"
                : "text-foreground-500 hover:text-foreground-800"
            }`}
          >
            <i className={`${t.icon} mr-1.5`} />
            {t.label}
          </button>
        ))}
      </div>

      {tab === "connectors" && <ConnectorsPanel onOpenSimulator={() => setTab("simulator")} />}
      {tab === "simulator" && <SimulatorPanel />}
      {tab === "ingestion" && <IngestionPanel onOpenSimulator={() => setTab("simulator")} />}
      {tab === "jobs" && <JobsPanel />}
      {tab === "events" && <EventLogPanel />}
    </div>
  );
}