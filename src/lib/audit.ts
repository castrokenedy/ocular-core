import { supabase } from "@/lib/supabase";
import { getCurrentOrgId, DEFAULT_ORG_ID } from "@/lib/org";

// Audit log de operações críticas. Não registra conteúdo clínico completo,
// apenas metadados de identificação e ação.
export async function logAudit(
  action: string,
  entityType: string,
  entityId: string | null,
  metadata: Record<string, unknown> = {}
): Promise<void> {
  try {
    const orgId = (await getCurrentOrgId()) ?? DEFAULT_ORG_ID;
    const { data } = await supabase.auth.getUser();
    await supabase.from("audit_logs").insert({
      organization_id: orgId,
      user_id: data.user?.id ?? null,
      action,
      entity_type: entityType,
      entity_id: entityId,
      metadata,
    });
  } catch {
    // Auditoria nunca deve bloquear o fluxo principal.
  }
}