import type {
  InstitutionalProfile,
  ItemInput,
  LogEntry,
  ManualQuoteInput,
  ProcessListItem,
  ProcessState,
  QuickParams,
} from "./types";

export const API_BASE =
  process.env.NEXT_PUBLIC_API_URL?.replace(/\/$/, "") || "";

async function handleResponse<T>(res: Response): Promise<T> {
  if (!res.ok) {
    let detail = `Erro HTTP ${res.status}`;
    try {
      const body = await res.json();
      if (body?.detail) detail = typeof body.detail === "string" ? body.detail : JSON.stringify(body.detail);
    } catch {
      // ignore
    }
    throw new Error(detail);
  }
  return res.json() as Promise<T>;
}

export async function checkHealth(): Promise<{ status: string; llm_provider: string; pncp_base_url: string }> {
  const res = await fetch(`${API_BASE}/api/health`, { cache: "no-store" });
  return handleResponse(res);
}

export async function fetchProfile(): Promise<InstitutionalProfile> {
  const res = await fetch(`${API_BASE}/api/profile`, { cache: "no-store" });
  return handleResponse<InstitutionalProfile>(res);
}

export async function saveProfile(profile: InstitutionalProfile): Promise<InstitutionalProfile> {
  const res = await fetch(`${API_BASE}/api/profile`, {
    method: "PUT",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(profile),
  });
  return handleResponse<InstitutionalProfile>(res);
}

export async function uploadBrasao(file: File): Promise<{ brasao_filename: string; url: string }> {
  const fd = new FormData();
  fd.append("file", file);
  const res = await fetch(`${API_BASE}/api/profile/brasao`, {
    method: "POST",
    body: fd,
  });
  return handleResponse(res);
}

export function getBrasaoUrl(filename?: string | null): string | null {
  if (!filename) return null;
  return `${API_BASE}/api/profile/brasao/image?v=${encodeURIComponent(filename)}`;
}

export async function parseItemsText(rawText: string): Promise<ItemInput[]> {
  const res = await fetch(`${API_BASE}/api/items/parse-text`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ raw_text: rawText }),
  });
  return handleResponse<ItemInput[]>(res);
}

export async function uploadItemsFile(file: File): Promise<ItemInput[]> {
  const fd = new FormData();
  fd.append("file", file);
  const res = await fetch(`${API_BASE}/api/items/upload`, {
    method: "POST",
    body: fd,
  });
  return handleResponse<ItemInput[]>(res);
}

export async function listProcesses(): Promise<ProcessListItem[]> {
  const res = await fetch(`${API_BASE}/api/processes`, { cache: "no-store" });
  return handleResponse<ProcessListItem[]>(res);
}

export async function getProcess(processId: string): Promise<ProcessState> {
  const res = await fetch(`${API_BASE}/api/processes/${encodeURIComponent(processId)}`, {
    cache: "no-store",
  });
  return handleResponse<ProcessState>(res);
}

export async function createProcess(payload: {
  profile: InstitutionalProfile;
  items: ItemInput[];
  params: QuickParams;
  manual_quotes?: ManualQuoteInput[];
}): Promise<ProcessState> {
  const res = await fetch(`${API_BASE}/api/processes`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  return handleResponse<ProcessState>(res);
}

async function fileToBase64(file: File): Promise<string> {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => {
      const result = String(reader.result || "");
      const idx = result.indexOf(",");
      resolve(idx >= 0 ? result.slice(idx + 1) : result);
    };
    reader.onerror = () => reject(new Error("Erro ao ler arquivo PDF."));
    reader.readAsDataURL(file);
  });
}

export async function submitManualQuotes(
  processId: string,
  quotes: ManualQuoteInput[],
  pdfFile?: File | null,
  currentState?: ProcessState | null
): Promise<ProcessState> {
  const payload: Record<string, unknown> = { quotes };
  if (pdfFile) {
    payload.comprovante_pdf_filename = pdfFile.name;
    payload.comprovante_pdf_base64 = await fileToBase64(pdfFile);
  }
  if (currentState) {
    // Strip heavy preview_sections to keep serverless rehydration payload compact
    payload.state_snapshot = {
      ...currentState,
      documents: currentState.documents.map((d) => ({ ...d, preview_sections: [] })),
    };
  }
  const res = await fetch(
    `${API_BASE}/api/processes/${encodeURIComponent(processId)}/manual-quotes-json`,
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }
  );
  return handleResponse<ProcessState>(res);
}

export function getDocumentDownloadUrl(processId: string, filename: string): string {
  return `${API_BASE}/api/processes/${encodeURIComponent(processId)}/documents/${encodeURIComponent(filename)}`;
}

export function getAnexoDownloadUrl(processId: string, filename: string): string {
  return `${API_BASE}/api/processes/${encodeURIComponent(processId)}/anexos/${encodeURIComponent(filename)}`;
}

export function getZipDownloadUrl(processId: string): string {
  return `${API_BASE}/api/processes/${encodeURIComponent(processId)}/zip`;
}

function triggerBlobDownload(blob: Blob, filename: string): void {
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

export async function downloadDocxFile(
  state: ProcessState,
  botId: number,
  filename: string
): Promise<void> {
  const direct = await fetch(getDocumentDownloadUrl(state.process_id, filename));
  if (direct.ok) {
    triggerBlobDownload(await direct.blob(), filename);
    return;
  }
  const fallback = await fetch(`${API_BASE}/api/export/docx/${botId}`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(state),
  });
  if (!fallback.ok) {
    throw new Error(`Falha ao gerar download de ${filename} (HTTP ${fallback.status})`);
  }
  triggerBlobDownload(await fallback.blob(), filename);
}

export async function downloadZipFile(state: ProcessState): Promise<void> {
  const zipName = state.zip_filename || `Processo_Licitatorio_${state.params.numero_processo.replace(/\W+/g, "_")}.zip`;
  const direct = await fetch(getZipDownloadUrl(state.process_id));
  if (direct.ok) {
    triggerBlobDownload(await direct.blob(), zipName);
    return;
  }
  const fallback = await fetch(`${API_BASE}/api/export/zip`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(state),
  });
  if (!fallback.ok) {
    throw new Error(`Falha ao gerar pacote ZIP (HTTP ${fallback.status})`);
  }
  triggerBlobDownload(await fallback.blob(), zipName);
}

export function subscribeProcessStream(
  processId: string,
  handlers: {
    onState: (state: ProcessState) => void;
    onLog?: (log: LogEntry) => void;
    onDone?: () => void;
    onError?: () => void;
  }
): () => void {
  const es = new EventSource(`${API_BASE}/api/processes/${encodeURIComponent(processId)}/stream`);

  es.onmessage = (ev) => {
    try {
      const parsed = JSON.parse(ev.data);
      if (parsed.event === "state" && parsed.data) {
        handlers.onState(parsed.data as ProcessState);
      } else if (parsed.event === "log" && parsed.data && handlers.onLog) {
        handlers.onLog(parsed.data as LogEntry);
      } else if (parsed.event === "done") {
        handlers.onDone?.();
        es.close();
      }
    } catch {
      // ignore malformed keepalive
    }
  };

  es.onerror = () => {
    handlers.onError?.();
    es.close();
  };

  return () => es.close();
}

export function formatBRL(value?: number | null): string {
  if (value === undefined || value === null || Number.isNaN(value)) return "R$ 0,00";
  return new Intl.NumberFormat("pt-BR", {
    style: "currency",
    currency: "BRL",
  }).format(value);
}
