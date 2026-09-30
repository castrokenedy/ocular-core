import type { ReactNode } from "react";
import { Link } from "react-router-dom";
import Card from "./Card";

interface StatCardProps {
  label: string;
  value: ReactNode;
  icon: string;
  tone: "primary" | "accent" | "success" | "warning" | "danger" | "secondary";
  hint?: string;
  to?: string;
}

const toneStyles: Record<StatCardProps["tone"], string> = {
  primary: "bg-primary-100 text-primary-700",
  accent: "bg-accent-100 text-accent-700",
  success: "bg-emerald-100 text-emerald-700",
  warning: "bg-amber-100 text-amber-700",
  danger: "bg-rose-100 text-rose-700",
  secondary: "bg-secondary-100 text-secondary-700",
};

export default function StatCard({ label, value, icon, tone, hint, to }: StatCardProps) {
  const content = (
    <Card className={`p-5 ${to ? "cursor-pointer transition-shadow hover:shadow-sm" : ""}`}>
      <div className="flex items-start justify-between">
        <div className="min-w-0">
          <p className="text-xs font-medium text-foreground-500">{label}</p>
          <p className="mt-2 text-2xl font-bold text-foreground-950 font-heading">{value}</p>
          {hint && <p className="mt-1 text-xs text-foreground-500">{hint}</p>}
        </div>
        <div className={`flex h-10 w-10 shrink-0 items-center justify-center rounded-lg ${toneStyles[tone]}`}>
          <i className={`${icon} text-lg`} />
        </div>
      </div>
    </Card>
  );

  if (to) {
    return (
      <Link to={to} className="block no-underline">
        {content}
      </Link>
    );
  }

  return content;
}