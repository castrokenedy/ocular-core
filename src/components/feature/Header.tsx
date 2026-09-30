import { useEffect, useRef, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { useTheme } from "@/hooks/useTheme";
import { useAuth } from "@/hooks/useAuth";

interface HeaderProps {
  onMenuClick: () => void;
}

const notifications = [
  { id: 1, icon: "ri-alert-line", tone: "text-amber-600", title: "Aviso de equipamento", desc: "CIRRUS 6000 — disco acima de 80%", time: "há 8 min" },
  { id: 2, icon: "ri-brain-line", tone: "text-accent-600", title: "Análise de IA concluída", desc: "Exame de OCT para Maria Oliveira", time: "há 22 min" },
  { id: 3, icon: "ri-time-line", tone: "text-primary-600", title: "RetiSync pronto", desc: "Alinhamento de follow-up para João Silva", time: "há 1 h" },
  { id: 4, icon: "ri-file-text-line", tone: "text-secondary-600", title: "Laudo aguardando assinatura", desc: "Dra. Costa — 3 laudos aguardando", time: "há 2 h" },
];

export default function Header({ onMenuClick }: HeaderProps) {
  const [notifOpen, setNotifOpen] = useState(false);
  const [userOpen, setUserOpen] = useState(false);
  const [searchOpen, setSearchOpen] = useState(false);
  const notifRef = useRef<HTMLDivElement>(null);
  const userRef = useRef<HTMLDivElement>(null);
  const { dark, toggle } = useTheme();
  const { user, profile, signOut } = useAuth();
  const navigate = useNavigate();

  const displayName = profile?.full_name || user?.email?.split("@")[0] || "Usuário";
  const initials = displayName
    .split(" ")
    .map((n) => n[0])
    .slice(0, 2)
    .join("")
    .toUpperCase();
  const roleLabel = profile?.role === "clinica" ? "Clínica" : "Oftalmologista";

  const handleLogout = async () => {
    setUserOpen(false);
    await signOut();
    navigate("/login", { replace: true });
  };

  useEffect(() => {
    function handleClick(e: MouseEvent) {
      if (notifRef.current && !notifRef.current.contains(e.target as Node)) setNotifOpen(false);
      if (userRef.current && !userRef.current.contains(e.target as Node)) setUserOpen(false);
    }
    document.addEventListener("mousedown", handleClick);
    return () => document.removeEventListener("mousedown", handleClick);
  }, []);

  return (
    <header className="sticky top-0 z-20 flex h-16 items-center gap-3 border-b border-background-200 bg-background-50/90 px-4 backdrop-blur md:px-6">
      {/* Menu (mobile) */}
      <button
        type="button"
        onClick={onMenuClick}
        className="flex h-9 w-9 items-center justify-center rounded-md text-foreground-600 hover:bg-background-100 lg:hidden"
        aria-label="Open menu"
      >
        <i className="ri-menu-line text-xl" />
      </button>

      {/* Global search */}
      <div className="relative flex-1 max-w-md">
        <div className="flex items-center gap-2 rounded-md border border-background-200 bg-background-100/60 px-3 py-2">
          <i className="ri-search-line text-sm text-foreground-400" />
          <input
            type="text"
            placeholder="Buscar pacientes, exames, imagens…"
            onFocus={() => setSearchOpen(true)}
            onBlur={() => setTimeout(() => setSearchOpen(false), 150)}
            className="w-full bg-transparent text-sm text-foreground-900 placeholder:text-foreground-400 focus:outline-none"
          />
          <kbd className="hidden rounded border border-background-300 bg-background-50 px-1.5 py-0.5 text-[10px] font-medium text-foreground-400 md:inline">
            ⌘K
          </kbd>
        </div>
        {searchOpen && (
          <div className="absolute left-0 right-0 top-full z-30 mt-1 overflow-hidden rounded-md border border-background-200 bg-background-50 shadow-sm">
            <p className="px-3 py-2 text-[11px] font-semibold uppercase tracking-wider text-foreground-400">
              Resultados rápidos
            </p>
            {["Maria Oliveira — Paciente", "OCT Mácula — Exame", "Laudo #R-1042 — Rascunho"].map((r) => (
              <button
                key={r}
                type="button"
                className="flex w-full items-center gap-2 px-3 py-2 text-left text-sm text-foreground-700 hover:bg-background-100"
              >
                <i className="ri-search-line text-sm text-foreground-400" />
                {r}
              </button>
            ))}
          </div>
        )}
      </div>

      <div className="ml-auto flex items-center gap-2">
        {/* Org status */}
        <div className="hidden items-center gap-2 rounded-md border border-background-200 bg-background-50 px-3 py-1.5 md:flex">
          <span className="h-2 w-2 rounded-full bg-emerald-500" />
          <span className="text-xs font-medium text-foreground-600">Retina Institute · SP</span>
        </div>

        {/* Theme toggle */}
        <button
          type="button"
          onClick={toggle}
          className="flex h-9 w-9 items-center justify-center rounded-md text-foreground-600 hover:bg-background-100"
          aria-label={dark ? "Ativar modo claro" : "Ativar tela escura"}
          title={dark ? "Modo claro" : "Tela escura"}
        >
          <i className={`text-xl ${dark ? "ri-sun-line" : "ri-moon-line"}`} />
        </button>

        {/* Notifications */}
        <div className="relative" ref={notifRef}>
          <button
            type="button"
            onClick={() => setNotifOpen((v) => !v)}
            className="relative flex h-9 w-9 items-center justify-center rounded-md text-foreground-600 hover:bg-background-100"
            aria-label="Notifications"
          >
            <i className="ri-notification-3-line text-xl" />
            <span className="absolute right-1.5 top-1.5 h-2 w-2 rounded-full bg-rose-500 ring-2 ring-background-50" />
          </button>
          {notifOpen && (
            <div className="absolute right-0 top-full z-30 mt-1 w-80 overflow-hidden rounded-md border border-background-200 bg-background-50 shadow-sm">
              <div className="flex items-center justify-between border-b border-background-200 px-4 py-3">
                <p className="text-sm font-semibold text-foreground-950">Notificações</p>
                <span className="rounded-full bg-primary-100 px-2 py-0.5 text-[11px] font-semibold text-primary-700">
                  4 novas
                </span>
              </div>
              <ul>
                {notifications.map((n) => (
                  <li key={n.id}>
                    <button
                      type="button"
                      className="flex w-full items-start gap-3 px-4 py-3 text-left hover:bg-background-100"
                    >
                      <span className={`mt-0.5 flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-background-100 ${n.tone}`}>
                        <i className={`${n.icon} text-base`} />
                      </span>
                      <div className="min-w-0">
                        <p className="text-sm font-medium text-foreground-800">{n.title}</p>
                        <p className="truncate text-xs text-foreground-500">{n.desc}</p>
                        <p className="mt-0.5 text-[11px] text-foreground-400">{n.time}</p>
                      </div>
                    </button>
                  </li>
                ))}
              </ul>
            </div>
          )}
        </div>

        {/* User */}
        <div className="relative" ref={userRef}>
          <button
            type="button"
            onClick={() => setUserOpen((v) => !v)}
            className="flex items-center gap-2 rounded-md px-1.5 py-1 hover:bg-background-100"
          >
            <span className="flex h-8 w-8 items-center justify-center rounded-full bg-gradient-to-br from-primary-500 to-accent-500 text-xs font-bold text-background-50">
              {initials}
            </span>
            <div className="hidden text-left leading-tight md:block">
              <p className="max-w-[140px] truncate text-xs font-semibold text-foreground-900">{displayName}</p>
              <p className="text-[11px] text-foreground-500">{roleLabel}</p>
            </div>
            <i className="ri-arrow-down-s-line text-sm text-foreground-400" />
          </button>
          {userOpen && (
            <div className="absolute right-0 top-full z-30 mt-1 w-56 overflow-hidden rounded-md border border-background-200 bg-background-50 shadow-sm">
              <Link
                to="/settings"
                className="flex w-full items-center gap-3 px-4 py-2.5 text-left text-sm text-foreground-700 hover:bg-background-100"
              >
                <i className="ri-user-line text-base text-foreground-400" />
                Perfil
              </Link>
              <Link
                to="/settings"
                className="flex w-full items-center gap-3 px-4 py-2.5 text-left text-sm text-foreground-700 hover:bg-background-100"
              >
                <i className="ri-settings-3-line text-base text-foreground-400" />
                Configurações
              </Link>
              <button
                type="button"
                onClick={handleLogout}
                className="flex w-full items-center gap-3 px-4 py-2.5 text-left text-sm text-foreground-700 hover:bg-background-100"
              >
                <i className="ri-logout-box-r-line text-base text-foreground-400" />
                Sair
              </button>
            </div>
          )}
        </div>
      </div>
    </header>
  );
}