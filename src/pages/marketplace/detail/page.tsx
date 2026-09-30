import { useState } from "react";
import { Link, useParams } from "react-router-dom";
import PageHeader from "@/components/feature/PageHeader";
import Card, { CardHeader } from "@/components/base/Card";
import Badge from "@/components/base/Badge";
import { marketplaceListings } from "@/mocks/marketplace";

function formatCurrency(v: number) {
  return v.toLocaleString("pt-BR", { style: "currency", currency: "BRL", maximumFractionDigits: 0 });
}

export default function MarketplaceDetail() {
  const { id } = useParams();
  const listing = marketplaceListings.find((l) => l.id === id);
  const [interest, setInterest] = useState(false);

  if (!listing) {
    return (
      <div className="mx-auto max-w-[1200px]">
        <PageHeader crumbs={[{ label: "Marketplace", to: "/marketplace" }, { label: "Anúncio não encontrado" }]} title="Anúncio não encontrado" />
        <Card className="p-10 text-center">
          <p className="text-sm text-foreground-500">O anúncio solicitado não existe ou foi removido.</p>
          <Link to="/marketplace" className="mt-3 inline-block text-sm font-medium text-primary-600 hover:text-primary-700">
            Voltar ao marketplace
          </Link>
        </Card>
      </div>
    );
  }

  return (
    <div className="mx-auto max-w-[1200px]">
      <PageHeader
        crumbs={[{ label: "Administração" }, { label: "Marketplace", to: "/marketplace" }, { label: listing.id }]}
        title={`${listing.manufacturer} ${listing.model}`}
        subtitle={`${listing.unit} · ${listing.location}`}
      />

      <div className="grid grid-cols-1 gap-5 lg:grid-cols-3">
        {/* Coluna principal */}
        <div className="space-y-5 lg:col-span-2">
          {/* Foto */}
          <Card className="overflow-hidden">
            <div className="relative h-72 overflow-hidden md:h-80">
              <img src={listing.photo} alt={`${listing.manufacturer} ${listing.model}`} className="h-full w-full object-cover" />
              <span className="absolute left-4 top-4">
                <Badge tone={listing.condition === "Novo" ? "success" : listing.condition === "Seminovo" ? "accent" : "neutral"}>
                  {listing.condition}
                </Badge>
              </span>
            </div>
          </Card>

          {/* Descrição */}
          <Card>
            <CardHeader title="Descrição" />
            <p className="p-5 text-sm leading-relaxed text-foreground-700">{listing.description}</p>
          </Card>

          {/* Histórico de manutenção */}
          {listing.maintenanceHistory.length > 0 && (
            <Card>
              <CardHeader title="Histórico de manutenção e uso" subtitle="O diferencial de transparência deste anúncio" />
              <ul className="divide-y divide-background-100">
                {listing.maintenanceHistory.map((m, i) => (
                  <li key={i} className="flex items-start gap-3 px-5 py-3">
                    <span className="mt-0.5 flex h-8 w-8 shrink-0 items-center justify-center rounded-md bg-background-100 text-foreground-500">
                      <i className="ri-tools-line text-base" />
                    </span>
                    <div>
                      <p className="text-sm font-medium text-foreground-900">{m.desc}</p>
                      <p className="text-xs text-foreground-400">{m.date}</p>
                    </div>
                  </li>
                ))}
              </ul>
            </Card>
          )}

          {listing.type === "equipamento" && (
            <Card>
              <CardHeader title="Uso real do equipamento" />
              <div className="grid grid-cols-2 gap-4 p-5 sm:grid-cols-3">
                {[
                  { label: "Idade", value: `${listing.ageYears} anos`, icon: "ri-calendar-line" },
                  { label: "Exames realizados", value: listing.examCount.toLocaleString("pt-BR"), icon: "ri-scan-2-line" },
                  { label: "Status de manutenção", value: listing.maintenanceStatus, icon: "ri-tools-line" },
                ].map((s) => (
                  <div key={s.label} className="rounded-lg border border-background-200 bg-background-50 p-4">
                    <span className="flex h-8 w-8 items-center justify-center rounded-md bg-primary-100 text-primary-700">
                      <i className={`${s.icon} text-base`} />
                    </span>
                    <p className="mt-2 text-lg font-bold text-foreground-950">{s.value}</p>
                    <p className="text-xs text-foreground-500">{s.label}</p>
                  </div>
                ))}
              </div>
            </Card>
          )}
        </div>

        {/* Coluna lateral */}
        <div className="space-y-5">
          <Card>
            <div className="border-b border-background-200 px-5 py-4">
              <p className="text-xs text-foreground-500">Preço</p>
              <p className="mt-1 text-2xl font-bold text-primary-700">{formatCurrency(listing.price)}</p>
            </div>
            <div className="p-5">
              <button
                type="button"
                onClick={() => setInterest(true)}
                className="w-full whitespace-nowrap rounded-md bg-primary-500 px-4 py-2.5 text-sm font-semibold text-background-50 hover:bg-primary-600"
              >
                <i className="ri-hand-heart-line mr-1.5" /> Tenho interesse
              </button>
              {interest && (
                <p className="mt-3 rounded-md bg-emerald-50 px-3 py-2 text-xs text-emerald-700">
                  <i className="ri-checkbox-circle-line mr-1" /> Proposta de interesse enviada à clínica anunciante.
                </p>
              )}
              <p className="mt-3 text-center text-xs text-foreground-400">Proposta de negociação sem compromisso.</p>
            </div>
          </Card>

          <Card>
            <CardHeader title="Contato / Negociação" subtitle="Clínica anunciante" />
            <div className="space-y-3 p-5">
              <div className="flex items-center gap-2 text-sm text-foreground-700">
                <i className="ri-building-2-line text-foreground-400" /> {listing.unit}
              </div>
              <div className="flex items-center gap-2 text-sm text-foreground-700">
                <i className="ri-user-line text-foreground-400" /> {listing.contact.name}
              </div>
              <div className="flex items-center gap-2 text-sm text-foreground-700">
                <i className="ri-phone-line text-foreground-400" /> {listing.contact.phone}
              </div>
              <div className="flex items-center gap-2 text-sm text-foreground-700">
                <i className="ri-mail-line text-foreground-400" /> {listing.contact.email}
              </div>
            </div>
          </Card>
        </div>
      </div>
    </div>
  );
}