import { supabase } from "@/lib/supabase";
import { getCurrentOrgId, DEFAULT_ORG_ID } from "@/lib/org";
import { newInternalId } from "@/lib/clinicalIds";
import { createTimelineEvent } from "@/services/timeline.service";
import { logAudit } from "@/lib/audit";
import type { Eye, ExamImage } from "@/types/clinical";

const BUCKET = "private";
const ALLOWED_MIME = ["image/jpeg", "image/jpg", "image/png", "image/webp"];

function sanitize(name: string): string {
  const base = name
    .toLowerCase()
    .replace(/\.[^.]+$/, "")
    .replace(/[^a-z0-9._-]/g, "-")
    .replace(/-+/g, "-")
    .replace(/^-|-$/g, "")
    .slice(0, 60);
  const ext = (name.match(/\.([a-z0-9]+)$/i)?.[1] ?? "jpg").toLowerCase();
  return `${base || "image"}-${Date.now().toString(36)}.${ext}`;
}

export function isAllowedImage(file: File): boolean {
  return ALLOWED_MIME.includes(file.type.toLowerCase());
}

export async function listImagesByExam(examId: string): Promise<ExamImage[]> {
  const { data, error } = await supabase
    .from("exam_images")
    .select("*")
    .eq("exam_id", examId)
    .order("created_at", { ascending: true });
  if (error) throw error;
  return (data ?? []) as ExamImage[];
}

export async function listImagesByPatient(patientId: string): Promise<ExamImage[]> {
  const { data, error } = await supabase
    .from("exam_images")
    .select("*")
    .eq("patient_id", patientId)
    .order("created_at", { ascending: false });
  if (error) throw error;
  return (data ?? []) as ExamImage[];
}

export interface ImageListParams {
  patientId?: string;
  modality?: string;
  eye?: string;
  page?: number;
  pageSize?: number;
}

export async function listImages(
  params: ImageListParams = {}
): Promise<{ items: ExamImage[]; count: number }> {
  const { patientId, modality, eye, page = 0, pageSize = 24 } = params;
  const from = page * pageSize;
  const to = from + pageSize - 1;

  let query = supabase
    .from("exam_images")
    .select("*", { count: "exact" })
    .order("created_at", { ascending: false })
    .range(from, to);

  if (patientId) query = query.eq("patient_id", patientId);
  if (modality && modality !== "Todas") query = query.eq("modality", modality);
  if (eye && eye !== "Todos") query = query.eq("eye", eye);

  const { data, error, count } = await query;
  if (error) throw error;
  return { items: (data ?? []) as ExamImage[], count: count ?? 0 };
}

/** Gera URLs assinadas para exibição segura (bucket privado). */
export async function signPaths(paths: string[]): Promise<Record<string, string>> {
  if (paths.length === 0) return {};
  const { data, error } = await supabase.storage
    .from(BUCKET)
    .createSignedUrls(paths, 3600);
  if (error) throw error;
  const map: Record<string, string> = {};
  (data ?? []).forEach((item) => {
    if (item.path && item.signedUrl) map[item.path] = item.signedUrl;
  });
  return map;
}

export async function withSignedUrls(rows: ExamImage[]): Promise<ExamImage[]> {
  if (rows.length === 0) return rows;
  const map = await signPaths(rows.map((r) => r.storage_path));
  return rows.map((r) => ({ ...r, url: map[r.storage_path] ?? null }));
}

export interface UploadImageInput {
  file: File;
  patientId: string;
  examId: string;
  modality?: string | null;
  eye?: Eye | null;
}

export async function uploadExamImage(input: UploadImageInput): Promise<ExamImage> {
  const { file, patientId, examId } = input;
  if (!isAllowedImage(file)) {
    throw new Error("Formato não suportado. Use JPEG, PNG ou WEBP.");
  }

  const orgId = (await getCurrentOrgId()) ?? DEFAULT_ORG_ID;
  const filename = sanitize(file.name);
  const path = `organizations/${orgId}/patients/${patientId}/exams/${examId}/original/${filename}`;

  const { error: upErr } = await supabase.storage
    .from(BUCKET)
    .upload(path, file, { contentType: file.type, upsert: false });
  if (upErr) throw upErr;

  const { data, error } = await supabase
    .from("exam_images")
    .insert({
      id: newInternalId("IMG"),
      organization_id: orgId,
      patient_id: patientId,
      exam_id: examId,
      storage_path: path,
      filename: file.name,
      mime_type: file.type,
      size: file.size,
      modality: input.modality ?? null,
      eye: input.eye ?? null,
      is_primary: false,
      source: "upload",
    })
    .select("*")
    .maybeSingle();
  if (error) throw error;

  await createTimelineEvent({
    patientId,
    eventType: "image.uploaded",
    entityType: "exam_image",
    entityId: (data as ExamImage)?.id ?? examId,
    title: "Imagem adicionada",
    description: `${file.name} enviada para o exame.`,
    eye: input.eye ?? undefined,
    metadata: { exam_id: examId, filename: file.name },
  });
  await logAudit("image.uploaded", "exam_image", (data as ExamImage)?.id ?? null, {
    exam_id: examId,
    size: file.size,
  });

  return data as ExamImage;
}

export async function deleteExamImage(image: ExamImage): Promise<void> {
  await supabase.storage.from(BUCKET).remove([image.storage_path]);
  const { error } = await supabase.from("exam_images").delete().eq("id", image.id);
  if (error) throw error;
}