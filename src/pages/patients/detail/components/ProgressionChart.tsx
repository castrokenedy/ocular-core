import { useEffect, useState } from "react";
import {
  CartesianGrid,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import Card, { CardHeader } from "@/components/base/Card";
import { supabase } from "@/lib/supabase";

interface TrendRow {
  id: number;
  date: string | null;
  cmt: number | null;
  rnfl: number | null;
  iop: number | null;
}

const metrics = [
  { key: "cmt" as const, label: "EMC", full: "Espessura Macular Central", unit: "µm", color: "oklch(0.620 0.110 190)" },
  { key: "rnfl" as const, label: "CFNR", full: "Camada de Fibras Nervosas", unit: "µm", color: "oklch(0.640 0.130 220)" },
  { key: "iop" as const, label: "PIO", full: "Pressão Intraocular", unit: "mmHg", color: "oklch(0.580 0.015 260)" },
];

export default function ProgressionChart() {
  const [rows, setRows] = useState<TrendRow[]>([]);
  const [loading, setLoading] = useState(true);
  const [active, setActive] = useState<"cmt" | "rnfl" | "iop">("cmt");

  useEffect(() => {
    let mounted = true;
    supabase
      .from("progression_trends")
      .select("*")
      .order("id", { ascending: true })
      .limit(24)
      .then(({ data }) => {
        if (mounted) setRows((data as TrendRow[]) ?? []);
      })
      .catch(() => {})
      .finally(() => {
        if (mounted) setLoading(false);
      });
    return () => {
      mounted = false;
    };
  }, []);

  const metric = metrics.find((m) => m.key === active) ?? metrics[0];
  const data = rows.filter((r) => r[active] != null);

  return (
    <Card>
      <CardHeader title="Progressão da Doença" subtitle="Tendência longitudinal entre as visitas" />
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-background-100 px-5 py-3">
        <div className="inline-flex items-center rounded-full border border-background-200 bg-background-100 p-1">
          {metrics.map((m) => (
            <button
              key={m.key}
              type="button"
              onClick={() => setActive(m.key)}
              className={`whitespace-nowrap rounded-full px-3.5 py-1.5 text-xs font-semibold transition-colors ${
                active === m.key ? "bg-background-50 text-foreground-900" : "text-foreground-500 hover:text-foreground-800"
              }`}
            >
              {m.label}
            </button>
          ))}
        </div>
      </div>

      <div className="h-60 px-3 py-4">
        {loading ? (
          <div className="h-full animate-pulse rounded-lg bg-background-100" />
        ) : data.length === 0 ? (
          <div className="flex h-full flex-col items-center justify-center text-center">
            <i className="ri-line-chart-line text-3xl text-foreground-300" />
            <p className="mt-2 text-sm text-foreground-500">Sem dados de progressão suficientes.</p>
          </div>
        ) : (
          <ResponsiveContainer width="100%" height="100%">
            <LineChart data={data} margin={{ top: 10, right: 16, left: -8, bottom: 0 }}>
              <CartesianGrid strokeDasharray="3 3" stroke="oklch(var(--background-200))" vertical={false} />
              <XAxis
                dataKey="date"
                tick={{ fontSize: 12, fill: "oklch(var(--foreground-400))" }}
                axisLine={false}
                tickLine={false}
                interval="preserveStartEnd"
              />
              <YAxis
                domain={["auto", "auto"]}
                tick={{ fontSize: 12, fill: "oklch(var(--foreground-400))" }}
                axisLine={false}
                tickLine={false}
                width={40}
              />
              <Tooltip
                contentStyle={{
                  borderRadius: 8,
                  border: "1px solid oklch(var(--background-200))",
                  background: "oklch(var(--background-50))",
                  fontSize: 12,
                }}
                formatter={(value) => [`${value} ${metric.unit}`, metric.full]}
              />
              <Line
                type="monotone"
                dataKey={active}
                stroke={metric.color}
                strokeWidth={2.5}
                dot={{ r: 3, fill: metric.color, strokeWidth: 0 }}
                activeDot={{ r: 5, strokeWidth: 0 }}
              />
            </LineChart>
          </ResponsiveContainer>
        )}
      </div>
    </Card>
  );
}