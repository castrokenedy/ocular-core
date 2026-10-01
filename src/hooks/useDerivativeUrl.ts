import { useCallback, useEffect, useRef, useState } from "react";
import {
  peekDerivativeUrl,
  resolveDerivativeAccess,
  SIGNED_URL_RENEW_WINDOW_MS,
} from "@/services/derivativeAccess.service";
import { isAbortError, ocularApiErrorMessage } from "@/services/ocularApi.client";

export interface DerivativeUrlState {
  url: string | null;
  loading: boolean;
  error: string | null;
  /** Força renovação da signed URL (ex.: <img> retornou erro de expiração). */
  renew: () => void;
}

/**
 * Resolve a signed URL de um derivative sob demanda (§18/§32).
 * `enabled=false` (ex.: thumbnail fora da viewport) NÃO dispara request.
 * Renova automaticamente antes de `expires_at` (§19) — sem busy polling.
 */
export function useDerivativeUrl(
  derivativeId: string | null | undefined,
  enabled = true
): DerivativeUrlState {
  const [url, setUrl] = useState<string | null>(() => peekDerivativeUrl(derivativeId));
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [nonce, setNonce] = useState(0);
  const forceRef = useRef(false);

  const renew = useCallback(() => {
    forceRef.current = true;
    setNonce((n) => n + 1);
  }, []);

  useEffect(() => {
    if (!derivativeId || !enabled) {
      setUrl(peekDerivativeUrl(derivativeId));
      setLoading(false);
      setError(null);
      return undefined;
    }

    const controller = new AbortController();
    let timer: number | undefined;
    const force = forceRef.current;
    forceRef.current = false;

    setLoading(true);
    setError(null);

    resolveDerivativeAccess(derivativeId, { signal: controller.signal, force })
      .then((entry) => {
        if (controller.signal.aborted) return;
        setUrl(entry.url);
        const delay = Math.max(
          5_000,
          entry.expiresAtMs - Date.now() - SIGNED_URL_RENEW_WINDOW_MS
        );
        timer = window.setTimeout(() => setNonce((n) => n + 1), delay);
      })
      .catch((err) => {
        if (isAbortError(err) || controller.signal.aborted) return;
        setError(ocularApiErrorMessage(err, "Não foi possível carregar a imagem."));
      })
      .finally(() => {
        if (!controller.signal.aborted) setLoading(false);
      });

    return () => {
      controller.abort();
      if (timer) window.clearTimeout(timer);
    };
  }, [derivativeId, enabled, nonce]);

  return { url, loading, error, renew };
}