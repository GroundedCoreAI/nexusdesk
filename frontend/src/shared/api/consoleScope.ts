export interface ConsoleWorkspace {
  business_id: string;
  workspace_id: string;
  name: string;
}

const scopeKey = 'nexusdesk-console-workspace';

export function eligibleScopes(items?: ConsoleWorkspace[]) {
  return items?.filter(row => row.business_id === 'customer-service') ?? [];
}

export function currentWorkspace() {
  return sessionStorage.getItem(scopeKey);
}

export function selectWorkspace(id?: string) {
  if (id) sessionStorage.setItem(scopeKey, id);
  else sessionStorage.removeItem(scopeKey);
}

export function scopedHeaders(initial?: HeadersInit) {
  const headers = new Headers(initial);
  const workspace = currentWorkspace();
  if (workspace && !headers.has('X-Workspace-ID')) headers.set('X-Workspace-ID', workspace);
  return headers;
}
