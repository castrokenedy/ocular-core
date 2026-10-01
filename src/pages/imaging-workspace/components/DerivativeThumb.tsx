import { useEffect, useRef, useState } from "react";
import { useDerivativeUrl } from "@/hooks/useDerivativeUrl";

interface DerivativeThumbProps {
  derivativeId?: string | null;
  fallbackUrl?: string | null;
  alt: string;
  className?: string;
  imgClassName?: string;
}

/**
 * Thumbnail de derivative com LAZY LOADING real (§32).
 * Só solicita a signed URL quando o elemento entra na viewport (IntersectionObserver).
 * §16 — usa THUMBNAIL, nunca PREVIEW nem o DICOM original.
 * §19 — renovação controlada (no máximo uma) se a URL expirar.
 */
export default function DerivativeThumb({
  derivativeId,
  fallbackUrl,
  alt,
  className,
  imgClassName,
}: DerivativeThumbProps) {
  const ref = useRef<HTMLDivElement>(null);
  const renewedRef = useRef(false);
  const hasDerivative = Boolean(derivativeId);
  const [visible, setVisible] = useState(!hasDerivative);
  const [failed, setFailed] = useState(false);

  useEffect(() => {
    renewedRef.current = false;
    setFailed(false);
    if (!derivativeId) {
      setVisible(true);
      return undefined;
    }
    setVisible(false);
    const el = ref.current;
    if (!el || typeof IntersectionObserver === "undefined") {
      setVisible(true);
      return undefined;
    }
    const obs = new IntersectionObserver(
      (entries) => {
        entries.forEach((entry) => {
          if (entry.isIntersecting) {
            setVisible(true);
            obs.disconnect();
          }
        });
      },
      { rootMargin: "160px" }
    );
    obs.observe(el);
    return () => obs.disconnect();
  }, [derivativeId]);

  const { url, loading, error, renew } = useDerivativeUrl(
    hasDerivative ? derivativeId : null,
    hasDerivative && visible
  );
  const src = hasDerivative ? url : fallbackUrl ?? null;

  const handleError = () => {
    if (hasDerivative && !renewedRef.current) {
      renewedRef.current = true;
      renew();
      return;
    }
    setFailed(true);
  };

  return (
    <div ref={ref} className={className}>
      {src && !failed ? (
        <img
          src={src}
          alt={alt}
          title={alt}
          className={imgClassName ?? "h-full w-full object-cover"}
          onError={handleError}
        />
      ) : (
        <div className="flex h-full w-full items-center justify-center bg-background-100 text-foreground-300">
          <i
            className={`${
              loading ? "ri-loader-4-line animate-spin" : error || failed ? "ri-image-2-line" : "ri-image-line"
            } text-sm`}
          />
        </div>
      )}
    </div>
  );
}