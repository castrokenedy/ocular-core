import { useAsyncData } from "@/hooks/useAsyncData";
import { listDevices } from "@/services/devices.service";
import type { Device } from "@/types/clinical";

export function useDevices() {
  return useAsyncData<Device[]>(() => listDevices(), []);
}

export function deviceDisplayName(device: Device | null | undefined): string {
  if (!device) return "—";
  const parts = [device.manufacturer, device.model].filter(Boolean);
  return parts.length > 0 ? parts.join(" ") : device.station_name || device.serial || "Equipamento";
}