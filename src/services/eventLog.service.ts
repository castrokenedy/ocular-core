import { supabase } from "@/lib/supabase";
import type { EventLogEntry } from "@/types/connector";

/** Leitura do event_log (append-only) para observabilidade operacional. */
export async function listEvents(limit = 50): Promise<EventLogEntry[]> {
  const { data, error } = await supabase
    .from("event_log")
    .select("*")
    .order("occurred_at", { ascending: false })
    .limit(limit);
  if (error) throw error;
  return (data ?? []) as EventLogEntry[];
}