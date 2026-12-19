import { api } from './client';
import type { BusinessRole, RuleState } from './workspaceAuthorization';

export interface RoleRule {
  id: string;
  resource_type: string;
  resource_id: string;
  resource_version: string;
  action: string;
  state: RuleState;
  effect: 'ALLOW' | 'DENY';
  expires_at: string | null;
  effective_at: string | null;
}

export interface ConsoleRole {
  id: string;
  name: string;
  code: string | null;
  builtin: boolean;
  scope_type: 'TENANT' | 'WORKSPACE';
  is_protected: boolean;
  retired: boolean;
  actions: string[];
  member_ids: string[];
  rules: RoleRule[];
  affected_workspaces?: { business_id: string; workspace_id: string; members: number; rules: number }[];
}

export interface RoleDirectory {
  items: ConsoleRole[];
  members: { id: string; name: string; role: string | null }[];
  revision: number;
  action_codes?: string[];
  action_registry?: Record<string, {
    scope: 'TENANT' | 'WORKSPACE';
    inheritable: boolean;
    assignable: boolean;
    delegable: boolean;
  }>;
  editable_actions: string[];
}

export interface DepartmentSelection {
  ids: string[];
  department: { id: string; namespace: string; name: string };
}

export interface RoleBatch {
  department_id?: string;
  member_ids: string[];
  add: string[];
  remove: string[];
  revision: number;
}

export interface RolePreview {
  digest: string;
  expires_at: number;
  changes: {
    member_id: string;
    gained: string[];
    lost: string[];
    added: string[];
    removed: string[];
    winning_rules?: {
      id: string;
      effect: string;
      subject_type: string;
      subject_id: string;
      target: string;
    }[];
  }[];
}

function send<T>(workspace: string, path: string, body?: unknown, key?: string, method = 'POST') {
  return api<T>('/authorization' + path, {
    method: body ? method : 'GET',
    headers: { 'X-Workspace-ID': workspace, ...(key ? { 'Idempotency-Key': key } : {}) },
    body: body ? JSON.stringify(body) : undefined,
  });
}

export function listConsoleRoles(workspace: string) {
  return send<RoleDirectory>(workspace, '/console/roles');
}

export function previewRoleBatch(workspace: string, input: RoleBatch) {
  return send<RolePreview>(workspace, '/roles/preview', input);
}

export function commitRoleBatch(
  workspace: string,
  input: RoleBatch,
  preview: RolePreview,
  confirmLoss: boolean,
  key: string,
) {
  return send<{ event_id: string }>(
    workspace,
    '/members/roles/batch',
    {
      ...input,
      digest: preview.digest,
      expires_at: preview.expires_at,
      confirm_loss: confirmLoss,
    },
    key,
  );
}

export function createConsoleRole(workspace: string, name: string) {
  return send<BusinessRole>(workspace, '/workspace/roles', { name });
}

export function saveRoleActions(
  workspace: string,
  id: string,
  revision: number,
  actions: string[],
  confirmLoss: boolean,
) {
  return send(
    workspace,
    '/roles/' + id + '/actions',
    { revision, actions, confirm_loss: confirmLoss },
    undefined,
    'PUT',
  );
}
