import { Link } from "react-router-dom";

const columns = [
  {
    title: "Plataforma",
    links: [
      { label: "Clinical Core", href: "#plataforma" },
      { label: "Viewer", href: "#recursos" },
      { label: "Patient Timeline", href: "#recursos" },
      { label: "Laudos", href: "#recursos" },
    ],
  },
  {
    title: "Inteligência",
    links: [
      { label: "RetiSync", href: "#retisync" },
      { label: "Ocular AI", href: "#ocular-ai" },
    ],
  },
  {
    title: "Integrações",
    links: [
      { label: "Equipamentos", href: "#integracoes" },
      { label: "DICOM", href: "#integracoes" },
      { label: "Ocular ERP", href: "#ecossistema" },
    ],
  },
  {
    title: "Ecossistema",
    links: [
      { label: "Ocular Patient", href: "#ecossistema" },
      { label: "Expert Network", href: "#ecossistema" },
      { label: "Marketplace", href: "#ecossistema" },
    ],
  },
  {
    title: "Institucional",
    links: [
      { label: "Sobre", href: "#" },
      { label: "Contato", href: "#" },
      { label: "Privacidade", href: "#" },
      { label: "Termos", href: "#" },
    ],
  },
];

export default function Footer() {
  return (
    <footer className="bg-primary-950">
      <div className="mx-auto max-w-6xl px-4 py-16 md:px-6">
        <div className="grid grid-cols-2 gap-10 md:grid-cols-6">
          <div className="col-span-2">
            <Link to="/" className="flex items-center gap-2.5">
              <span className="flex h-9 w-9 items-center justify-center rounded-lg bg-background-50/15 text-background-50">
                <i className="ri-eye-line text-lg" />
              </span>
              <span className="font-heading text-lg font-bold tracking-tight text-background-50">
                OCULAR
              </span>
            </Link>
            <p className="mt-4 max-w-xs text-sm leading-relaxed text-background-50/60">
              Plataforma clínica inteligente para oftalmologia.
            </p>
          </div>

          {columns.map((col) => (
            <div key={col.title}>
              <h3 className="font-heading text-sm font-bold text-background-50">{col.title}</h3>
              <ul className="mt-4 space-y-2.5">
                {col.links.map((l) => (
                  <li key={l.label}>
                    <a
                      href={l.href}
                      className="text-sm text-background-50/60 transition-colors hover:text-background-50"
                    >
                      {l.label}
                    </a>
                  </li>
                ))}
              </ul>
            </div>
          ))}
        </div>

        <div className="mt-12 flex flex-col gap-3 border-t border-background-50/10 pt-8 sm:flex-row sm:items-center sm:justify-between">
          <p className="text-xs text-background-50/50">
            © 2026 OCULAR · Todos os direitos reservados
          </p>
          <div className="flex items-center gap-4">
            {["ri-linkedin-fill", "ri-twitter-x-fill", "ri-instagram-line"].map((icon) => (
              <a
                key={icon}
                href="#"
                rel="nofollow"
                className="flex h-8 w-8 items-center justify-center rounded-md text-background-50/60 hover:bg-background-50/10 hover:text-background-50"
                aria-label="Rede social"
              >
                <i className={`${icon} text-base`} />
              </a>
            ))}
          </div>
        </div>
      </div>
    </footer>
  );
}