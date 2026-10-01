import { useState } from "react";
import { Link } from "react-router-dom";
import { CLINICAL_WORKSPACES, COMING_SOON_LABEL } from "@/lib/viewerWorkspaces";
import type { ClinicalWorkspaceGroup } from "@/types/imaging";

interface ClinicalWorkspacesSidebarProps {
  activeKey: string;
  onSelect: (key: string) => void;
}

/**
 * Sidebar esquerda com workspaces clínicos expansíveis.
 * Itens ainda não implementados ficam claramente disabled + "Coming soon".
 */
export default function ClinicalWorkspacesSidebar({
  activeKey,
  onSelect,
}: ClinicalWorkspacesSidebarProps) {
  const [collapsed, setCollapsed] = useState<Record<string, boolean>>({});

  const toggle = (key: ClinicalWorkspaceGroup) =>
    setCollapsed((prev) => ({ ...prev, [key]: !prev[key] }));

  return (
    <aside className="hidden w-60 shrink-0 flex-col border-r border-background-200 bg-background-50 xl:flex">
      <div className="border-b border-background-200 px-3 py-2.5">
        <p className="text-[10px] font-semibold uppercase tracking-wider text-foreground-400">
          Workspaces
        </p>
      </div>

      <nav className="flex-1 overflow-y-auto px-2 py-3">
        {CLINICAL_WORKSPACES.map((section) => {
          const isCollapsed = collapsed[section.key];
          return (
            <div key={section.key} className="mb-3">
              <button
                type="button"
                onClick={() => toggle(section.key)}
                className="flex w-full items-center gap-2 rounded-md px-2 py-1.5 text-left transition-colors hover:bg-background-100"
                aria-expanded={!isCollapsed}
              >
                <span className="flex h-5 w-5 items-center justify-center text-foreground-400">
                  <i className={`${section.icon} text-sm`} />
                </span>
                <span className="flex-1 text-[11px] font-semibold uppercase tracking-wider text-foreground-500">
                  {section.label}
                </span>
                <i
                  className={`ri-arrow-down-s-line text-foreground-400 transition-transform ${
                    isCollapsed ? "-rotate-90" : ""
                  }`}
                />
              </button>

              {!isCollapsed && (
                <ul className="mt-1 space-y-0.5">
                  {section.items.map((item) => {
                    const active = activeKey === item.key;

                    if (item.ready && item.route) {
                      return (
                        <li key={item.key}>
                          <Link
                            to={item.route}
                            className="flex items-center gap-2.5 rounded-md px-2.5 py-1.5 text-xs font-medium text-foreground-600 transition-colors hover:bg-background-100 hover:text-foreground-900"
                          >
                            <i className={`${item.icon} text-foreground-400`} />
                            <span className="whitespace-nowrap">{item.label}</span>
                            <i className="ri-arrow-right-up-line ml-auto text-foreground-300" />
                          </Link>
                        </li>
                      );
                    }

                    if (item.ready) {
                      return (
                        <li key={item.key}>
                          <button
                            type="button"
                            onClick={() => onSelect(item.key)}
                            className={`flex w-full items-center gap-2.5 rounded-md px-2.5 py-1.5 text-left text-xs font-medium transition-colors ${
                              active
                                ? "bg-primary-50 text-primary-700"
                                : "text-foreground-600 hover:bg-background-100 hover:text-foreground-900"
                            }`}
                          >
                            <i className={`${item.icon} ${active ? "text-primary-600" : "text-foreground-400"}`} />
                            <span className="whitespace-nowrap">{item.label}</span>
                          </button>
                        </li>
                      );
                    }

                    return (
                      <li key={item.key}>
                        <div
                          className="flex cursor-not-allowed items-center gap-2.5 rounded-md px-2.5 py-1.5 text-xs font-medium text-foreground-300"
                          title={`${item.label} — ${COMING_SOON_LABEL}`}
                          aria-disabled="true"
                        >
                          <i className={`${item.icon}`} />
                          <span className="whitespace-nowrap">{item.label}</span>
                          <span className="ml-auto rounded-full bg-background-100 px-1.5 py-0.5 text-[9px] font-semibold uppercase tracking-wide text-foreground-400">
                            {COMING_SOON_LABEL}
                          </span>
                        </div>
                      </li>
                    );
                  })}
                </ul>
              )}
            </div>
          );
        })}
      </nav>

      <div className="border-t border-background-200 px-3 py-2.5">
        <p className="text-[10px] leading-relaxed text-foreground-400">
          Análises clínicas quantitativas e RetiSync ainda não estão implementados nesta fundação.
        </p>
      </div>
    </aside>
  );
}