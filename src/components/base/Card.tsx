import type { ReactNode } from "react";

interface CardProps {
  children: ReactNode;
  className?: string;
}

export default function Card({ children, className = "" }: CardProps) {
  return (
    <div className={`rounded-lg border border-background-200 bg-background-50 ${className}`}>
      {children}
    </div>
  );
}

interface CardHeaderProps {
  title: ReactNode;
  subtitle?: ReactNode;
  action?: ReactNode;
}

export function CardHeader({ title, subtitle, action }: CardHeaderProps) {
  return (
    <div className="flex items-start justify-between gap-4 border-b border-background-200 px-5 py-4">
      <div>
        <h3 className="text-sm font-semibold text-foreground-950">{title}</h3>
        {subtitle && <p className="mt-0.5 text-xs text-foreground-500">{subtitle}</p>}
      </div>
      {action}
    </div>
  );
}