import { useMemo, useState } from "react";
import { Link } from "react-router-dom";
import PageHeader from "@/components/feature/PageHeader";
import Card from "@/components/base/Card";
import Badge from "@/components/base/Badge";
import { marketplaceListings } from "@/mocks/marketplace";

function formatCurrency(v: number) {
  return v.toLocaleString("pt-BR", { style: "currency", currency: "BRL", maximumFractionDigits: 0 });
}

const manufacturers = ["Todos", "TOPCON", "HEIDELBERG", "Haag-Streit", "Multi-fabricante"];
const modalities = ["Todos", "OCT", "Retinografia", "Angiografia", "Campo Visual", "Serviço"];
const conditions = ["Todas", "Novo", "Seminovo", "Usado", "Recondicionado"];

const priceRanges = [
  { label: "Todos", min: 0, max: Infinity },
  { label: "Até R$ 10 mil", min: 0, max: 10000 },
  { label: "R$ 10–100 mil", min: 10000, max: 100000 },
  { label: "R$ 100–300 mil", min: 100000, max: 300000 },
  { label: "Acima de R$ 300 mil", min: 300000, max: Infinity },
];

export default function Marketplace() {
  const [type, setType] = useState<"equipamentos" | "servicos">("equipamentos");
  const [manufacturer, setManufacturer] = useState("Todos");
  const [modality, setModality] = useState("Todos");
  const [condition, setCondition] = useState("Todas");
  const [priceRange, setPriceRange] = useState(0);

  const list = useMemo(
    () =>
      marketplaceListings.filter((l) => {
        if (type === "equipamentos" && l.type !== "equipamento") return false;
        if (type === "servicos" && l.type !== "servico") return false;
        if (manufacturer !== "Todos" && l.manufacturer !== manufacturer) return false;
        if (condition !== "Todas" && l.condition !== condition) return false;
        const range = priceRanges[priceRange];
        if (l.price < range.min || l.price > range.max) return false;
        return true;
      }),
    [type, manufacturer, modality, condition, priceRange]
  );

  return (
    <div className="mx-auto max-w-[1400px]">
      <PageHeader
        crumbs={[{ label: "Administração" }, { label: "Marketplace" }]}
        title="Marketplace de Equipamentos"
        subtitle="Compre e anuncie equipamentos oftalmológicos com histórico completo de uso"
        actions={
          <Link
            to="/marketplace/my"
            className="whitespace-nowrap rounded-md border border-background-200 bg-background-50 px-4 py-2 text-sm font-medium text-foreground-700 hover:bg-background-100"
          >
            <i className="ri-exchange-line mr-1.5" /> Minhas Transações
          </Link>
        }
      />

      {/* Abas */}
      <div className="mb-4 flex items-center gap-1 rounded-full border border-background-200 bg-background-50 p-1">
        {([
          ["equipamentos", "Equipamentos completos"],
          ["servicos", "Peças e Serviços"],
        ] as const).map(([key, label]) => (
          <button
            key={key}
            type="button"
            onClick={() => setType(key)}
            className={`whitespace-nowrap rounded-full px-4 py-1.5 text-sm font-medium ${
              type === key ? "bg-primary-500 text-background-50" : "text-foreground-600 hover:bg-background-100"
            }`}
          >
            {label}
          </button>
        ))}
      </div>

      {/* Filtros */}
      <div className="mb-5 flex flex-wrap items-center gap-2">
        {type === "equipamentos" && (
          <>
            <select
              value={manufacturer}
              onChange={(e) => setManufacturer(e.target.value)}
              className="rounded-md border border-background-200 bg-background-50 px-3 py-2 text-sm text-foreground-700 focus:outline-none"
            >
              {manufacturers.map((m) => (
                <option key={m}>{m}</option>
              ))}
            </select>
            <select
              value={modality}
              onChange={(e) => setModality(e.target.value)}
              className="rounded-md border border-background-200 bg-background-50 px-3 py-2 text-sm text-foreground-700 focus:outline-none"
            >
              {modalities.map((m) => (
                <option key={m}>{m}</option>
              ))}
            </select>
          </>
        )}
        <select
          value={condition}
          onChange={(e) => setCondition(e.target.value)}
          className="rounded-md border border-background-200 bg-background-50 px-3 py-2 text-sm text-foreground-700 focus:outline-none"
        >
          {conditions.map((c) => (
            <option key={c}>{c}</option>
          ))}
        </select>
        <select
          value={priceRange}
          onChange={(e) => setPriceRange(Number(e.target.value))}
          className="rounded-md border border-background-200 bg-background-50 px-3 py-2 text-sm text-foreground-700 focus:outline-none"
        >
          {priceRanges.map((r, i) => (
            <option key={r.label} value={i}>{r.label}</option>
          ))}
        </select>
      </div>

      {/* Cards */}
      <div className="grid grid-cols-1 gap-4 md:grid-cols-2 xl:grid-cols-3">
        {list.map((l) => (
          <Link
            key={l.id}
            to={`/marketplace/${l.id}`}
            className="group overflow-hidden rounded-lg border border-background-200 bg-background-50 transition-colors hover:border-primary-300"
          >
            <div className="relative h-44 overflow-hidden">
              <img src={l.photo} alt={`${l.manufacturer} ${l.model}`} className="h-full w-full object-cover transition-transform duration-300 group-hover:scale-105" />
              <span className="absolute left-3 top-3">
                <Badge tone={l.condition === "Novo" ? "success" : l.condition === "Seminovo" ? "accent" : "neutral"}>
                  {l.condition}
                </Badge>
              </span>
            </div>
            <div className="p-4">
              <div className="flex items-start justify-between gap-2">
                <div className="min-w-0">
                  <p className="truncate text-sm font-semibold text-foreground-950">{l.manufacturer} {l.model}</p>
                  <p className="mt-0.5 text-xs text-foreground-500">{l.location}</p>
                </div>
                <span className="shrink-0 text-sm font-bold text-primary-700">{formatCurrency(l.price)}</span>
              </div>

              {l.type === "equipamento" ? (
                <div className="mt-3 flex flex-wrap gap-x-4 gap-y-1 text-xs text-foreground-500">
                  <span className="flex items-center gap-1"><i className="ri-calendar-line" /> {l.ageYears} anos</span>
                  <span className="flex items-center gap-1"><i className="ri-scan-2-line" /> {l.examCount.toLocaleString("pt-BR")} exames</span>
                  <span className="flex items-center gap-1"><i className="ri-tools-line" /> {l.maintenanceStatus}</span>
                </div>
              ) : (
                <p className="mt-2 line-clamp-1 text-xs text-foreground-500">{l.serviceSubcategory}</p>
              )}

              <p className="mt-2 text-xs text-foreground-400">Anunciado por {l.unit}</p>
            </div>
          </Link>
        ))}
      </div>

      {list.length === 0 && (
        <Card className="py-12 text-center text-sm text-foreground-500">Nenhum anúncio corresponde aos filtros.</Card>
      )}
    </div>
  );
}