import type {
  BatchResponse,
  HealthResponse,
  PresetChecklist,
  UpdateDocumentoPayload,
} from "../types/batch";

const API_BASE = (import.meta.env.VITE_API_URL as string | undefined)?.replace(/\/+$/, "") ?? "";

export class ApiError extends Error {
  status: number;

  constructor(status: number, message: string) {
    super(message);
    this.name = "ApiError";
    this.status = status;
  }
}

async function parseError(response: Response): Promise<string> {
  try {
    const body = (await response.json()) as { detail?: unknown };
    if (typeof body.detail === "string" && body.detail.trim()) {
      return body.detail;
    }
  } catch {
    // Fallback para mensagem genérica em português.
  }
  if (response.status === 413) {
    return "O envio excedeu os limites máximos permitidos.";
  }
  if (response.status === 503) {
    return "Serviço de IA indisponível. Verifique a configuração da chave GEMINI_API_KEY.";
  }
  return "Não foi possível concluir a requisição. Tente novamente.";
}

async function requestJson<T>(path: string, init?: RequestInit): Promise<T> {
  let response: Response;
  try {
    response = await fetch(`${API_BASE}${path}`, init);
  } catch {
    throw new ApiError(0, "Falha de conexão com o servidor. Verifique se o back-end está ativo.");
  }
  if (!response.ok) {
    throw new ApiError(response.status, await parseError(response));
  }
  return (await response.json()) as T;
}

export function fetchHealth(): Promise<HealthResponse> {
  return requestJson<HealthResponse>("/api/health");
}

export function fetchPresets(): Promise<PresetChecklist[]> {
  return requestJson<PresetChecklist[]>("/api/presets");
}

export function createBatch(params: {
  files: File[];
  presetId: string;
  competenciaReferencia: string;
  telefoneWhatsApp?: string;
}): Promise<BatchResponse> {
  const form = new FormData();
  for (const file of params.files) {
    const relativeName =
      (file as File & { webkitRelativePath?: string }).webkitRelativePath || file.name;
    form.append("files", file, relativeName);
  }
  form.append("preset_id", params.presetId);
  form.append("competencia_referencia", params.competenciaReferencia);
  if (params.telefoneWhatsApp?.trim()) {
    form.append("telefone_whatsapp", params.telefoneWhatsApp.trim());
  }
  return requestJson<BatchResponse>("/api/batches", {
    method: "POST",
    body: form,
  });
}

export function loadDemoBatch(): Promise<BatchResponse> {
  return requestJson<BatchResponse>("/api/batches/demo", {
    method: "POST",
  });
}

export function fetchBatch(batchId: string): Promise<BatchResponse> {
  return requestJson<BatchResponse>(`/api/batches/${encodeURIComponent(batchId)}`);
}

export function updateDocumento(
  batchId: string,
  docId: string,
  payload: UpdateDocumentoPayload
): Promise<BatchResponse> {
  return requestJson<BatchResponse>(
    `/api/batches/${encodeURIComponent(batchId)}/documents/${encodeURIComponent(docId)}`,
    {
      method: "PATCH",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }
  );
}

export function retryDocumento(batchId: string, docId: string): Promise<BatchResponse> {
  return requestJson<BatchResponse>(
    `/api/batches/${encodeURIComponent(batchId)}/documents/${encodeURIComponent(docId)}/retry`,
    {
      method: "POST",
    }
  );
}

export function getDownloadUrl(batchId: string): string {
  return `${API_BASE}/api/batches/${encodeURIComponent(batchId)}/download`;
}

export async function deleteBatch(batchId: string): Promise<void> {
  const response = await fetch(`${API_BASE}/api/batches/${encodeURIComponent(batchId)}`, {
    method: "DELETE",
  });
  if (!response.ok && response.status !== 404) {
    throw new ApiError(response.status, await parseError(response));
  }
}
