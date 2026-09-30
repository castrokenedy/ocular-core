import { useEffect, useState } from "react";
import PageHeader from "@/components/feature/PageHeader";
import Card, { CardHeader } from "@/components/base/Card";
import Badge from "@/components/base/Badge";
import { supabase } from "@/lib/supabase";

const sharedTables = [
  { name: "patients", label: "Pacientes", desc: "Dados demográficos e identificação" },
  { name: "exams", label: "Exames", desc: "Tipo, modalidade, data, olho, status" },
  { name: "reports", label: "Laudos", desc: "Achados, impressão, assinatura digital" },
  { name: "daily_patients", label: "Pacientes do dia", desc: "Agenda de atendimento diário" },
  { name: "daily_exams", label: "Exames do dia", desc: "Exames capturados por sessão" },
  { name: "profiles", label: "Perfis", desc: "Usuários médicos e clínicas" },
];

const comparisons = [
  {
    id: "TS-001",
    patientId: "PT-2087",
    patient: "Maria Oliveira",
    type: "OCT Mácula",
    eye: "OD",
    baselineDate: "02/02/2026",
    followupDate: "21/08/2026",
    baselineExam: "EX-5009",
    followupExam: "EX-5012",
    modality: "OCT",
    months: 6.5,
    aiStatus: "Concluído" as const,
  },
  {
    id: "TS-002",
    patientId: "PT-2087",
    patient: "Maria Oliveira",
    type: "Retinografia Colorida",
    eye: "OS",
    baselineDate: "02/02/2026",
    followupDate: "12/06/2026",
    baselineExam: "EX-5009",
    followupExam: "EX-5010",
    modality: "Retinografia",
    months: 4,
    aiStatus: "Concluído" as const,
  },
  {
    id: "TS-003",
    patientId: "PT-2086",
    patient: "João Silva",
    type: "OCT CFNR",
    eye: "OU",
    baselineDate: "12/06/2026",
    followupDate: "21/08/2026",
    baselineExam: "EX-5011",
    followupExam: "EX-5012",
    modality: "OCT",
    months: 2.3,
    aiStatus: "Processando" as const,
  },
];

