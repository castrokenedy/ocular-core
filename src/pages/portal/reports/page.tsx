import { useState } from "react";
import Card from "@/components/base/Card";
import Badge from "@/components/base/Badge";
import { portalReports } from "@/mocks/patientPortal";

export default function PortalReports() {
  const [downloaded, setDownloaded] = useState<string | null>(null);

  function downloadPdf(id: string) {
    setDownloaded(id);
    setTimeout(() => setDownloaded(null), 2000);
  }

  return (
    <div className="space-y-5">
      <div>
        <h1 className="font-heading text-2xl font-bold text-foreground-950">Meus Laudos</h1>
        <p className="mt-1 text-sm text-foreground-500">Laudos assinados e liberados para você.</p>
      </div>

      <div className="space-y-4">
        {portalReports.map((r) => (
          <Card key={r.id}>
            <div className="flex flex-col gap-4 p-5 sm:flex-row sm:items-start sm:justify-between">
              <div className="flex items-start gap-3">
                <span className="flex h-11 w-11 shrink-0 items-center justify-center rounded-xl bg-accent-100 text-accent-700">
                  <i className="ri-file-text-line text-xl" />
                </span>
                <div className="min-w-0">
                  <div className="flex flex-wrap items-center gap-2">
                    <p className="text-sm font-semibold text-foreground-900">{r.exam}</p>
                    <Badge tone="success">Disponível</Badge>
                  </div>
                  <p className="mt-0.5 text-xs text-foreground-500">
                    {r.date} · Médico responsável: {r.physician}
                  </p>
                  <p className="mt-2 text-sm leading-relaxed text-foreground-700">{r.summary}</p>
                </div>
              </div>
              <button
                type="button"
                onClick={() => downloadPdf(r.id)}
                className="flex shrink-0 items-center justify-center gap-1.5 whitespace-nowrap rounded-md border border-background-200 bg-background-50 px-4 py-2 text-sm font-medium text-foreground-700 hover:bg-background-100"
              >
                {downloaded === r.id ? (
                  <>
                    <i className="ri-check-line text-emerald-600" /> Baixado
                  </>
                ) : (
                  <>
                    <i className="ri-download-2-line" /> Baixar PDF
                  </>
                )}
              </button>
            </div>
          </Card>
        ))}
      </div>
    </div>
  );
}