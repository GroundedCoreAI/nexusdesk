import { api } from './client';

const root = '/authorization/governance';
type BatchStore = 'grants' | 'knowledge';

export interface GovernanceCapabilities {
  workspace_id: string;
  read: boolean;
  export: boolean;
  preview: boolean;
  commit: boolean;
}

export interface DecisionMetadata {
  correlation_id: string;
  created_at: string;
  resource_type: string | null;
  action: string | null;
  decision: string | null;
  reason_code: string | null;
  policy_version: string | null;
}

export interface DecisionPage {
  items: DecisionMetadata[];
  cursor: string | null;
}

export interface BatchPreview {
  id: string;
  revision: number;
  creates: number;
  revokes: number;
  expires_at: string;
}

interface BatchResult {
  ids: string[];
  changed: boolean[];
  revision: number;
}

export const governanceCapabilities = (signal: AbortSignal) =>
  api<GovernanceCapabilities>(root + '/capabilities', { signal });

export function governanceDecisionPage(
  workspace: string, cursor: string | null, correlation: string, exported = false,
) {
  const query = new URLSearchParams({ limit: '25' });
  if (correlation) query.set('correlation_id', correlation);
  if (cursor) query.set('cursor', cursor);
  const suffix = exported ? '/export' : '';
  return api<DecisionPage>(root + '/decisions' + suffix + '?' + query, {
    headers: { 'X-Workspace-ID': workspace },
  });
}

export function previewGovernanceBatch(workspace: string, store: BatchStore, body: unknown) {
  return api<BatchPreview>(`${root}/${store}/batches/preview`, {
    method: 'POST',
    headers: { 'X-Workspace-ID': workspace },
    body: JSON.stringify(body),
  });
}

export function commitGovernanceBatch(
  workspace: string, store: BatchStore, preview: string, replay: string, body: unknown,
) {
  return api<BatchResult>(`${root}/${store}/batches/${encodeURIComponent(preview)}/commit`, {
    method: 'POST',
    headers: { 'X-Workspace-ID': workspace, 'Idempotency-Key': replay },
    body: JSON.stringify(body),
  });
}
