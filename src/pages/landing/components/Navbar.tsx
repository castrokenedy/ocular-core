import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { useDemoModal } from "@/pages/landing/components/DemoModal";

const links = [
  { label: "Plataforma", href: "#plataforma" },
  { label: "Recursos", href: "#recursos" },
  { label: "Como funciona", href: "#como-funciona" },
  { label: "Integrações", href: "#integracoes" },
  { label: "Ecossistema", href: "#ecossistema" },
];

export default function Navbar() {
  const [scrolled, setScrolled] = useState(false);
  const [open, setOpen] = useState(false);
  const { openDemo } = useDemoModal();

  useEffect(() => {
    const onScroll = () => setScrolled(window.scrollY > 24);
    onScroll();
    window.addEventListener("scroll", onScroll);
    return () => window.removeEventListener("scroll", onScroll);
  }, []);

  const light = !scrolled && !open;

  return (
    <header
      className={`fixed inset-x-0 top-0 z-50 transition-all duration-200 ${
        scrolled || open
          ? "border-b border-background-200 bg-background-50/90 backdrop-blur"
          : "bg-transparent"
      }`}
    >
      <nav className="mx-auto flex h-16 w-full items-center justify-between px-4 md:px-6 lg:px-8">
        <Link to="/" className="flex items-center gap-2.5">
          <span
            className={`flex h-9 w-9 items-center justify-center rounded-lg ${
              light ? "bg-background-50/15 text-background-50 backdrop-blur" : "bg-primary-500 text-background-50"
            }`}
          >
            <i className="ri-eye-line text-lg" />
          </span>
          <span
            className={`font-heading text-lg font-bold tracking-tight ${
              light ? "text-background-50" : "text-foreground-950"
            }`}
          >
            OCULAR
          </span>
        </Link>

        <div className="hidden items-center gap-7 md:flex">
          {links.map((l) => (
            <a
              key={l.href}
              href={l.href}
              className={`whitespace-nowrap text-sm font-medium transition-colors ${
                light ? "text-background-50/80 hover:text-background-50" : "text-foreground-600 hover:text-foreground-950"
              }`}
            >
              {l.label}
            </a>
          ))}
        </div>

        <div className="hidden items-center gap-2 md:flex">
          <Link
            to="/login"
            className={`whitespace-nowrap rounded-md px-4 py-2 text-sm font-semibold transition-colors ${
              light ? "text-background-50 hover:bg-background-50/10" : "text-foreground-700 hover:bg-background-100"
            }`}
          >
            Entrar
          </Link>
          <button
            type="button"
            onClick={openDemo}
            className="whitespace-nowrap rounded-md bg-primary-500 px-4 py-2 text-sm font-semibold text-background-50 hover:bg-primary-600"
          >
            Solicitar demonstração
          </button>
        </div>

        <button
          type="button"
          onClick={() => setOpen((v) => !v)}
          className={`flex h-9 w-9 items-center justify-center rounded-md md:hidden ${
            light ? "text-background-50" : "text-foreground-700"
          }`}
          aria-label="Abrir menu"
        >
          <i className={`text-xl ${open ? "ri-close-line" : "ri-menu-line"}`} />
        </button>
      </nav>

      {open && (
        <div className="border-t border-background-200 bg-background-50 px-4 py-4 md:hidden">
          <div className="flex flex-col gap-1">
            {links.map((l) => (
              <a
                key={l.href}
                href={l.href}
                onClick={() => setOpen(false)}
                className="rounded-md px-3 py-2.5 text-sm font-medium text-foreground-700 hover:bg-background-100"
              >
                {l.label}
              </a>
            ))}
          </div>
          <div className="mt-3 flex gap-2 border-t border-background-200 pt-3">
            <Link
              to="/login"
              onClick={() => setOpen(false)}
              className="whitespace-nowrap flex-1 rounded-md border border-background-200 px-4 py-2 text-center text-sm font-semibold text-foreground-700"
            >
              Entrar
            </Link>
            <button
              type="button"
              onClick={() => {
                setOpen(false);
                openDemo();
              }}
              className="whitespace-nowrap flex-1 rounded-md bg-primary-500 px-4 py-2 text-center text-sm font-semibold text-background-50"
            >
              Solicitar demonstração
            </button>
          </div>
        </div>
      )}
    </header>
  );
}