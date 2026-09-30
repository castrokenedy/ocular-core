import { supabase } from "@/lib/supabase";
import type { Device } from "@/types/clinical";

// Acesso real aos equipamentos. Nenhum status de conectividade é inventado:
// sem heartbeat real, o equipamento é exibido como "não monitorado".

export async function listDevices(): Promise<Device[]> {
  const { data, error } = await supabase
    .from("devices")
    .select("*")
    .order("manufacturer", { ascending: true });
  if (error) throw error;
  return (data ?? []) as Device[];
}

export async function getDevice(id: string): Promise<Device | null> {
  const { data, error } = await supabase
    .from("devices")
    .select("*")
    .eq("id", id)
    .maybeSingle();
  if (error) throw error;
  return (data as Device) ?? null;
}

/** Um equipamento é considerado "configurado" quando possui tipo de integração. */
export function isDeviceConfigured(device: Device): boolean {
  return Boolean(device.integration_type || device.integration);
}

export function deviceIntegrationType(device: Device): string | null {
  return device.integration_type ?? device.integration ?? null;
}