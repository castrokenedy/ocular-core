import type { ReactNode } from "react";
import { Link } from "react-router-dom";

interface Crumb {
  label: string;
  to?: string;
}

interface PageHeaderProps {
  crumbs: Crumb[];
  title: string;
  subtitle?: string;
  actions?: ReactNode;
}

export default function PageHeader({ crumbs, title, subtitle, actions }: PageHeaderProps) {
  return (
    <div className="mb-6 flex flex-col gap-3 sm:flex-row sm:items-end sm:justify-between">
      <div>
        {crumbs.length > 0 && (
          <nav className="mb-1.5 flex items-center gap-1 text-xs text-foreground-400">
            {crumbs.map((c, i) => (
              <span key={i} className="flex items-center gap-1">
                {i > 0 && <i className="ri-arrow-right-s-line" />}
                {c.to ? (
                  <Link to={c.to} className="text-foreground-500 hover:text-primary-600">
                    {c.label}
                  </Link>
                ) : (
                  <span className="text-foreground-600">{c.label}</span>
                )}
              </span>
            ))}
          </nav>
        )}
        <h1 className="text-2xl font-bold text-foreground-950">{title}</h1>
        {subtitle && <p className="mt-1 text-sm text-foreground-500">{subtitle}</p>}
      </div>
      {actions && <div className="flex flex-wrap items-center gap-2">{actions}</div>}
    </div>
  );
}