import { supabase } from "@/lib/supabase";
import type { IngestionSession } from "@/types/connector";

// A criação e a conclusão de sessões de ingestão são AUTHORITY do Ocular Gateway
// (server-side, autenticado por connector). O frontend apenas LÊ para observabilidade —
// não cria nem altera sessões diretamente.

export async function listIngestionSessions(limit = 50): Promise<IngestionSession[]> {
  const { data, error } = await supabase
    .from("ingestion_sessions")
    .select("*")
    .order("started_at", { ascending: false })
    .limit(limit);
  if (error) throw error;
  return (data ?? []) as IngestionSession[];
}