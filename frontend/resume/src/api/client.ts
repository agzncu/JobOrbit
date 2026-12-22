import type { OcrResponse, SuggestionsResponse, ResumeRecord, Availability, Assessment, SavedVersion, VersionDiff } from "../types";

async function post<T>(path: string, payload: object | FormData, timeout = 110000): Promise<T> {
  const multipart = payload instanceof FormData;
  let response: Response;
  try {
    response = await fetch(path, {
      method: "POST", credentials: "same-origin",
      headers: {"X-RecruitOps-Local-UI": "1", ...(!multipart ? {"Content-Type": "application/json"} : {})},
      body: multipart ? payload : JSON.stringify(payload), signal: AbortSignal.timeout(timeout),
    });
  } catch (error) {
    if (error instanceof Error && ["TimeoutError", "AbortError"].includes(error.name)) {
      throw new Error("等待超时，服务可能仍在处理。请稍后重试，相同文件会复用已完成的结果。");
    }
    throw new Error("无法连接工作台服务，请检查服务状态后重试。");
  }
  let data;
  try { data = await response.json(); }
  catch { throw new Error(`服务暂时无法返回结果（HTTP ${response.status}），请稍后重试。`); }
  if (!response.ok) throw new Error(typeof data.detail === "string" ? data.detail : `请求未完成（HTTP ${response.status}），请检查文件或稍后重试。`);
  return data as T;
}

export function ocrResume(file: File): Promise<OcrResponse> {
  const form = new FormData();
  form.append("file", file);
  return post("/api/local-ui/resumes/parse", form);
}

export function generateSuggestions(resumeId: string, refresh = false): Promise<SuggestionsResponse> {
  return post("/api/local-ui/resumes/suggestions", {resumeId, refresh}, 200000);
}

export function readResume(resumeId: string): Promise<ResumeRecord> {
  return post("/api/local-ui/resumes/read", {resumeId}, 15000);
}

export function readLatestResume(): Promise<ResumeRecord | null> {
  return post("/api/local-ui/resumes/latest", {}, 15000);
}

export function assessResume(resumeId: string, revisionFolder?: string): Promise<Assessment> {
  return post("/api/local-ui/resumes/assessment", {resumeId, revisionFolder}, 200000);
}

export function listVersions(): Promise<SavedVersion[]> {
  return post("/api/local-ui/resumes/versions/list", {}, 15000);
}

export async function readVersionApplications() {
  const [config, scope] = await Promise.all([
    post<{autumn_selection?: {id?: string}}>("/api/local-ui/configuration/read", {}, 15000),
    post<{profiles?: Record<string, {versions: {folder: string; resumeId: string}[]}>}>(
      "/api/local-ui/resumes/scope/read", {}, 15000),
  ]);
  return {autumnId: config.autumn_selection?.id, internships: Object.values(scope.profiles ?? {}).flatMap(profile => profile.versions)};
}

export function updateVersion(action: "save" | "delete", folder: string, resumeId: string) {
  return post(`/api/local-ui/resumes/versions/${action}`, {folder, resumeId}, 15000);
}

export function compareVersions(folder: string, resumeId: string, newerId: string): Promise<VersionDiff> {
  return post("/api/local-ui/resumes/versions/compare", {folder, resumeId, newerId}, 15000);
}

export async function getAvailability(probe = false): Promise<Availability> {
  const [ready, config] = await Promise.all([
    fetch("/ready", {credentials: "same-origin", cache: "no-store", signal: AbortSignal.timeout(15000)})
      .then(async response => { if (!response.ok) throw new Error("服务未就绪"); return response.json(); }),
    post<{settings: {llm_enabled: boolean}; active_model_connection_id: string;
      model_connections: {id: string; key_configured: boolean; verified: boolean; provider: string; api_style: string; base_url: string; model: string}[]}>("/api/local-ui/configuration/read", {}, 15000),
  ]);
  if (ready.status !== "ready") throw new Error("服务未就绪");
  const active = config.model_connections.find(row => row.id === config.active_model_connection_id);
  let modelReady = false;
  if (config.settings.llm_enabled && active?.key_configured) {
    modelReady = active.verified;
    if (probe) {
      const {id, provider, api_style, base_url, model} = active;
      try {
        modelReady = (await post<{connected: boolean}>("/api/local-ui/configuration/model/test",
          {id, provider, api_style, base_url, model}, 50000)).connected === true;
      } catch { modelReady = false; }
    }
  }
  return {writable: ready.mode === "approval_gated", modelReady};
}
