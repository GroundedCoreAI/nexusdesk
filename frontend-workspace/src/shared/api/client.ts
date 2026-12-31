const configuredScope = import.meta.env.VITE_WORKSPACE_ID?.trim() || 'default';
let workspace = configuredScope;
let conversationKey = '';

export function bindProfile(profile: Me) {
  workspace = profile.workspace_id || configuredScope;
  conversationKey = JSON.stringify(['workspace-chat', profile.tenant, profile.business_id, workspace, profile.user_id || profile.actor]);
}
const API_BASE = '/api/v1';
sessionStorage.removeItem('nexusdesk-workspace-token');


export class ApiError extends Error {
  readonly status: number;
  readonly code: string;

  constructor(status: number, code: string) {
    super(code);
    this.name = 'ApiError';
    this.status = status;
    this.code = code;
  }
}

let sessionProof = '';
export function token() { return sessionProof; }
export function setToken(value: string) {
  if (value !== sessionProof) workspace = configuredScope;
  sessionProof = value;
}

/** Keep one active thread per employee, scoped by the verified user and workspace. */
export interface StoredConversation {
  id: string;
  agentId: string;
  agentName: string;
}

export function storedConversation(agentId: string): StoredConversation | null {
  const raw = localStorage.getItem(conversationKey + agentId);
  if (!raw) return null;
  try {
    const parsed = JSON.parse(raw) as StoredConversation;
    return parsed?.id && parsed?.agentId ? parsed : null;
  } catch {
    return null;
  }
}

export function storeConversation(value: StoredConversation | null, agentId?: string): void {
  if (value) localStorage.setItem(conversationKey + (agentId ?? value.agentId), JSON.stringify(value));
  else if (agentId) localStorage.removeItem(conversationKey + agentId);
  else {
    for (let i=localStorage.length-1;i>=0;i--) {
      const key=localStorage.key(i);
      if (key?.startsWith(conversationKey) && conversationKey) localStorage.removeItem(key);
    }
  }
}

/** Any 401 means the local session is gone; there is no refresh token to retry with. */
function onUnauthorized(): void {
  setToken('');
  window.dispatchEvent(new Event('nexusdesk:session-expired'));
}

export async function request<T>(path: string, init: RequestInit = {}, onHeaders?: (headers: Headers) => void): Promise<T> {
  const headers = new Headers(init.headers);
  headers.set('X-Workspace-ID', workspace);
  const credential = token();
  if (credential) headers.set('Authorization', `Bearer ${credential}`);
  if (init.body && !headers.has('Content-Type')) headers.set('Content-Type', 'application/json');

  const response = await fetch(API_BASE + path, { ...init, headers });
  if (response.status === 401 && credential && token() === credential) onUnauthorized();
  if (response.ok) onHeaders?.(response.headers);
  if (response.status === 204) return undefined as T;

  if (response.ok && response.headers.get('content-type')?.startsWith('application/octet-stream')) return await response.blob() as T;
  const text = await response.text();
  let payload: unknown = null;
  if (text) {
    try {
      payload = JSON.parse(text);
    } catch {
      payload = null;
    }
  }
  if (!response.ok) {
    const detail = (payload as { detail?: unknown } | null)?.detail;
    const code = typeof detail === 'string' ? detail : `http_${response.status}`;
    throw new ApiError(response.status, code);
  }
  return payload as T;
}

/** Authenticated binary fetch for private media such as entity avatars. */
export async function requestBlob(url: string): Promise<Blob> {
  const headers = new Headers();
  headers.set('X-Workspace-ID', workspace);
  const credential = token();
  if (credential) headers.set('Authorization', `Bearer ${credential}`);
  const response = await fetch(url, { headers });
  if (response.status === 401 && credential && token() === credential) onUnauthorized();
  if (!response.ok) throw new ApiError(response.status, `http_${response.status}`);
  return response.blob();
}

export function logout(): Promise<void> {
  const path = token().startsWith('web_sso_') ? '/sso/logout' : '/auth/local/logout';
  return request<void>(path, { method: 'POST' });
}

export interface Me {
  tenant: string;
  role: string;
  actor: string;
  name: string | null;
  user_id: string | null;
  auth_source: string;
  business_id: string | null;
  workspace_id: string | null;
  menu_access?: {items: {allowed: boolean}[]};
  permissions: string[];
}

export function me(): Promise<Me> {
  return request<Me>('/me');
}

export interface AgentProfile {
  employee_no?: string | null;
  job_title?: string | null;
  job_description?: string | null;
  work_status?: string | null;
  department_name?: string | null;
}

export interface Agent {
  id: string;
  name: string;
  description: string;
  published_version: number | null;
  archived: boolean;
  work_enabled?: boolean;
  industry?: string | null;
  tags?: string[] | null;
  profile?: AgentProfile | null;
  team_names?: string[] | null;
  avatar_url?: string | null;
}

export interface AgentPage {
  items: Agent[];
  total: number;
  page: number;
  page_size: number;
}

export function agentCatalog(query: string, page: number, pageSize = 12): Promise<AgentPage> {
  const params = new URLSearchParams({
    status: 'published',
    page: String(page),
    page_size: String(pageSize),
  });
  if (query.trim()) params.set('q', query.trim());
  return request<AgentPage>(`/agents/catalog?${params.toString()}`);
}

