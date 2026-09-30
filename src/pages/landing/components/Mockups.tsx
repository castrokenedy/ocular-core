import { useEffect, useRef, useState, type ReactNode } from "react";

/* Scroll-triggered fade/translate reveal */
export function Reveal({
  children,
  className = "",
  delay = 0,
}: {
  children: ReactNode;
  className?: string;
  delay?: number;
}) {
  const ref = useRef<HTMLDivElement>(null);
  const [visible, setVisible] = useState(false);

  useEffect(() => {
    const el = ref.current;
    if (!el) return;
    const obs = new IntersectionObserver(
      ([entry]) => {
        if (entry.isIntersecting) {
          setVisible(true);
          obs.disconnect();
        }
      },
      { threshold: 0.1 },
    );
    obs.observe(el);
    return () => obs.disconnect();
  }, []);

  return (
    <div
      ref={ref}
      className={`${className} transition-all duration-700 ease-out ${
        visible ? "translate-y-0 opacity-100" : "translate-y-6 opacity-0"
      }`}
      style={{ transitionDelay: `${delay}ms` }}
    >
      {children}
    </div>
  );
}

export function Eyebrow({ children, light = false }: { children: ReactNode; light?: boolean }) {
  return (
    <span
      className={`text-xs font-semibold uppercase tracking-[0.22em] ${
        light ? "text-primary-300" : "text-primary-600"
      }`}
    >
      {children}
    </span>
  );
}

export function SectionHeading({
  eyebrow,
  title,
  subtitle,
  align = "center",
  light = false,
}: {
  eyebrow?: string;
  title: string;
  subtitle?: string;
  align?: "center" | "left";
  light?: boolean;
}) {
  const alignCls = align === "center" ? "mx-auto text-center" : "text-left";
  return (
    <div className={`max-w-3xl ${alignCls}`}>
      {eyebrow && <Eyebrow light={light}>{eyebrow}</Eyebrow>}
      <h2
        className={`mt-3 font-heading text-3xl font-bold leading-tight md:text-4xl lg:text-[2.75rem] lg:leading-[1.15] ${
          light ? "text-background-50" : "text-foreground-950"
        }`}
      >
        {title}
      </h2>
      {subtitle && (
        <p
          className={`mt-4 text-base leading-relaxed md:text-lg ${
            light ? "text-background-50/70" : "text-foreground-500"
          }`}
        >
          {subtitle}
        </p>
      )}
    </div>
  );
}

/* Realistic OCT image — accepts optional src for real exam images */
export function OctScan({
  className = "",
  label,
  src,
}: {
  className?: string;
  label?: string;
  src?: string;
}) {
  if (src) {
    return (
      <div className={`relative overflow-hidden rounded-md ${className}`}>
        <img
          src={src}
          alt="Exame OCT"
          className="h-full w-full object-cover"
          loading="lazy"
        />
        {label && (
          <span className="absolute bottom-1.5 left-2 text-[10px] font-semibold tracking-wide text-background-50/90 bg-background-950/60 px-1.5 rounded">
            {label}
          </span>
        )}
      </div>
    );
  }

  return (
    <div
      className={`relative overflow-hidden rounded-md bg-gradient-to-b from-background-900 to-background-950 ${className}`}
    >
      <div className="absolute inset-0 flex flex-col justify-center gap-[3px] px-3">
        {[0, 1, 2, 3, 4, 5].map((i) => (
          <div
            key={i}
            className="h-[2px] rounded-full bg-foreground-300/55"
            style={{
              marginLeft: `${(i % 3) * 5}%`,
              marginRight: `${((i + 1) % 3) * 7}%`,
            }}
          />
        ))}
      </div>
      <div className="absolute inset-0 bg-[radial-gradient(ellipse_at_50%_50%,rgba(255,255,255,0.07)_0%,transparent_48%)]" />
      {label && (
        <span className="absolute bottom-1.5 left-2 text-[10px] font-semibold tracking-wide text-background-50/70">
          {label}
        </span>
      )}
    </div>
  );
}

/* Realistic fundus image — accepts optional src for real exam images */
export function FundusThumb({
  className = "",
  label,
  src,
}: {
  className?: string;
  label?: string;
  src?: string;
}) {
  if (src) {
    return (
      <div className={`relative overflow-hidden rounded-md ${className}`}>
        <img
          src={src}
          alt="Retinografia"
          className="h-full w-full object-cover"
          loading="lazy"
        />
        {label && (
          <span className="absolute bottom-1.5 left-2 text-[10px] font-semibold tracking-wide text-background-50/90 bg-background-950/60 px-1.5 rounded">
            {label}
          </span>
        )}
      </div>
    );
  }

  return (
    <div className={`relative overflow-hidden rounded-md bg-background-950 ${className}`}>
      <div className="absolute inset-[8%] rounded-full bg-[radial-gradient(circle_at_40%_40%,#e8a060_0%,#b85f2a_28%,#7a2f16_60%,#2a120a_100%)]" />
      <div className="absolute left-[30%] top-[37%] h-[18%] w-[18%] rounded-full bg-[radial-gradient(circle,#f4d8a0_0%,#d99a50_55%,transparent_75%)]" />
      <div className="absolute left-[49%] top-[45%] h-px w-[28%] origin-left -rotate-[22deg] bg-[#6b2412]/70" />
      <div className="absolute left-[49%] top-[45%] h-px w-[24%] origin-left rotate-[32deg] bg-[#6b2412]/60" />
      {label && (
        <span className="absolute bottom-1.5 left-2 text-[10px] font-semibold tracking-wide text-background-50/80">
          {label}
        </span>
      )}
    </div>
  );
}

/* Small status chip */
export function StatusChip({
  children,
  tone = "neutral",
}: {
  children: ReactNode;
  tone?: "positive" | "neutral" | "info";
}) {
  const tones = {
    positive: "bg-primary-100 text-primary-700",
    neutral: "bg-secondary-100 text-secondary-700",
    info: "bg-accent-100 text-accent-700",
  };
  return (
    <span className={`inline-flex items-center gap-1.5 rounded-full px-2.5 py-0.5 text-[11px] font-semibold ${tones[tone]}`}>
      <span className="h-1.5 w-1.5 rounded-full bg-current" />
      {children}
    </span>
  );
}