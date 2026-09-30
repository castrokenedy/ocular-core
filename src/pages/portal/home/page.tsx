import { Link } from "react-router-dom";
import Card from "@/components/base/Card";
import Badge from "@/components/base/Badge";
import {
  portalPatient,
  portalAppointments,
  portalExams,
  portalReports,
  portalNotifications,
} from "@/mocks/patientPortal";

export default function PortalHome() {
  const firstName = portalPatient.name.split(" ")[0];

  return (
    <div className="space-y-6">
      {/* Saudação */}
      <div className="rounded-2xl border border-background-200 bg-gradient-to-br from-primary-50/80 via-background-50 to-accent-50/50 p-6 md:p-8">
        <h1 className="font-heading text-2xl font-bold text-foreground-950">
          Olá, {firstName} 👋
        </h1>
        <p className="mt-1 text-sm text-foreground-500">
          Aqui você acompanha seus exames, laudos e agendamentos em um só lugar.
        </p>
      </div>

      <div className="grid grid-cols-1 gap-5 lg:grid-cols-3">
        {/* Coluna principal */}
        <div className="space-y-5 lg:col-span-2">
          {/* Próximos agendamentos */}
          <Card>
            <div className="border-b border-background-200 px-5 py-4">
              <h2 className="text-sm font-semibold text-foreground-950">Próximos agendamentos</h2>
            </div>
            {portalAppointments.length === 0 ? (
              <p className="px-5 py-6 text-sm text-foreground-500">Você não tem consultas agendadas no momento.</p>
            ) : (
              <ul className="divide-y divide-background-100">
                {portalAppointments.map((a) => (
                  <li key={a.id} className="flex items-center gap-4 px-5 py-4">
                    <span className="flex h-11 w-11 shrink-0 items-center justify-center rounded-xl bg-primary-100 text-primary-700">
                      <i className="ri-calendar-line text-xl" />
                    </span>
                    <div className="min-w-0 flex-1">
                      <p className="text-sm font-semibold text-foreground-900">{a.title}</p>
                      <p className="text-xs text-foreground-500">{a.location}</p>
                    </div>
                    <div className="text-right">
                      <p className="text-sm font-semibold text-foreground-900">{a.date}</p>
                      <p className="text-xs text-foreground-500">{a.time}</p>
                    </div>
                  </li>
                ))}
              </ul>
            )}
          </Card>

          {/* Exames recentes */}
          <Card>
            <div className="flex items-center justify-between border-b border-background-200 px-5 py-4">
              <h2 className="text-sm font-semibold text-foreground-950">Exames recentes</h2>
              <Link to="/portal/exams" className="text-xs font-semibold text-primary-600 hover:text-primary-700">
                Ver todos <i className="ri-arrow-right-line" />
              </Link>
            </div>
            <ul className="divide-y divide-background-100">
              {portalExams.slice(0, 3).map((e) => (
                <li key={e.id} className="flex items-center gap-4 px-5 py-3.5">
                  <span className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-background-100 text-foreground-500">
                    <i className="ri-scan-2-line text-lg" />
                  </span>
                  <div className="min-w-0 flex-1">
                    <p className="truncate text-sm font-medium text-foreground-900">{e.type}</p>
                    <p className="text-xs text-foreground-500">{e.date} · {e.eye}</p>
                  </div>
                  <Badge tone={e.status === "Concluído" ? "success" : "warning"}>{e.status}</Badge>
                </li>
              ))}
            </ul>
          </Card>
        </div>

        {/* Coluna lateral */}
        <div className="space-y-5">
          {/* Notificações */}
          <Card>
            <div className="border-b border-background-200 px-5 py-4">
              <h2 className="text-sm font-semibold text-foreground-950">Notificações</h2>
            </div>
            <ul className="divide-y divide-background-100">
              {portalNotifications.map((n) => (
                <li key={n.id} className="flex items-start gap-3 px-5 py-3.5">
                  <span className={`mt-0.5 flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-background-100 ${n.tone}`}>
                    <i className={`${n.icon} text-base`} />
                  </span>
                  <div className="min-w-0">
                    <p className="text-sm font-medium text-foreground-800">{n.title}</p>
                    <p className="text-xs text-foreground-500">{n.desc}</p>
                    <p className="mt-0.5 text-[11px] text-foreground-400">{n.time}</p>
                  </div>
                </li>
              ))}
            </ul>
          </Card>

          {/* Laudos disponíveis */}
          <Card>
            <div className="flex items-center justify-between border-b border-background-200 px-5 py-4">
              <h2 className="text-sm font-semibold text-foreground-950">Laudos disponíveis</h2>
              <Link to="/portal/reports" className="text-xs font-semibold text-primary-600 hover:text-primary-700">
                Ver todos <i className="ri-arrow-right-line" />
              </Link>
            </div>
            <ul className="divide-y divide-background-100">
              {portalReports.slice(0, 3).map((r) => (
                <li key={r.id} className="flex items-center gap-3 px-5 py-3.5">
                  <span className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-accent-100 text-accent-700">
                    <i className="ri-file-text-line text-lg" />
                  </span>
                  <div className="min-w-0 flex-1">
                    <p className="truncate text-sm font-medium text-foreground-900">{r.exam}</p>
                    <p className="text-xs text-foreground-500">{r.date}</p>
                  </div>
                  <Badge tone="success">Disponível</Badge>
                </li>
              ))}
            </ul>
          </Card>
        </div>
      </div>
    </div>
  );
}