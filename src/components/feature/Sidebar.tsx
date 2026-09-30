import { NavLink } from "react-router-dom";

interface NavItem {
  label: string;
  icon: string;
  path: string;
}

interface NavSection {
  title: string;
  items: NavItem[];
}

const sections: NavSection[] = [
  {
    title: "Visão Geral",
    items: [{ label: "Painel", icon: "ri-dashboard-3-line", path: "/dashboard" }],
  },
  {
    title: "Clínico",
    items: [
      { label: "Pacientes", icon: "ri-user-heart-line", path: "/patients" },
      { label: "Fila de Trabalho", icon: "ri-list-check-3", path: "/work-queue" },
      { label: "Imagens", icon: "ri-image-2-line", path: "/images" },
      { label: "Laudos", icon: "ri-file-text-line", path: "/reports" },
      { label: "Segunda Opinião", icon: "ri-question-answer-line", path: "/second-opinion" },
      { label: "Médicos Parceiros", icon: "ri-user-shared-line", path: "/partner-doctors" },
    ],
  },
  {
    title: "Integração",
    items: [
      { label: "Equipamentos", icon: "ri-cpu-line", path: "/devices" },
      { label: "Conectores", icon: "ri-router-line", path: "/connectors" },
      { label: "RetiSync", icon: "ri-time-line", path: "/retisync" },
      { label: "Ocular AI", icon: "ri-brain-line", path: "/ocular-ai" },
    ],
  },
  {
    title: "Administração",
    items: [
      { label: "Organizações", icon: "ri-building-2-line", path: "/organizations" },
      { label: "Integrações", icon: "ri-plug-line", path: "/integrations" },
      { label: "Modelos de Laudo", icon: "ri-file-copy-line", path: "/report-templates" },
      { label: "Marketplace", icon: "ri-store-2-line", path: "/marketplace" },
      { label: "Configurações", icon: "ri-settings-3-line", path: "/settings" },
    ],
  },
];

interface SidebarProps {
  open: boolean;
  onClose: () => void;
}

export default function Sidebar({ open, onClose }: SidebarProps) {
  return (
    <>
      {/* Mobile overlay */}
      {open && (
        <div
          className="fixed inset-0 z-30 bg-foreground-950/30 lg:hidden"
          onClick={onClose}
          aria-hidden="true"
        />
      )}

      <aside
        className={`fixed inset-y-0 left-0 z-40 flex w-64 flex-col border-r border-background-200 bg-background-50 transition-transform duration-200 lg:translate-x-0 ${
          open ? "translate-x-0" : "-translate-x-full"
        }`}
      >
        {/* Brand */}
        <div className="flex h-16 items-center gap-3 border-b border-background-200 px-5">
          <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-primary-500 text-background-50">
            <i className="ri-eye-line text-lg" />
          </div>
          <div className="leading-tight">
            <p className="font-heading text-base font-bold tracking-tight text-foreground-950">
              OCULAR
            </p>
            <p className="text-[10px] font-medium uppercase tracking-widest text-foreground-400">
              Núcleo Clínico
            </p>
          </div>
        </div>

        {/* Nav */}
        <nav className="flex-1 overflow-y-auto px-3 py-4">
          {sections.map((section) => (
            <div key={section.title} className="mb-5">
              <p className="px-3 pb-2 text-[11px] font-semibold uppercase tracking-wider text-foreground-400">
                {section.title}
              </p>
              <ul className="space-y-0.5">
                {section.items.map((item) => (
                  <li key={item.path}>
                    <NavLink
                      to={item.path}
                      end={item.path === "/dashboard"}
                      onClick={onClose}
                      className={({ isActive }) =>
                        `group flex items-center gap-3 rounded-md px-3 py-2 text-sm font-medium transition-colors ${
                          isActive
                            ? "bg-primary-50 text-primary-700"
                            : "text-foreground-600 hover:bg-background-100 hover:text-foreground-900"
                        }`
                      }
                    >
                      {({ isActive }) => (
                        <>
                          <span
                            className={`flex h-6 w-6 items-center justify-center ${
                              isActive ? "text-primary-600" : "text-foreground-400 group-hover:text-foreground-600"
                            }`}
                          >
                            <i className={`${item.icon} text-base`} />
                          </span>
                          <span className="whitespace-nowrap">{item.label}</span>
                        </>
                      )}
                    </NavLink>
                  </li>
                ))}
              </ul>
            </div>
          ))}
        </nav>

        {/* Footer */}
        <div className="border-t border-background-200 p-4">
          <div className="flex items-center gap-3 rounded-md bg-background-100 px-3 py-2.5">
            <span className="flex h-8 w-8 items-center justify-center rounded-full bg-accent-100 text-accent-700">
              <i className="ri-shield-check-line text-base" />
            </span>
            <div className="min-w-0 leading-tight">
              <p className="truncate text-xs font-semibold text-foreground-800">v0.1.0 MVP</p>
              <p className="text-[11px] text-foreground-500">Sistema operacional</p>
            </div>
          </div>
        </div>
      </aside>
    </>
  );
}