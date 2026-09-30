import { useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import PageHeader from "@/components/feature/PageHeader";
import Card, { CardHeader } from "@/components/base/Card";
import { devices } from "@/mocks/devices";

export default function MarketplaceAnnounce() {
  const { deviceId } = useParams();
  const navigate = useNavigate();
  const device = devices.find((d) => d.id === deviceId);

  const [price, setPrice] = useState("185000");
  const [condition, setCondition] = useState("Seminovo");
  const [description, setDescription] = useState(
    device
      ? `${device.manufacturer} ${device.model} em excelente estado, com histórico completo de manutenção e uso.`
      : ""
  );
  const [done, setDone] = useState(false);

  if (!device) {
    return (
      <div className="mx-auto max-w-[1000px]">
        <PageHeader crumbs={[{ label: "Equipamentos", to: "/devices" }, { label: "Equipamento não encontrado" }]} title="Equipamento não encontrado" />
        <Card className="p-10 text-center">
          <p className="text-sm text-foreground-500">O equipamento solicitado não existe.</p>
          <Link to="/devices" className="mt-3 inline-block text-sm font-medium text-primary-600 hover:text-primary-700">
            Voltar para equipamentos
          </Link>
        </Card>
      </div>
    );
  }

  function publish() {
    setDone(true);
    setTimeout(() => navigate("/marketplace"), 1600);
  }

  return (
    <div className="mx-auto max-w-[1000px]">
      <PageHeader
        crumbs={[{ label: "Administração" }, { label: "Marketplace", to: "/marketplace" }, { label: "Anunciar" }]}
        title="Anunciar no Marketplace"
        subtitle="Dados pré-preenchidos a partir do cadastro do equipamento"
      />

      {done ? (
        <Card className="p-12 text-center">
          <i className="ri-checkbox-circle-line text-4xl text-emerald-500" />
          <h2 className="mt-3 font-heading text-lg font-bold text-foreground-950">Anúncio publicado</h2>
          <p className="mt-1 text-sm text-foreground-500">Seu anúncio foi publicado no Marketplace.</p>
        </Card>
      ) : (
        <div className="grid grid-cols-1 gap-5 lg:grid-cols-3">
          <div className="space-y-5 lg:col-span-2">
            <Card>
              <CardHeader title="Dados do equipamento" subtitle="Preenchidos automaticamente (somente leitura)" />
              <div className="grid grid-cols-2 gap-4 p-5 sm:grid-cols-3">
                {[
                  { label: "Fabricante", value: device.manufacturer },
                  { label: "Modelo", value: device.model },
                  { label: "Número de série", value: device.serial, mono: true },
                  { label: "Integração", value: device.integration },
                  { label: "Unidade", value: device.unit },
                  { label: "Manutenção", value: device.maintenance },
                  { label: "Exames realizados", value: "48.210" },
                  { label: "Idade", value: "3 anos" },
                ].map((f) => (
                  <div key={f.label}>
                    <p className="text-xs text-foreground-500">{f.label}</p>
                    <p className={`mt-0.5 text-sm font-medium text-foreground-900 ${f.mono ? "font-mono text-xs" : ""}`}>{f.value}</p>
                  </div>
                ))}
              </div>
            </Card>

            <Card>
              <CardHeader title="Detalhes do anúncio" subtitle="Ajuste as informações que o comprador verá" />
              <div className="space-y-4 p-5">
                <div className="grid grid-cols-2 gap-4">
                  <div>
                    <label className="mb-1 block text-sm font-semibold text-foreground-700">Preço (R$)</label>
                    <input
                      type="text"
                      value={price}
                      onChange={(e) => setPrice(e.target.value)}
                      className="w-full rounded-md border border-background-200 bg-background-50 px-3 py-2 text-sm text-foreground-900 focus:border-primary-400 focus:outline-none"
                    />
                  </div>
                  <div>
                    <label className="mb-1 block text-sm font-semibold text-foreground-700">Condição</label>
                    <select
                      value={condition}
                      onChange={(e) => setCondition(e.target.value)}
                      className="w-full rounded-md border border-background-200 bg-background-50 px-3 py-2 text-sm text-foreground-900 focus:border-primary-400 focus:outline-none"
                    >
                      <option>Novo</option>
                      <option>Seminovo</option>
                      <option>Usado</option>
                      <option>Recondicionado</option>
                    </select>
                  </div>
                </div>

                <div>
                  <label className="mb-1 block text-sm font-semibold text-foreground-700">Descrição</label>
                  <textarea
                    value={description}
                    onChange={(e) => setDescription(e.target.value)}
                    rows={4}
                    maxLength={500}
                    className="w-full resize-none rounded-md border border-background-200 bg-background-50 p-3 text-sm leading-relaxed text-foreground-900 focus:border-primary-400 focus:outline-none"
                  />
                  <p className="mt-1 text-right text-[11px] text-foreground-400">{description.length}/500 caracteres</p>
                </div>

                <div>
                  <label className="mb-1 block text-sm font-semibold text-foreground-700">Fotos</label>
                  <div className="flex items-center justify-center rounded-lg border-2 border-dashed border-background-300 bg-background-50 p-6 text-center">
                    <div>
                      <i className="ri-image-add-line text-2xl text-foreground-400" />
                      <p className="mt-2 text-sm text-foreground-500">Arraste fotos ou clique para enviar</p>
                      <p className="text-xs text-foreground-400">O histórico de manutenção e uso acompanha o anúncio automaticamente.</p>
                    </div>
                  </div>
                </div>
              </div>
            </Card>
          </div>

          <Card className="h-fit">
            <CardHeader title="Resumo" />
            <div className="space-y-3 p-5">
              <div className="flex justify-between text-sm">
                <span className="text-foreground-500">Equipamento</span>
                <span className="font-medium text-foreground-900">{device.manufacturer} {device.model}</span>
              </div>
              <div className="flex justify-between text-sm">
                <span className="text-foreground-500">Condição</span>
                <span className="font-medium text-foreground-900">{condition}</span>
              </div>
              <div className="flex justify-between border-t border-background-200 pt-3 text-sm">
                <span className="text-foreground-500">Preço</span>
                <span className="text-base font-bold text-primary-700">
                  {Number(price || 0).toLocaleString("pt-BR", { style: "currency", currency: "BRL", maximumFractionDigits: 0 })}
                </span>
              </div>
              <div className="flex gap-2 pt-2">
                <Link
                  to="/devices"
                  className="flex-1 whitespace-nowrap rounded-md border border-background-200 px-4 py-2 text-center text-sm font-medium text-foreground-700 hover:bg-background-100"
                >
                  Cancelar
                </Link>
                <button
                  type="button"
                  onClick={publish}
                  className="flex-1 whitespace-nowrap rounded-md bg-primary-500 px-4 py-2 text-sm font-semibold text-background-50 hover:bg-primary-600"
                >
                  Publicar anúncio
                </button>
              </div>
            </div>
          </Card>
        </div>
      )}
    </div>
  );
}