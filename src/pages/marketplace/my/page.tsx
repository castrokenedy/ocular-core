import { Link } from "react-router-dom";
import PageHeader from "@/components/feature/PageHeader";
import Card from "@/components/base/Card";
import Badge from "@/components/base/Badge";
import { marketplaceTransactions } from "@/mocks/marketplace";

function formatCurrency(v: number) {
  return v.toLocaleString("pt-BR", { style: "currency", currency: "BRL", maximumFractionDigits: 0 });
}

const statusTone = {
  "Em negociação": "warning",
  "Concluída": "success",
  "Cancelada": "neutral",
} as const;

export default function MarketplaceMyTransactions() {
  const published = ["Spectralis HRA — usado", "DRI-Triton — seminovo"];

  return (
    <div className="mx-auto max-w-[1200px]">
      <PageHeader
        crumbs={[{ label: "Administração" }, { label: "Marketplace", to: "/marketplace" }, { label: "Minhas Transações" }]}
        title="Minhas Transações"
        subtitle="Anúncios publicados e propostas recebidas e enviadas"
        actions={
          <Link
            to="/marketplace"
            className="whitespace-nowrap rounded-md border border-background-200 bg-background-50 px-4 py-2 text-sm font-medium text-foreground-700 hover:bg-background-100"
          >
            <i className="ri-arrow-left-line mr-1.5" /> Voltar ao Marketplace
          </Link>
        }
      />

      {/* Meus anúncios */}
      <Card className="mb-5">
        <div className="border-b border-background-200 px-5 py-4">
          <h2 className="text-sm font-semibold text-foreground-950">Meus anúncios publicados</h2>
        </div>
        <ul className="divide-y divide-background-100">
          {published.map((p) => (
            <li key={p} className="flex items-center gap-3 px-5 py-3.5">
              <span className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-primary-100 text-primary-700">
                <i className="ri-cpu-line text-lg" />
              </span>
              <span className="flex-1 text-sm font-medium text-foreground-900">{p}</span>
              <Badge tone="success" dot>Publicado</Badge>
            </li>
          ))}
        </ul>
      </Card>

      {/* Transações */}
      <Card>
        <div className="border-b border-background-200 px-5 py-4">
          <h2 className="text-sm font-semibold text-foreground-950">Propostas recebidas e enviadas</h2>
        </div>
        <div className="overflow-x-auto">
          <table className="w-full min-w-[700px] text-sm">
            <thead>
              <tr className="border-b border-background-200 text-left text-xs font-semibold uppercase tracking-wider text-foreground-400">
                <th className="px-5 py-3">Anúncio</th>
                <th className="px-5 py-3">Contraparte</th>
                <th className="px-5 py-3">Direção</th>
                <th className="px-5 py-3">Valor</th>
                <th className="px-5 py-3">Status</th>
                <th className="px-5 py-3">Data</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-background-100">
              {marketplaceTransactions.map((t) => (
                <tr key={t.id} className="transition-colors hover:bg-background-50">
                  <td className="px-5 py-3.5 font-medium text-foreground-900">{t.listing}</td>
                  <td className="px-5 py-3.5 text-foreground-600">{t.counterparty}</td>
                  <td className="px-5 py-3.5">
                    <Badge tone={t.direction === "enviada" ? "accent" : "secondary"}>
                      {t.direction === "enviada" ? "Enviada" : "Recebida"}
                    </Badge>
                  </td>
                  <td className="px-5 py-3.5 font-semibold text-foreground-900">{formatCurrency(t.value)}</td>
                  <td className="px-5 py-3.5">
                    <Badge tone={statusTone[t.status]} dot>{t.status}</Badge>
                  </td>
                  <td className="px-5 py-3.5 text-foreground-600">{t.date}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Card>
    </div>
  );
}