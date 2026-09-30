import { useEffect, useState } from "react";
import {
  Area,
  AreaChart,
  CartesianGrid,
  Cell,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import Card, { CardHeader } from "@/components/base/Card";
import { supabase } from "@/lib/supabase";

interface VolumeRow {
  day: string;
  exams: number;
  reports: number;
}

interface ModRow {
  name: string;
  value: number;
  color: string;
}

const PALETTE = [
  "oklch(0.62 0.11 190)",
  "oklch(0.64 0.13 220)",
  "oklch(0.60 0.10 155)",
  "oklch(0.70 0.12 60)",
  "oklch(0.58 0.14 20)",
  "oklch(0.55 0.08 300)",
];

function dayKey(d: Date): string {
  return d.toISOString().slice(0, 10);
}

function shortLabel(d: Date): string {
  return d.toLocaleDateString("pt-BR", { weekday: "short" }).replace(".", "");
}

/**
 * Gráficos do Dashboard com dados agregados REAIS.
 * Sem dados suficientes, mostramos empty state — nunca métricas fictícias.
 */
export default function ChartsSection() {
  const [volume, setVolume] = useState<VolumeRow[]>([]);
  const [mods, setMods] = useState<ModRow[]>([]);
  const [totalExams, setTotalExams] = useState(0);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(false);

  const load = async () => {
    setLoading(true);
    setError(false);
    try {
      const days: Date[] = [];
      const base = new Date();
      base.setHours(0, 0, 0, 0);
      for (let i = 6; i >= 0; i -= 1) {
        const d = new Date(base);
        d.setDate(base.getDate() - i);
        days.push(d);
      }
      const sinceIso = days[0].toISOString();

      const [examsRes, reportsRes] = await Promise.all([
        supabase.from("exams").select("created_at, performed_at, modality").gte("created_at", sinceIso),
        supabase.from("reports").select("created_at").gte("created_at", sinceIso),
      ]);
      if (examsRes.error) throw examsRes.error;
      if (reportsRes.error) throw reportsRes.error;

      const exams = examsRes.data ?? [];
      const reports = reportsRes.data ?? [];

      const volMap = new Map<string, { exams: number; reports: number }>();
      days.forEach((d) => volMap.set(dayKey(d), { exams: 0, reports: 0 }));

      exams.forEach((e) => {
        const at = (e.performed_at as string | null) ?? (e.created_at as string | null);
        if (!at) return;
        const bucket = volMap.get(at.slice(0, 10));
        if (bucket) bucket.exams += 1;
      });
      reports.forEach((r) => {
        const at = r.created_at as string | null;
        if (!at) return;
        const bucket = volMap.get(at.slice(0, 10));
        if (bucket) bucket.reports += 1;
      });

      setVolume(
        days.map((d) => {
          const bucket = volMap.get(dayKey(d)) ?? { exams: 0, reports: 0 };
          return { day: shortLabel(d), exams: bucket.exams, reports: bucket.reports };
        })
      );

      const modCount = new Map<string, number>();
      exams.forEach((e) => {
        const key = (e.modality as string | null) || "Outro";
        modCount.set(key, (modCount.get(key) ?? 0) + 1);
      });
      const total = exams.length;
      setTotalExams(total);
      const list = Array.from(modCount.entries())
        .sort((a, b) => b[1] - a[1])
        .slice(0, 6);
      setMods(
        list.map(([name, count], i) => ({
          name,
          value: total ? Math.round((count / total) * 100) : 0,
          color: PALETTE[i % PALETTE.length],
        }))
      );
    } catch {
      setError(true);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  if (loading) {
    return (
      <div className="grid grid-cols-1 gap-4 lg:grid-cols-3">
        <div className="h-80 animate-pulse rounded-lg border border-background-200 bg-background-100 lg:col-span-2" />
        <div className="h-80 animate-pulse rounded-lg border border-background-200 bg-background-100" />
      </div>
    );
  }

  if (error) {
    return (
      <Card className="flex flex-col items-center justify-center px-5 py-14 text-center">
        <p className="text-sm text-foreground-600">Não foi possível carregar os gráficos.</p>
        <button
          type="button"
          onClick={load}
          className="mt-3 whitespace-nowrap rounded-md bg-primary-500 px-4 py-2 text-sm font-semibold text-background-50 hover:bg-primary-600"
        >
          Tentar novamente
        </button>
      </Card>
    );
  }

  return (
    <div className="grid grid-cols-1 gap-4 lg:grid-cols-3">
      {/* Exam volume */}
      <Card className="lg:col-span-2">
        <CardHeader title="Exames por período" subtitle="Últimos 7 dias · todas as modalidades" />
        <div className="h-80 px-3 py-4">
          {totalExams === 0 ? (
            <div className="flex h-full flex-col items-center justify-center text-center">
              <i className="ri-bar-chart-line text-3xl text-foreground-300" />
              <p className="mt-2 text-sm text-foreground-500">Sem exames registrados nos últimos 7 dias.</p>
            </div>
          ) : (
            <ResponsiveContainer width="100%" height="100%">
              <AreaChart data={volume} margin={{ top: 10, right: 16, left: -16, bottom: 0 }}>
                <defs>
                  <linearGradient id="examsGrad" x1="0" y1="0" x2="0" y2="1">
                    <stop offset="0%" stopColor="oklch(0.62 0.11 190)" stopOpacity={0.28} />
                    <stop offset="100%" stopColor="oklch(0.62 0.11 190)" stopOpacity={0} />
                  </linearGradient>
                </defs>
                <CartesianGrid strokeDasharray="3 3" stroke="oklch(var(--background-200))" vertical={false} />
                <XAxis
                  dataKey="day"
                  tick={{ fontSize: 12, fill: "oklch(var(--foreground-400))" }}
                  axisLine={false}
                  tickLine={false}
                />
                <YAxis
                  allowDecimals={false}
                  tick={{ fontSize: 12, fill: "oklch(var(--foreground-400))" }}
                  axisLine={false}
                  tickLine={false}
                />
                <Tooltip
                  cursor={{ stroke: "oklch(var(--background-300))" }}
                  contentStyle={{
                    borderRadius: 8,
                    border: "1px solid oklch(var(--background-200))",
                    background: "oklch(var(--background-50))",
                    fontSize: 12,
                  }}
                />
                <Area
                  type="monotone"
                  dataKey="exams"
                  name="Exames"
                  stroke="oklch(0.62 0.11 190)"
                  strokeWidth={2.5}
                  fill="url(#examsGrad)"
                />
                <Area
                  type="monotone"
                  dataKey="reports"
                  name="Laudos"
                  stroke="oklch(0.64 0.13 220)"
                  strokeWidth={2}
                  fill="none"
                  strokeDasharray="5 4"
                />
              </AreaChart>
            </ResponsiveContainer>
          )}
        </div>
      </Card>

      {/* Modality distribution */}
      <Card>
        <CardHeader title="Por modalidade" subtitle="Distribuição de exames" />
        {mods.length === 0 ? (
          <div className="flex h-80 flex-col items-center justify-center px-5 text-center">
            <i className="ri-pie-chart-line text-3xl text-foreground-300" />
            <p className="mt-2 text-sm text-foreground-500">Sem dados de modalidade.</p>
          </div>
        ) : (
          <>
            <div className="h-52 px-3 py-2">
              <ResponsiveContainer width="100%" height="100%">
                <PieChart>
                  <Pie
                    data={mods}
                    dataKey="value"
                    nameKey="name"
                    cx="50%"
                    cy="50%"
                    innerRadius={52}
                    outerRadius={78}
                    paddingAngle={2}
                    stroke="none"
                  >
                    {mods.map((entry) => (
                      <Cell key={entry.name} fill={entry.color} />
                    ))}
                  </Pie>
                  <Tooltip
                    contentStyle={{
                      borderRadius: 8,
                      border: "1px solid oklch(var(--background-200))",
                      background: "oklch(var(--background-50))",
                      fontSize: 12,
                    }}
                  />
                </PieChart>
              </ResponsiveContainer>
            </div>
            <ul className="space-y-2 px-5 pb-4">
              {mods.map((m) => (
                <li key={m.name} className="flex items-center justify-between text-xs">
                  <span className="flex items-center gap-2 text-foreground-600">
                    <span className="h-2.5 w-2.5 rounded-sm" style={{ backgroundColor: m.color }} />
                    {m.name}
                  </span>
                  <span className="font-semibold text-foreground-900">{m.value}%</span>
                </li>
              ))}
            </ul>
          </>
        )}
      </Card>
    </div>
  );
}