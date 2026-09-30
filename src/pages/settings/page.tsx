import { useState } from "react";
import PageHeader from "@/components/feature/PageHeader";
import Card from "@/components/base/Card";
import Badge from "@/components/base/Badge";

type Tab = "general" | "profile" | "users" | "roles" | "audit" | "security" | "devices" | "integrations" | "notifications";

const auditLog = [
  { actor: "Dra. Laura Costa", action: "Assinou o laudo R-1039", target: "Carlos Ferreira", time: "há 3 h", tone: "success" as const },
  { actor: "Ocular AI", action: "Concluiu a análise", target: "EX-5012", time: "há 4 h", tone: "accent" as const },
  { actor: "Dr. Rafael Nunes", action: "Atualizou o laudo R-1040", target: "João Silva", time: "há 5 h", tone: "secondary" as const },
  { actor: "Sistema", action: "Equipamento conectado", target: "TOPCON DRI-Triton", time: "há 6 h", tone: "secondary" as const },
  { actor: "Dra. Laura Costa", action: "Exportou estudo DICOM", target: "EX-5010", time: "Ontem", tone: "secondary" as const },
];

const roles = [
  { name: "Administrador", permissions: "Acesso total ao sistema, gestão de usuários e organizações", count: 1 },
  { name: "Médico", permissions: "Laudar exames, acessar pacientes, usar AI e RetiSync", count: 2 },
  { name: "Técnico", permissions: "Capturar exames, gerenciar fila de trabalho, importar estudos", count: 1 },
  { name: "Parceiro Externo", permissions: "Visualizar laudos e exames dos próprios pacientes", count: 0 },
];

const securitySettings = [
  { label: "Autenticação de dois fatores (2FA)", value: true, description: "Exigir código SMS ou app autenticador no login" },
  { label: "Tempo de sessão", value: "30 minutos", description: "Desconectar automaticamente após inatividade" },
  { label: "Bloqueio de IP estrangeiro", value: false, description: "Bloquear acessos de fora do Brasil" },
  { label: "Criptografia de dados em repouso", value: true, description: "Criptografar imagens DICOM e laudos no storage" },
  { label: "Histórico de acesso por dispositivo", value: true, description: "Registrar IP e dispositivo de cada login" },
];