export interface Conversation {
  id: string;
  external_id: string;
  mode: string;
  agent_id: string | null;
  source: string;
}

/**
 * `external_id` is unique per (tenant, business, workspace): a repeated value is
 * answered with 409 conversation_exists instead of the existing row, so it can
 * never be used as an idempotency key. A fresh UUID per attempt is required.
 */
export function createConversation(agentId: string): Promise<Conversation> {
  return request<Conversation>('/conversations', {
    method: 'POST',
    body: JSON.stringify({
      external_id: `workspace-${crypto.randomUUID()}`,
      agent_id: agentId,
      source: 'business',
      // State the entry point: `business` alone cannot tell the console whether
      // this chat came from an employee in the workspace or from an API caller.
      channel: 'workspace',
    }),
  });
}

export interface RemoteFile {
  artifact?: {id: string; version: number; sha256: string; mime: string} | null;
  id: string;
  name: string;
  size_bytes: number;
  status: 'parsing' | 'ready' | 'failed';
  chars?: number;
  error?: string;
}

export interface HistoryItem {
  attachments?: RemoteFile[];
  seq: number;
  id: string;
  role: string;
  content: string;
  run_id: string | null;
  created_at: string;
}

export interface FileContext {revision:number; items:RemoteFile[]}

export function replaceFiles(cid:string, revision:number, ids:string[]) {
  return request<FileContext>('/conversations/'+cid+'/attachments',{
    method:'PUT',body:JSON.stringify({revision,attachment_ids:ids})
  });
}

export interface HistoryPage {
  attachment_context?:FileContext;
  items: HistoryItem[];
  has_more: boolean;
}

export function conversationHistory(conversationId: string, limit = 50, before?:number): Promise<HistoryPage> {
  return request<HistoryPage>(`/conversations/${conversationId}/history?limit=${limit}` + (before ? "&before=" + before : ""));
}

export interface SendResult {
  conversation_id: string;
  run: { id: string; status: string } | null;
  handoff?: unknown;
  rejected?: string;
}

/** 202 Accepted. There is no idempotency key: a timeout must be resolved by reading history back. */
export function sendMessage(conversationId: string, content: string, ids: string[] = [], revision?:number): Promise<SendResult> {
  return request<SendResult>(`/conversations/${conversationId}/messages`, {
    method: 'POST',
    body: JSON.stringify({ content, attachment_revision:revision, ...(ids.length ? {attachment_ids: ids} : {}) }),
  });
}

export interface RunEvent {
  id?: number;
  type: string;
  data: Record<string, unknown>;
}

/**
 * Reads the run event stream with fetch — EventSource cannot send the
 * Authorization header. `after` is the last seen event id, so a reconnect
 * resumes instead of replaying. A cursor below the retention floor is answered
 * with 409 event_replay_gap and must be surfaced, never silently reset.
 */
export async function streamRunEvents(
  runId: string,
  after: number,
  signal: AbortSignal,
  onEvent: (event: RunEvent) => void,
): Promise<void> {
  return readEventStream("/runs/"+encodeURIComponent(runId)+"/events?after="+after,signal,onEvent,false);
}

export function streamTraceEvents(
  runId:string, signal:AbortSignal, onEvent:(event:RunEvent)=>void,
):Promise<void>{
  return readEventStream("/runs/"+encodeURIComponent(runId)+"/trace/events",signal,onEvent,true);
}

async function readEventStream(
  path:string,signal:AbortSignal,onEvent:(event:RunEvent)=>void,trace:boolean,
):Promise<void>{
  const headers = new Headers({ 'X-Workspace-ID': workspace });
  const credential = token();
  if (credential) headers.set('Authorization', `Bearer ${credential}`);

  const response = await fetch(API_BASE+path, { headers, signal });
  if (response.status === 401 && credential && token() === credential) onUnauthorized();
  if (!response.ok || !response.body) {
    throw new ApiError(response.status, response.status === 409 ? 'event_replay_gap' : `http_${response.status}`);
  }

  const reader = response.body.getReader();
  const decoder = new TextDecoder();
  let buffer = '';
  for (;;) {
    const { done, value } = await reader.read();
    if (done) break;
    buffer = (buffer + decoder.decode(value, { stream: true })).replaceAll('\r\n', '\n');
    let boundary = buffer.indexOf('\n\n');
    while (boundary >= 0) {
      const block = buffer.slice(0, boundary);
      buffer = buffer.slice(boundary + 2);
      const lines = block.split('\n');
      const cursor = lines.find(line => line.startsWith('id: '));
      const id = cursor ? Number(cursor.slice(4)) : undefined;
      const type = lines.find(line => line.startsWith('event: '))?.slice(7);
      const raw = lines.find(line => line.startsWith('data: '))?.slice(6);
      if (type && raw && (trace ? type.startsWith('trace.') :
        Number.isFinite(id) || (type === 'model.delta' && !cursor))) {
        try {
          onEvent({ id, type, data: JSON.parse(raw) as Record<string, unknown> });
        } catch {
          // A malformed frame must not kill the stream; the next boundary still parses.
        }
      }
      boundary = buffer.indexOf('\n\n');
    }
  }
}
