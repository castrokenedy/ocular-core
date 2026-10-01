// ─────────────────────────────────────────────────────────────
// DERIVATIVE ACCESS — cache de signed URL por `derivative_id`.
//
// §18/§19/§30/§34 do sprint:
//   • Derivative ID é a identidade; signed URL NÃO é identidade.
//   • Cache em MEMÓRIA apenas, respeitando `expires_at` (TTL ~300s).
//   • NUNCA persistir (localStorage/DB) nem logar a URL.
//   • Renovação controlada antes de expirar; single-flight por derivative_id.
//   • AbortSignal respeitado por quem aguarda (navegação rápida).
// ─────────────────────────────────────────────────────────────

import { getDerivativeAccess } from "@/services/ocularViewerApi.service";
import type { ApiDerivativeType } from "@/types/viewerApi";

/** Renova a URL quando faltam menos que isto para expirar. */
export const SIGNED_URL_RENEW_WINDOW_MS = 30_000;

export interface CachedDerivativeAccess {
  derivativeId: string;
  url: string;
  expiresAtMs: number;
  mimeType: string | null;
  width: number | null;
  height: number | null;
  frameIndex: number | null;
  derivativeType: ApiDerivativeType;
}

const cache = new Map<string, CachedDerivativeAccess>();
const inflight = new Map<string, Promise<CachedDerivativeAccess>>();

function withAbort<T>(promise: Promise<T>, signal?: AbortSignal): Promise<T> {
  if (!signal) return promise;
  if (signal.aborted) {
    return Promise.reject(new DOMException("Aborted", "AbortError"));
  }
  return new Promise<T>((resolve, reject) => {
    const onAbort = () => reject(new DOMException("Aborted", "AbortError"));
    signal.addEventListener("abort", onAbort, { once: true });
    promise
      .then(resolve, reject)
      .finally(() => signal.removeEventListener("abort", onAbort));
  });
}

function isValid(entry: CachedDerivativeAccess | undefined): entry is CachedDerivativeAccess {
  return Boolean(entry && entry.expiresAtMs - Date.now() > SIGNED_URL_RENEW_WINDOW_MS);
}

/** URL em cache ainda válida (sem disparar request). */
export function peekDerivativeUrl(derivativeId: string | null | undefined): string | null {
  if (!derivativeId) return null;
  const entry = cache.get(derivativeId);
  return isValid(entry) ? entry.url : null;
}

/** Invalida uma entrada (ex.: <img> retornou erro compatível com expiração). */
export function invalidateDerivativeAccess(derivativeId: string): void {
  cache.delete(derivativeId);
}

/** Limpa todo o cache em memória (ex.: logout / troca de tenant). */
export function clearDerivativeAccessCache(): void {
  cache.clear();
  inflight.clear();
}

export interface ResolveAccessOptions {
  signal?: AbortSignal;
  /** Força uma nova URL (renovação). */
  force?: boolean;
}

/**
 * Resolve a signed URL de um derivative, com cache e single-flight.
 * Nunca persiste a URL; apenas memória, respeitando `expires_at`.
 */
export async function resolveDerivativeAccess(
  derivativeId: string,
  options: ResolveAccessOptions = {}
): Promise<CachedDerivativeAccess> {
  const cached = cache.get(derivativeId);
  if (!options.force && isValid(cached)) return cached;

  let pending = inflight.get(derivativeId);
  if (!pending) {
    pending = getDerivativeAccess(derivativeId)
      .then((res) => {
        const entry: CachedDerivativeAccess = {
          derivativeId: res.derivative_id,
          url: res.url,
          expiresAtMs: new Date(res.expires_at).getTime(),
          mimeType: res.mime_type,
          width: res.width,
          height: res.height,
          frameIndex: res.frame_index,
          derivativeType: res.derivative_type,
        };
        cache.set(derivativeId, entry);
        return entry;
      })
      .finally(() => {
        inflight.delete(derivativeId);
      });
    inflight.set(derivativeId, pending);
  }

  return withAbort(pending, options.signal);
}