export default function Settings() {
  const [tab, setTab] = useState<Tab>("general");

  const tabs: { key: Tab; label: string; icon: string }[] = [
    { key: "general", label: "Geral", icon: "ri-settings-3-line" },
    { key: "profile", label: "Perfil", icon: "ri-user-line" },
    { key: "users", label: "Usuários e Acessos", icon: "ri-group-line" },
    { key: "roles", label: "Funções", icon: "ri-shield-user-line" },
    { key: "audit", label: "Registro de Auditoria", icon: "ri-history-line" },
    { key: "security", label: "Segurança", icon: "ri-shield-check-line" },
    { key: "devices", label: "Equipamentos", icon: "ri-server-line" },
    { key: "integrations", label: "Integrações", icon: "ri-plug-line" },
    { key: "notifications", label: "Notificações", icon: "ri-notification-3-line" },
  ];

  return (
    <div className="mx-auto max-w-[1200px]">
      <PageHeader
        crumbs={[{ label: "Administração" }, { label: "Configurações" }]}
        title="Configurações"
        subtitle="Configure as preferências do espaço de trabalho"
      />

      <div className="flex flex-col gap-5 lg:flex-row">
        <nav className="flex shrink-0 flex-row gap-1 overflow-x-auto lg:w-56 lg:flex-col">
          {tabs.map((t) => (
            <button
              key={t.key}
              type="button"
              onClick={() => setTab(t.key)}
              className={`flex items-center gap-2 whitespace-nowrap rounded-md px-3 py-2 text-sm font-medium transition-colors ${
                tab === t.key
                  ? "bg-primary-50 text-primary-700"
                  : "text-foreground-600 hover:bg-background-100"
              }`}
            >
              <i className={t.icon} />
              {t.label}
            </button>
          ))}
        </nav>

        <div className="flex-1">
          {/* Geral */}
          {tab === "general" && (
            <Card>
              <div className="space-y-4 p-5">
                {[
                  { label: "Nome da organização", value: "Retina Institute" },
                  { label: "Fuso horário padrão", value: "America/Sao_Paulo (UTC-3)" },
                  { label: "Idioma", value: "Português (Brasil)" },
                  { label: "Formato de data", value: "DD/MM/AAAA" },
                ].map((f) => (
                  <div key={f.label} className="flex flex-col gap-1 sm:flex-row sm:items-center sm:justify-between">
                    <span className="text-sm text-foreground-600">{f.label}</span>
                    <span className="text-sm font-medium text-foreground-900">{f.value}</span>
                  </div>
                ))}
              </div>
            </Card>
          )}

          {/* Perfil */}
          {tab === "profile" && (
            <Card>
              <div className="space-y-5 p-5">
                <div className="flex items-center gap-4">
                  <span className="flex h-16 w-16 items-center justify-center rounded-full bg-primary-100 text-xl font-bold text-primary-700">LC</span>
                  <div>
                    <p className="text-base font-semibold text-foreground-950">Dra. Laura Costa</p>
                    <p className="text-sm text-foreground-500">Oftalmologista · CRM-SP 123456</p>
                    <p className="text-sm text-foreground-500">laura@retina-institute.com</p>
                  </div>
                </div>
                <div className="border-t border-background-100 pt-4">
                  <h4 className="mb-3 text-sm font-semibold text-foreground-900">Informações Profissionais</h4>
                  <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                    {[
                      { label: "Especialidade", value: "Oftalmologia" },
                      { label: "Subespecialidade", value: "Retina e Vítreo" },
                      { label: "CRM", value: "123456-SP" },
                      { label: "RQE", value: "78901" },
                      { label: "Assinatura digital", value: "Configurada" },
                      { label: "Laudos assinados", value: "1.247" },
                    ].map((f) => (
                      <div key={f.label} className="flex flex-col gap-0.5">
                        <span className="text-xs text-foreground-500">{f.label}</span>
                        <span className="text-sm font-medium text-foreground-900">{f.value}</span>
                      </div>
                    ))}
                  </div>
                </div>
                <div className="flex items-center gap-2">
                  <button className="whitespace-nowrap rounded-md bg-primary-500 px-4 py-2 text-sm font-semibold text-background-50 hover:bg-primary-600">
                    <i className="ri-edit-line mr-1" /> Editar Perfil
                  </button>
                  <button className="whitespace-nowrap rounded-md border border-background-200 px-4 py-2 text-sm font-medium text-foreground-700 hover:bg-background-100">
                    <i className="ri-key-line mr-1" /> Alterar Senha
                  </button>
                </div>
              </div>
            </Card>
          )}

          {/* Usuários e Acessos */}
          {tab === "users" && (
            <Card>
              <ul className="divide-y divide-background-100">
                {[
                  { name: "Dra. Laura Costa", role: "Administradora", email: "laura@retina-institute.com", status: "Ativo" },
                  { name: "Dr. Rafael Nunes", role: "Médico", email: "rafael@retina-institute.com", status: "Ativo" },
                  { name: "Camila Souza", role: "Técnica", email: "camila@retina-institute.com", status: "Ativo" },
                  { name: "Dr. Gabriel Costa de Andrade", role: "Médico Parceiro", email: "gabriel@clinicaretina.com.br", status: "Pendente" },
                ].map((u) => (
                  <li key={u.email} className="flex items-center gap-3 px-5 py-3.5">
                    <span className="flex h-9 w-9 items-center justify-center rounded-full bg-background-100 text-xs font-bold text-foreground-600">
                      {u.name.split(" ").map((n) => n[0]).slice(0, 2).join("")}
                    </span>
                    <div className="min-w-0 flex-1">
                      <p className="text-sm font-medium text-foreground-900">{u.name}</p>
                      <p className="text-xs text-foreground-500">{u.email}</p>
                    </div>
                    <Badge tone={u.status === "Ativo" ? "success" : "warning"}>{u.status}</Badge>
                    <Badge tone="secondary">{u.role}</Badge>
                  </li>
                ))}
              </ul>
            </Card>
          )}

          {/* Funções */}
          {tab === "roles" && (
            <Card>
              <div className="divide-y divide-background-100">
                {roles.map((r) => (
                  <div key={r.name} className="flex items-start gap-3 px-5 py-3.5">
                    <span className="mt-0.5 flex h-8 w-8 shrink-0 items-center justify-center rounded-md bg-background-100 text-foreground-600">
                      <i className="ri-shield-user-line" />
                    </span>
                    <div className="min-w-0 flex-1">
                      <p className="text-sm font-semibold text-foreground-900">{r.name}</p>
                      <p className="text-xs text-foreground-500">{r.permissions}</p>
                    </div>
                    <span className="shrink-0 text-xs text-foreground-400">{r.count} usuário(s)</span>
                  </div>
                ))}
              </div>
            </Card>
          )}

          {/* Registro de Auditoria */}
          {tab === "audit" && (
            <Card>
              <ul className="divide-y divide-background-100">
                {auditLog.map((a, i) => (
                  <li key={i} className="flex items-start gap-3 px-5 py-3.5">
                    <span className="mt-0.5 flex h-8 w-8 shrink-0 items-center justify-center rounded-md bg-background-100 text-foreground-600">
                      <i className="ri-history-line" />
                    </span>
                    <div className="min-w-0 flex-1">
                      <p className="text-sm text-foreground-800">
                        <span className="font-medium text-foreground-950">{a.actor}</span> {a.action}
                      </p>
                      <p className="text-xs text-foreground-500">{a.target}</p>
                    </div>
                    <span className="shrink-0 text-xs text-foreground-400">{a.time}</span>
                  </li>
                ))}
              </ul>
            </Card>
          )}

          {/* Segurança */}
          {tab === "security" && (
            <Card>
              <div className="space-y-3 p-5">
                {securitySettings.map((s) => (
                  <label key={s.label} className="flex items-start justify-between gap-4 border-b border-background-100 py-3 last:border-0">
                    <div>
                      <span className="text-sm font-medium text-foreground-700">{s.label}</span>
                      <p className="mt-0.5 text-xs text-foreground-500">{s.description}</p>
                    </div>
                    <input
                      type="checkbox"
                      defaultChecked={typeof s.value === "boolean" ? s.value : false}
                      className="mt-0.5 h-4 w-4 shrink-0 rounded border-background-300 text-primary-500 focus:ring-primary-400"
                    />
                  </label>
                ))}
              </div>
            </Card>
          )}

          {/* Equipamentos */}
          {tab === "devices" && (
            <Card>
              <div className="space-y-4 p-5">
                <h4 className="text-sm font-semibold text-foreground-900">Comunicação e Alertas</h4>
                {[
                  { label: "Alertar quando equipamento ficar offline", value: true },
                  { label: "Alertar quando manutenção estiver próxima", value: true },
                  { label: "Sincronização automática DICOM", value: true },
                  { label: "Verificação de qualidade de imagem", value: false },
                ].map((d) => (
                  <label key={d.label} className="flex items-center justify-between border-b border-background-100 py-2 last:border-0">
                    <span className="text-sm text-foreground-700">{d.label}</span>
                    <input type="checkbox" defaultChecked={d.value} className="h-4 w-4 rounded border-background-300 text-primary-500 focus:ring-primary-400" />
                  </label>
                ))}
                <h4 className="mt-4 text-sm font-semibold text-foreground-900">Importação</h4>
                {[
                  { label: "Monitorar pastas de importação", value: true },
                  { label: "Associar automaticamente por nome do paciente", value: true },
                  { label: "Compactar arquivos DICOM após importação", value: false },
                ].map((d) => (
                  <label key={d.label} className="flex items-center justify-between border-b border-background-100 py-2 last:border-0">
                    <span className="text-sm text-foreground-700">{d.label}</span>
                    <input type="checkbox" defaultChecked={d.value} className="h-4 w-4 rounded border-background-300 text-primary-500 focus:ring-primary-400" />
                  </label>
                ))}
              </div>
            </Card>
          )}

          {/* Integrações */}
          {tab === "integrations" && (
            <Card>
              <div className="space-y-4 p-5">
                {[
                  { name: "Ocular ERP", status: "Configurar", description: "Sincronização de faturamento, agenda e relatórios financeiros" },
                  { name: "DICOM PACS", status: "Conectado", description: "Recepção e envio de estudos DICOM" },
                  { name: "FHIR/HL7", status: "Disponível", description: "Interoperabilidade hospitalar" },
                  { name: "Notificações por E-mail", status: "Conectado", description: "Envio automático de laudos e alertas" },
                  { name: "RetiSync", status: "Conectado", description: "Análise temporal de imagens" },
                  { name: "Ocular AI", status: "Conectado", description: "Detecção assistida por IA" },
                ].map((int) => (
                  <div key={int.name} className="flex items-start gap-3 border-b border-background-100 py-3 last:border-0">
                    <span className="mt-0.5 flex h-8 w-8 shrink-0 items-center justify-center rounded-md bg-background-100 text-foreground-600">
                      <i className="ri-plug-line" />
                    </span>
                    <div className="min-w-0 flex-1">
                      <p className="text-sm font-semibold text-foreground-900">{int.name}</p>
                      <p className="text-xs text-foreground-500">{int.description}</p>
                    </div>
                    <Badge tone={int.status === "Conectado" ? "success" : int.status === "Configurar" ? "warning" : "secondary"}>{int.status}</Badge>
                  </div>
                ))}
              </div>
            </Card>
          )}

          {/* Notificações */}
          {tab === "notifications" && (
            <Card>
              <div className="p-5">
                {[
                  "Laudo assinado por um colega",
                  "Análise de IA concluída",
                  "Equipamento offline ou em estado de aviso",
                  "Estudo sem correspondência recebido",
                  "Laudo solicitado por médico parceiro",
                  "Laudo entregue ao paciente",
                ].map((n) => (
                  <label key={n} className="flex items-center justify-between border-b border-background-100 py-3 last:border-0">
                    <span className="text-sm text-foreground-700">{n}</span>
                    <input type="checkbox" defaultChecked className="h-4 w-4 rounded border-background-300 text-primary-500 focus:ring-primary-400" />
                  </label>
                ))}
              </div>
            </Card>
          )}
        </div>
      </div>
    </div>
  );
}