export default function RetiSync() {
  const [dashboardUrl, setDashboardUrl] = useState("https://retisync.com/dashboard");
  const [displayMode, setDisplayMode] = useState<"iframe" | "new-tab">("iframe");
  const [integrationEnabled, setIntegrationEnabled] = useState(false);
  const [selectedComparison, setSelectedComparison] = useState<string | null>(null);
  const [iframeError, setIframeError] = useState(false);
  const [iframeLoaded, setIframeLoaded] = useState(false);

  const [backendConnected, setBackendConnected] = useState(false);

  useEffect(() => {
    let cancelled = false;
    supabase
      .from("patients")
      .select("id")
      .limit(1)
      .then(({ error }) => {
        if (!cancelled) setBackendConnected(!error);
      })
      .catch(() => {
        if (!cancelled) setBackendConnected(false);
      });
    return () => {
      cancelled = true;
    };
  }, []);

  const selected = comparisons.find((c) => c.id === selectedComparison);

  const buildRetiSyncUrl = (comparison?: (typeof comparisons)[0]) => {
    const base = dashboardUrl.replace(/\/$/, "");
    if (!comparison) return base;
    const params = new URLSearchParams();
    params.set("patientId", comparison.patientId);
    params.set("baselineExam", comparison.baselineExam);
    params.set("followupExam", comparison.followupExam);
    params.set("modality", comparison.modality);
    params.set("eye", comparison.eye);
    params.set("source", "ocular");
    return `${base}?${params.toString()}`;
  };

  const handleOpenRetiSync = () => {
    if (!selected) return;
    const url = buildRetiSyncUrl(selected);
    if (displayMode === "new-tab") {
      window.open(url, "_blank", "noopener,noreferrer");
    } else {
      setIframeError(false);
      setIframeLoaded(false);
    }
  };

  return (
    <div className="mx-auto max-w-[1200px]">
      <PageHeader
        crumbs={[{ label: "Imagem" }, { label: "RetiSync" }]}
        title="RetiSync"
        subtitle="Integração temporal com análise de mudanças retinianas"
      />

      {/* Architecture */}
      <div className="mb-5 grid grid-cols-1 gap-4 md:grid-cols-3">
        <Card>
          <div className="p-5">
            <div className="flex items-center gap-3">
              <span className="flex h-10 w-10 items-center justify-center rounded-lg bg-primary-100 text-primary-700">
                <i className="ri-hospital-line text-lg" />
              </span>
              <div>
                <h3 className="text-sm font-semibold text-foreground-950">OCULAR Clinical Core</h3>
                <p className="text-xs text-foreground-500">Gestão de pacientes, exames e laudos</p>
              </div>
            </div>
            <div className="mt-3 flex items-center gap-2">
              <Badge tone="success" dot>Ativo</Badge>
              <span className="text-xs text-foreground-400">10 pacientes · 6 exames</span>
            </div>
          </div>
        </Card>

        <Card>
          <div className="p-5">
            <div className="flex items-center gap-3">
              <span className="flex h-10 w-10 items-center justify-center rounded-lg bg-secondary-100 text-secondary-700">
                <i className="ri-database-2-line text-lg" />
              </span>
              <div>
                <h3 className="text-sm font-semibold text-foreground-950">Banco de Dados Compartilhado</h3>
                <p className="text-xs text-foreground-500">Pacientes, exames, imagens, laudos</p>
              </div>
            </div>
            <div className="mt-3 flex items-center gap-2">
              <Badge tone={backendConnected ? "success" : "warning"} dot>
                {backendConnected ? "Conectado" : "Pendente"}
              </Badge>
              <span className="text-xs text-foreground-400">
                {backendConnected ? "Sincronizado" : "Requer conexão"}
              </span>
            </div>
          </div>
        </Card>

        <Card>
          <div className="p-5">
            <div className="flex items-center gap-3">
              <span className="flex h-10 w-10 items-center justify-center rounded-lg bg-accent-100 text-accent-700">
                <i className="ri-time-line text-lg" />
              </span>
              <div>
                <h3 className="text-sm font-semibold text-foreground-950">RetiSync</h3>
                <p className="text-xs text-foreground-500">Análise temporal e detecção de alterações</p>
              </div>
            </div>
            <div className="mt-3 flex items-center gap-2">
              <Badge tone={integrationEnabled ? "success" : "secondary"} dot>
                {integrationEnabled ? "Integrado" : "Não configurado"}
              </Badge>
              <span className="text-xs text-foreground-400">
                {integrationEnabled ? "Dashboard vinculado" : "Aguardando URL"}
              </span>
            </div>
          </div>
        </Card>
      </div>

      {/* Backend CTA */}
      {!backendConnected && (
        <div className="mb-5 rounded-lg border border-warning-200 bg-warning-50/60 p-4">
          <div className="flex items-start gap-3">
            <i className="ri-alert-line mt-0.5 text-lg text-warning-600" />
            <div className="flex-1">
              <p className="text-sm font-medium text-foreground-900">
                Backend não conectado
              </p>
              <p className="mt-1 text-sm text-foreground-600">
                Para que OCULAR e RetiSync compartilhem pacientes, exames e imagens em tempo real,
                ambos os projetos precisam estar conectados ao mesmo banco de dados.
                Você pode usar o Readdy Backend (gerenciado) ou o SaaS Supabase (próprio).
              </p>
              <div className="mt-3 flex items-center gap-3">
                <span className="text-xs text-foreground-500">
                  <i className="ri-information-line mr-1" />
                  A integração só funcionará após a conexão
                </span>
              </div>
            </div>
          </div>
        </div>
      )}

      {/* Configuration */}
      <div className="mb-5 grid grid-cols-1 gap-4 lg:grid-cols-2">
        <Card>
          <CardHeader title="Configuração da Integração" subtitle="Como o RetiSync será acessado a partir do OCULAR" />
          <div className="space-y-4 p-5">
            <div>
              <label className="mb-1.5 block text-sm font-medium text-foreground-800">
                URL do Dashboard Clínico do RetiSync
              </label>
              <input
                type="url"
                value={dashboardUrl}
                onChange={(e) => { setDashboardUrl(e.target.value); setIntegrationEnabled(false); }}
                className="w-full rounded-md border border-background-200 bg-background-50 px-3 py-2 text-sm text-foreground-700 focus:border-primary-400 focus:outline-none"
                placeholder="https://retisync.com/dashboard"
              />
              <p className="mt-1 text-xs text-foreground-500">
                Deve apontar para a área autenticada do RetiSync (não o site de marketing).
                Exemplos: /dashboard, /app, /workspace, /clinica
              </p>
            </div>

            <div>
              <label className="mb-1.5 block text-sm font-medium text-foreground-800">
                Modo de exibição
              </label>
              <div className="flex gap-2">
                {([
                  { value: "iframe" as const, label: "Iframe (dentro da aba)", icon: "ri-window-line" },
                  { value: "new-tab" as const, label: "Nova aba", icon: "ri-external-link-line" },
                ]).map((opt) => (
                  <button
                    key={opt.value}
                    onClick={() => setDisplayMode(opt.value)}
                    className={`flex items-center gap-2 rounded-md px-3 py-2 text-sm font-medium ${
                      displayMode === opt.value
                        ? "bg-primary-500 text-background-50"
                        : "border border-background-200 text-foreground-700 hover:bg-background-100"
                    }`}
                  >
                    <i className={opt.icon} />
                    {opt.label}
                  </button>
                ))}
              </div>
              <p className="mt-1.5 text-xs text-foreground-500">
                {displayMode === "iframe"
                  ? "O RetiSync será embutido diretamente dentro do OCULAR. Requer que o RetiSync permita framing (X-Frame-Options)."
                  : "O RetiSync abrirá em nova aba com o contexto do paciente pré-carregado via URL."}
              </p>
            </div>

            <div className="flex items-center gap-3 rounded-md bg-background-100 p-3">
              <label className="flex cursor-pointer items-center gap-2">
                <input
                  type="checkbox"
                  checked={integrationEnabled}
                  onChange={(e) => setIntegrationEnabled(e.target.checked)}
                  className="h-4 w-4 accent-primary-500"
                />
                <span className="text-sm font-medium text-foreground-800">Ativar integração</span>
              </label>
            </div>

            {integrationEnabled && (
              <div className="rounded-md bg-success-50/60 p-3 text-sm text-success-800">
                <i className="ri-checkbox-circle-line mr-1.5" />
                Integração configurada. Selecione uma comparação abaixo para abrir o RetiSync.
              </div>
            )}
          </div>
        </Card>

        <Card>
          <CardHeader title="Dados Compartilhados" subtitle="Tabelas acessíveis por ambos os sistemas" />
          <div className="p-5">
            <div className="space-y-2">
              {sharedTables.map((t) => (
                <div
                  key={t.name}
                  className="flex items-center justify-between rounded-md bg-background-100 px-3 py-2"
                >
                  <div className="flex items-center gap-2">
                    <i className="ri-table-line text-xs text-foreground-400" />
                    <div>
                      <span className="text-sm font-medium text-foreground-800">{t.label}</span>
                      <span className="ml-2 text-xs text-foreground-500">{t.desc}</span>
                    </div>
                  </div>
                  <i className="ri-check-line text-xs text-success-600" />
                </div>
              ))}
            </div>
            <div className="mt-3 rounded-md bg-secondary-50/60 p-2.5 text-xs text-secondary-800">
              <i className="ri-shield-check-line mr-1" />
              Acesso controlado por Row Level Security (RLS). Cada sistema vê apenas os dados autorizados.
            </div>
          </div>
        </Card>
      </div>

      {/* Comparisons */}
      <Card className="mb-5">
        <CardHeader
          title="Comparações Temporais Disponíveis"
          subtitle="Pares baseline / follow-up prontos para análise no RetiSync"
          actions={
            <div className="flex items-center gap-2">
              <select className="rounded-md border border-background-200 bg-background-50 px-2 py-1 text-xs text-foreground-700 focus:outline-none">
                <option>Todos os pacientes</option>
                <option>Maria Oliveira</option>
                <option>João Silva</option>
              </select>
              <select className="rounded-md border border-background-200 bg-background-50 px-2 py-1 text-xs text-foreground-700 focus:outline-none">
                <option>Todas as modalidades</option>
                <option>OCT</option>
                <option>Retinografia</option>
              </select>
            </div>
          }
        />
        <div className="overflow-x-auto">
          <table className="w-full min-w-[720px] text-sm">
            <thead>
              <tr className="border-b border-background-200 text-left text-xs font-semibold uppercase tracking-wider text-foreground-400">
                <th className="px-5 py-3">Paciente</th>
                <th className="px-5 py-3">Exame</th>
                <th className="px-5 py-3">Olho</th>
                <th className="px-5 py-3">Baseline</th>
                <th className="px-5 py-3">Follow-up</th>
                <th className="px-5 py-3">Intervalo</th>
                <th className="px-5 py-3">IA</th>
                <th className="px-5 py-3">Ação</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-background-100">
              {comparisons.map((c) => (
                <tr
                  key={c.id}
                  className={`cursor-pointer transition-colors ${
                    selectedComparison === c.id ? "bg-primary-50/40" : "hover:bg-background-50"
                  }`}
                  onClick={() => setSelectedComparison(c.id)}
                >
                  <td className="px-5 py-3.5">
                    <div className="font-medium text-foreground-900">{c.patient}</div>
                    <div className="text-xs text-foreground-500">{c.patientId}</div>
                  </td>
                  <td className="px-5 py-3.5 font-medium text-foreground-800">{c.type}</td>
                  <td className="px-5 py-3.5 text-foreground-600">{c.eye}</td>
                  <td className="px-5 py-3.5 text-foreground-600">{c.baselineDate}</td>
                  <td className="px-5 py-3.5 text-foreground-600">{c.followupDate}</td>
                  <td className="px-5 py-3.5 text-foreground-600">{c.months} meses</td>
                  <td className="px-5 py-3.5">
                    <Badge tone={c.aiStatus === "Concluído" ? "success" : "warning"} dot>
                      {c.aiStatus === "Concluído" ? "Pronto" : "Processando"}
                    </Badge>
                  </td>
                  <td className="px-5 py-3.5">
                    <button
                      onClick={(e) => {
                        e.stopPropagation();
                        setSelectedComparison(c.id);
                        handleOpenRetiSync();
                      }}
                      disabled={!integrationEnabled}
                      className={`whitespace-nowrap rounded-md px-3 py-1.5 text-xs font-semibold ${
                        integrationEnabled
                          ? "bg-primary-500 text-background-50 hover:bg-primary-600"
                          : "cursor-not-allowed border border-background-200 text-foreground-400"
                      }`}
                    >
                      <i className="ri-time-line mr-1" />
                      {displayMode === "iframe" ? "Abrir no RetiSync" : "Abrir em nova aba"}
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Card>

      {/* Preview / iframe */}
      {selected && displayMode === "iframe" && integrationEnabled && (
        <Card className="mb-5">
          <CardHeader
            title="RetiSync — Visualização Embutida"
            subtitle={`${selected.patient} · ${selected.type} · ${selected.eye} · ${selected.baselineDate} → ${selected.followupDate}`}
            actions={
              <div className="flex items-center gap-2">
                <button
                  onClick={() => {
                    setIframeError(false);
                    setIframeLoaded(false);
                  }}
                  className="rounded-md border border-background-200 px-3 py-1.5 text-xs font-medium text-foreground-700 hover:bg-background-100"
                >
                  <i className="ri-refresh-line mr-1" />
                  Recarregar
                </button>
                <a
                  href={buildRetiSyncUrl(selected)}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="rounded-md border border-background-200 px-3 py-1.5 text-xs font-medium text-foreground-700 hover:bg-background-100"
                >
                  <i className="ri-external-link-line mr-1" />
                  Abrir externo
                </a>
              </div>
            }
          />
          <div className="p-5">
            {!iframeLoaded && !iframeError && (
              <div className="flex h-[480px] items-center justify-center rounded-lg border border-background-200 bg-background-100">
                <div className="text-center">
                  <div className="mx-auto mb-3 h-8 w-8 animate-spin rounded-full border-2 border-primary-300 border-t-primary-600" />
                  <p className="text-sm font-medium text-foreground-700">Carregando RetiSync...</p>
                  <p className="mt-1 text-xs text-foreground-500">{buildRetiSyncUrl(selected)}</p>
                </div>
              </div>
            )}

            {iframeError && (
              <div className="flex h-[480px] flex-col items-center justify-center rounded-lg border border-background-200 bg-background-100 p-6 text-center">
                <i className="ri-forbid-line mb-3 text-3xl text-foreground-400" />
                <p className="text-sm font-medium text-foreground-700">
                  O RetiSync bloqueou a exibição em iframe
                </p>
                <p className="mt-1 max-w-md text-xs text-foreground-500">
                  O domínio retisync.com pode estar com X-Frame-Options ou Content-Security-Policy
                  configurados para impedir embedding. Você precisa ajustar isso no projeto RetiSync
                  ou alternar para o modo "Nova aba".
                </p>
                <button
                  onClick={() => setDisplayMode("new-tab")}
                  className="mt-4 whitespace-nowrap rounded-md bg-primary-500 px-4 py-2 text-sm font-semibold text-background-50 hover:bg-primary-600"
                >
                  Mudar para Nova Aba
                </button>
              </div>
            )}

            {!iframeError && (
              <iframe
                src={buildRetiSyncUrl(selected)}
                title="RetiSync Dashboard"
                className={`h-[480px] w-full rounded-lg border border-background-200 ${iframeLoaded ? "block" : "hidden"}`}
                sandbox="allow-scripts allow-same-origin allow-forms allow-popups"
                onLoad={() => setIframeLoaded(true)}
                onError={() => setIframeError(true)}
              />
            )}
          </div>
        </Card>
      )}

      {/* Deep link preview (new-tab mode) */}
      {selected && displayMode === "new-tab" && integrationEnabled && (
        <Card className="mb-5">
          <CardHeader
            title="Pré-visualização do Link"
            subtitle="URL que será aberta com contexto pré-carregado"
          />
          <div className="p-5">
            <div className="rounded-md bg-background-100 p-3">
              <code className="break-all text-xs text-foreground-700">{buildRetiSyncUrl(selected)}</code>
            </div>
            <div className="mt-3 grid grid-cols-2 gap-3 sm:grid-cols-4">
              {[
                { label: "patientId", value: selected.patientId },
                { label: "baselineExam", value: selected.baselineExam },
                { label: "followupExam", value: selected.followupExam },
                { label: "modality", value: selected.modality },
              ].map((p) => (
                <div key={p.label} className="rounded-md border border-background-200 p-2.5">
                  <div className="text-xs text-foreground-500">{p.label}</div>
                  <div className="text-sm font-medium text-foreground-800">{p.value}</div>
                </div>
              ))}
            </div>
            <p className="mt-3 text-xs text-foreground-500">
              <i className="ri-information-line mr-1" />
              O RetiSync deve ler esses parâmetros via URL e pré-carregar a análise temporal correspondente.
            </p>
          </div>
        </Card>
      )}

      {/* Implementation guide */}
      <Card>
        <CardHeader title="Guia de Implementação" subtitle="O que precisa ser feito em cada projeto" />
        <div className="p-5">
          <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
            <div>
              <h4 className="mb-2 text-sm font-semibold text-foreground-900">
                <i className="ri-hospital-line mr-1.5 text-primary-600" />
                No projeto OCULAR (atual)
              </h4>
              <ul className="space-y-1.5 text-sm text-foreground-600">
                <li className="flex items-start gap-2">
                  <span className="mt-1.5 h-1.5 w-1.5 shrink-0 rounded-full bg-primary-400" />
                  <span>Conectar backend (Readdy Backend ou SaaS Supabase)</span>
                </li>
                <li className="flex items-start gap-2">
                  <span className="mt-1.5 h-1.5 w-1.5 shrink-0 rounded-full bg-primary-400" />
                  <span>Criar tabelas compartilhadas: patients, exams, images, sessions</span>
                </li>
                <li className="flex items-start gap-2">
                  <span className="mt-1.5 h-1.5 w-1.5 shrink-0 rounded-full bg-primary-400" />
                  <span>Configurar URL do dashboard RetiSync e modo de exibição (feito acima)</span>
                </li>
                <li className="flex items-start gap-2">
                  <span className="mt-1.5 h-1.5 w-1.5 shrink-0 rounded-full bg-primary-400" />
                  <span>Passar contexto do paciente/exame via URL ao abrir o RetiSync</span>
                </li>
              </ul>
            </div>
            <div>
              <h4 className="mb-2 text-sm font-semibold text-foreground-900">
                <i className="ri-time-line mr-1.5 text-accent-600" />
                No projeto RetiSync
              </h4>
              <ul className="space-y-1.5 text-sm text-foreground-600">
                <li className="flex items-start gap-2">
                  <span className="mt-1.5 h-1.5 w-1.5 shrink-0 rounded-full bg-accent-400" />
                  <span>Conectar ao mesmo backend que o OCULAR</span>
                </li>
                <li className="flex items-start gap-2">
                  <span className="mt-1.5 h-1.5 w-1.5 shrink-0 rounded-full bg-accent-400" />
                  <span>Criar rota que aceite parâmetros: patientId, baselineExam, followupExam</span>
                </li>
                <li className="flex items-start gap-2">
                  <span className="mt-1.5 h-1.5 w-1.5 shrink-0 rounded-full bg-accent-400" />
                  <span>Pré-carregar a análise temporal com os IDs recebidos</span>
                </li>
                <li className="flex items-start gap-2">
                  <span className="mt-1.5 h-1.5 w-1.5 shrink-0 rounded-full bg-accent-400" />
                  <span>
                    {displayMode === "iframe"
                      ? "Permitir iframe (ajustar X-Frame-Options / CSP para ocular.app)"
                      : "Garantir que a autenticação funcione via mesmo provedor de login"}
                  </span>
                </li>
              </ul>
            </div>
          </div>

          <div className="mt-4 rounded-md bg-background-100 p-3 text-xs text-foreground-600">
            <i className="ri-lightbulb-line mr-1 text-foreground-500" />
            <strong>Dica:</strong> se ambos os projetos usarem o mesmo projeto Supabase/Readdy Backend,
            a autenticação é compartilhada automaticamente — o usuário não precisa fazer login duas vezes.
          </div>
        </div>
      </Card>
    </div>
  );
}