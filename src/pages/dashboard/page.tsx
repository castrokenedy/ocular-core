import StatCards from "./components/StatCards";
import ChartsSection from "./components/ChartsSection";
import WorkQueueSection from "./components/WorkQueueSection";
import ActivityAndDevices from "./components/ActivityAndDevices";

export default function Dashboard() {
  return (
    <div className="mx-auto max-w-[1400px]">
      {/* Page header */}
      <div className="mb-6 flex flex-col gap-3 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <nav className="mb-1 flex items-center gap-1 text-xs text-foreground-400">
            <span>Clínico</span>
            <i className="ri-arrow-right-s-line" />
            <span className="text-foreground-600">Painel</span>
          </nav>
          <h1 className="text-2xl font-bold text-foreground-950">Painel Clínico</h1>
          <p className="mt-1 text-sm text-foreground-500">
            Visão geral operacional do Retina Institute · São Paulo
          </p>
        </div>
        <div className="flex items-center gap-2">
          <button className="whitespace-nowrap rounded-md border border-background-200 bg-background-50 px-4 py-2 text-sm font-medium text-foreground-600 hover:bg-background-100">
            <i className="ri-calendar-line mr-2" /> Hoje
          </button>
          <button className="whitespace-nowrap rounded-md bg-primary-500 px-4 py-2 text-sm font-semibold text-background-50 hover:bg-primary-600">
            <i className="ri-add-line mr-1.5" /> Novo Exame
          </button>
        </div>
      </div>

      <div className="space-y-4">
        <StatCards />
        <ChartsSection />
        <WorkQueueSection />
        <ActivityAndDevices />
      </div>
    </div>
  );
}