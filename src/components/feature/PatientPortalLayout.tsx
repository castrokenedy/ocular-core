import { useState } from "react";
import { NavLink, Outlet, Link } from "react-router-dom";
import { portalPatient } from "@/mocks/patientPortal";

const navItems = [
  { label: "Início", icon: "ri-home-5-line", path: "/portal/home", end: true },
  { label: "Meus Exames", icon: "ri-scan-2-line", path: "/portal/exams" },
  { label: "Meus Laudos", icon: "ri-file-text-line", path: "/portal/reports" },
  { label: "Histórico", icon: "ri-history-line", path: "/portal/history" },
  { label: "Compartilhamentos", icon: "ri-shield-user-line", path: "/portal/shares" },
  { label: "Solicitações", icon: "ri-question-answer-line", path: "/portal/requests" },
];

export default function PatientPortalLayout() {
  const [menuOpen, setMenuOpen] = useState(false);

  return (
    <div className="min-h-screen bg-background-100">
      {/* Header acolhedor */}
      <header className="sticky top-0 z-20 border-b border-background-200 bg-background-50/90 backdrop-blur">
        <div className="mx-auto flex h-16 max-w-[1100px] items-center gap-4 px-4 md:px-6">
          <Link to="/portal/home" className="flex items-center gap-2.5">
            <span className="flex h-9 w-9 items-center justify-center rounded-xl bg-gradient-to-br from-primary-500 to-accent-500 text-background-50">
              <i className="ri-eye-line text-lg" />
            </span>
            <span className="leading-tight">
              <span className="block font-heading text-base font-bold tracking-tight text-foreground-950">OCULAR</span>
              <span className="block text-[10px] font-medium uppercase tracking-widest text-foreground-400">Portal do Paciente</span>
            </span>
          </Link>

          <nav className="ml-auto hidden items-center gap-1 lg:flex">
            {navItems.map((item) => (
              <NavLink
                key={item.path}
                to={item.path}
                end={item.end}
                className={({ isActive }) =>
                  `whitespace-nowrap rounded-full px-4 py-2 text-sm font-medium transition-colors ${
                    isActive ? "bg-primary-100 text-primary-700" : "text-foreground-600 hover:bg-background-100 hover:text-foreground-900"
                  }`
                }
              >
                {item.label}
              </NavLink>
            ))}
          </nav>

          <div className="ml-auto flex items-center gap-2 lg:ml-0">
            <div className="hidden items-center gap-2 rounded-full border border-background-200 bg-background-50 px-3 py-1.5 sm:flex">
              <span className="flex h-7 w-7 items-center justify-center rounded-full bg-gradient-to-br from-primary-500 to-accent-500 text-xs font-bold text-background-50">
                {portalPatient.name.split(" ").map((n) => n[0]).slice(0, 2).join("")}
              </span>
              <span className="text-xs font-medium text-foreground-700">{portalPatient.name.split(" ")[0]}</span>
            </div>
            <button
              type="button"
              onClick={() => setMenuOpen((v) => !v)}
              className="flex h-9 w-9 items-center justify-center rounded-md text-foreground-600 hover:bg-background-100 lg:hidden"
              aria-label="Menu"
            >
              <i className="ri-menu-line text-xl" />
            </button>
          </div>
        </div>

        {/* Menu mobile */}
        {menuOpen && (
          <nav className="border-t border-background-200 bg-background-50 px-4 py-2 lg:hidden">
            {navItems.map((item) => (
              <NavLink
                key={item.path}
                to={item.path}
                end={item.end}
                onClick={() => setMenuOpen(false)}
                className={({ isActive }) =>
                  `flex items-center gap-3 rounded-md px-3 py-2.5 text-sm font-medium ${
                    isActive ? "bg-primary-100 text-primary-700" : "text-foreground-600 hover:bg-background-100"
                  }`
                }
              >
                <i className={`${item.icon} text-base`} />
                {item.label}
              </NavLink>
            ))}
          </nav>
        )}
      </header>

      <main className="mx-auto max-w-[1100px] px-4 py-6 md:px-6 md:py-8">
        <Outlet />
      </main>

      {/* Rodapé simples */}
      <footer className="border-t border-background-200 bg-background-50">
        <div className="mx-auto flex max-w-[1100px] flex-col items-center justify-between gap-2 px-4 py-6 text-xs text-foreground-400 sm:flex-row md:px-6">
          <span>OCULAR — Portal do Paciente</span>
          <span>Dúvidas? Fale com a sua clínica: Retina Institute · (11) 3456-7890</span>
        </div>
      </footer>
    </div>
  );
}