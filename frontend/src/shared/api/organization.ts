import { api } from './client';

export interface Department {
  id: string;
  name: string;
  parent_id: string | null;
  lead_user_id?: string | null;
  member_ids: string[];
  created_at?: string;
  source: 'local' | 'synced';
  namespace: string;
  policies?: {
    id: string;
    action: 'READ' | 'SEARCH';
    effect: 'ALLOW' | 'DENY';
    target_id: string;
    expires_at: string | null;
  }[];
}
export interface DirectoryMember {
  id: string;
  name: string;
  enabled: boolean;
  username: string | null;
  roles: string[];
}
export interface Directory {
  revision: number;
  items: Department[];
  members: DirectoryMember[];
  sync: {
    status: 'unavailable' | 'ready' | 'stale' | 'quarantined';
    namespace?: string;
    observed_at?: string;
  };
}
export interface DepartmentEdit {
  id?: string;
  name?: string;
  parent_id?: string | null;
  lead_user_id?: string | null;
  retire?: boolean;
  operation?: 'add' | 'remove' | 'transfer';
  member_ids?: string[];
  destination_id?: string;
}
export interface DepartmentReview {
  id: string | null;
  before: string[];
  after: string[];
  digest: string;
}

export const directoryNodes = (workspace: string, signal?: AbortSignal) =>
  api<Directory>('/authorization/directory/nodes', {
    headers: { 'X-Workspace-ID': workspace },
    signal,
  });

export function changeDepartment(
  workspace: string,
  revision: number,
  { id, ...body }: DepartmentEdit,
  confirmation?: { digest: string; key: string },
) {
  const root = '/authorization/local-departments';
  const path = id ? root + '/' + encodeURIComponent(id) + (body.operation ? '/members' : '') : root;
  return api<DepartmentReview>(path, {
    method: id && !body.operation ? 'PATCH' : 'POST',
    headers: {
      'X-Workspace-ID': workspace,
      ...(confirmation && { 'Idempotency-Key': confirmation.key }),
    },
    body: JSON.stringify({ ...body, revision, preview: !confirmation, digest: confirmation?.digest }),
  });
}
