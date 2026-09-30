import { useEffect, useState } from "react";
import { supabase } from "@/lib/supabase";

// Organização padrão do tenant atual (Readdy Backend já possui membership ligada).
export const DEFAULT_ORG_ID = "00000000-0000-0000-0000-000000000001";

let cachedOrgId: string | null = null;

/**
 * Helper central para obter a organização (tenant) do usuário autenticado.
 * Nunca consultar dados de pacientes sem contexto de organização em produção.
 */
export async function getCurrentOrgId(): Promise<string | null> {
  if (cachedOrgId) return cachedOrgId;
  try {
    const { data, error } = await supabase.rpc("current_org_id");
    if (!error && data) {
      cachedOrgId = data as string;
      return cachedOrgId;
    }
  } catch {
    // ignora e tenta o fallback abaixo
  }
  try {
    const { data } = await supabase
      .from("org_members")
      .select("organization_id")
      .order("created_at", { ascending: true })
      .limit(1)
      .maybeSingle();
    if (data?.organization_id) {
      cachedOrgId = data.organization_id as string;
      return cachedOrgId;
    }
  } catch {
    // ignora
  }
  return null;
}

export function useOrganization() {
  const [organizationId, setOrganizationId] = useState<string | null>(cachedOrgId);
  const [loading, setLoading] = useState(!cachedOrgId);

  useEffect(() => {
    let mounted = true;
    if (cachedOrgId) {
      setLoading(false);
      return;
    }
    getCurrentOrgId()
      .then((id) => {
        if (mounted) setOrganizationId(id);
      })
      .finally(() => {
        if (mounted) setLoading(false);
      });
    return () => {
      mounted = false;
    };
  }, []);

  return { organizationId, loading };
}