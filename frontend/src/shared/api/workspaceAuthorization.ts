import type { ConsoleRole } from './rolesConsole';
import { api, type ToolCatalog } from './client';

export interface AuthorizationWorkspace {
  workspace_id: string;
  name: string;
}

export interface BusinessRole extends Pick<ConsoleRole, 'id' | 'name' | 'code' | 'builtin' | 'scope_type'> {
  retired_at: string | null;
}

export interface MemberBusinessRole {
  member_id: string;
  id: string;
  name: string;
}

export interface AuthorizationMember {
  id: string;
  name: string;
  role: string | null;
  enabled: boolean;
}

export interface WorkspaceLibrary {
  id: string;
  name: string;
  enrolled: boolean;
  enabled?: boolean;
}

export interface ResourcePresentation {
  resource_name?: string | null;
  version_label?: string | null;
  is_current_version?: boolean | null;
}

export type RuleState = 'ACTIVE' | 'SCHEDULED' | 'REVOKED' | 'EXPIRED' | 'DISABLED';
export interface RuleSubject {
  type: 'USER' | 'ROLE' | 'ORGANIZATION' | 'DEPARTMENT';
  id: string;
}

export interface RuleFilters {
  resourceId?: string;
  version?: string;
  subject?: RuleSubject;
  state?: RuleState;
}

export interface GrantResource extends ResourcePresentation {
  resource_type: 'TOOL' | 'SKILL' | 'CONNECTOR' | 'MENU';
  connector_resource?: string | null;
  resource_id: string;
  resource_version: string;
  action: 'INVOKE' | 'USE' | 'ACCESS';
  tool_name?: string;
}

export interface WorkspaceResources {
  workspace_id: string;
  authorization_mode: string;
  knowledge_protection: boolean;
  reviewed_skill_authoring: boolean;
  items: GrantResource[];
}

export interface AuthorizationRule {
  id: string;
  subject_type: string;
  subject_id: string;
  subject_name?: string | null;
  action: string;
  effect: string;
  status: string;
  rule_state?: RuleState;
  effective_at?: string | null;
  expires_at: string | null;
}

export interface MenuDecision {
  id: string;
  resource_id: string;
  resource_version: string;
  group: string;
  label_key: string;
  allowed: boolean;
  sources: string[];
}

export interface MenuAccess { items: MenuDecision[] }

export interface ResourceGrant extends AuthorizationRule, ResourcePresentation {
  resource_type: GrantResource['resource_type'];
  resource_id: string;
  resource_version: string;
}

export interface LibraryBinding extends AuthorizationRule {
  target_kind: 'KB' | 'DOCUMENT';
  target_id: string;
}

export interface WorkspaceLibraryBinding extends LibraryBinding {
  library_id: string | null;
  library_name: string | null;
  document_title: string | null;
}

export interface AuthorizationPage<T> {
  items: T[];
  has_more: boolean;
  total?: number;
}

export interface LibraryRules extends AuthorizationPage<LibraryBinding> {
  enrolled: boolean;
  documents: { document_id: string; title?: string }[];
}

const root = '/authorization/workspace';

function ruleParams(offset: number, { subject, state }: RuleFilters) {
  return new URLSearchParams({
    offset: String(offset),
    ...(subject ? { subject_type: subject.type, subject_id: subject.id } : {}),
    ...(state ? { rule_state: state } : {}),
  });
}

export function authorizationWorkspaces() {
  return api<{ items: AuthorizationWorkspace[] }>(root + '/workspaces');
}

export function workspaceAuthorization(workspace: string) {
  function send<T>(path: string, method = 'GET', payload?: unknown, extraHeaders?: Record<string, string>) {
    return api<T>(path, {
      method,
      headers: { 'X-Workspace-ID': workspace, ...extraHeaders },
      body: payload === undefined ? undefined : JSON.stringify(payload),
    });
  }

  return {
    memberRoles: (ids: string[], signal?: AbortSignal) => api<{ items: MemberBusinessRole[] }>(
      root + '/member-roles?' + new URLSearchParams(ids.map(id => ['member_id', id])),
      { headers: { 'X-Workspace-ID': workspace }, signal }),
    roles: () => send<{ items: BusinessRole[] }>(root + '/roles'),
    createRole: (name: string) => send(root + '/roles', 'POST', { name }),
    renameRole: (id: string, name: string, revision?: number) =>
      send(root + '/roles/' + id + (revision === undefined ? '' : '?expected_revision=' + revision), 'PATCH', { name }),
    retireRole: (id: string, revision?: number) =>
      send(root + '/roles/' + id + (revision === undefined ? '' : '?expected_revision=' + revision), 'DELETE'),
    assignments: (id: string) => send<{ items: AuthorizationMember[] }>(root + '/roles/' + id + '/members'),
    setMember: (role: string, member: string, assigned: boolean) =>
      send(root + '/roles/' + role + '/members/' + member, assigned ? 'PUT' : 'DELETE'),
    members: (q: string) => send<{ items: AuthorizationMember[] }>('/members?' + new URLSearchParams({ q, page_size: '100' })),
    menus: () => send<MenuAccess>(root + '/menus'),
    menuAccess: () => send<MenuAccess>(root + '/menu-access'),
    resources: () => send<WorkspaceResources>(root + '/resources'),
    skillInventory: () => send<{ total: number }>('/skills?page=1&page_size=1'),
    createReviewedSkill: () => send<{ key: string }>('/skills', 'POST', {
      mode: 'professional',
      definition: {
        type: 'query', trigger: 'agent_auto', instructions: 'Ticket lookup query',
        parameters: [{ name: 'ticket_id', type: 'string', required: true }],
        dependencies: { tool_names: ['ticket_lookup'] },
        output: { format: 'json', schema: { type: 'object' } },
      },
    }),
    grants: (offset: number, type: GrantResource['resource_type'], filters: RuleFilters) => {
      const query = ruleParams(offset, filters);
      query.set('resource_type', type);
      if (type === 'CONNECTOR') query.set('include_tools', 'true');
      if (filters.resourceId) query.set('resource_id', filters.resourceId);
      if (filters.version) query.set('resource_version', filters.version);
      return send<AuthorizationPage<ResourceGrant>>(root + '/grants?' + query);
    },
    knowledgeRules: (offset: number, filters: RuleFilters) => {
      const query = ruleParams(offset, filters);
      if (filters.resourceId) query.set('library_id', filters.resourceId);
      return send<AuthorizationPage<WorkspaceLibraryBinding>>(root + '/knowledge-rules?' + query);
    },
    connectorCatalog: () => send<ToolCatalog>('/agents/tool-catalog'),
    libraries: () => send<{ items: WorkspaceLibrary[] }>(root + '/libraries'),
    libraryRules: (id: string, offset: number, roleId?: string) =>
      send<LibraryRules>(root + '/libraries/' + id + '/acl?' + new URLSearchParams({
        offset: String(offset), ...(roleId ? { role_id: roleId } : {}),
      })),
    protectLibrary: (id: string) => send(root + '/libraries/' + id + '/enrollment', 'PUT'),
    createGrant: (resource: GrantResource, subject_type: string, subject_id: string, effect: string, expires_at: string | null) =>
      send('/authorization/grants', 'POST', {
        resource_id: resource.resource_id, resource_type: resource.resource_type,
        resource_version: resource.resource_version, action: resource.action,
        subject_type, subject_id, effect, expires_at,
        effective_at: new Date().toISOString(), reason: 'WORKSPACE_CONSOLE',
      }),
    revokeGrant: (id: string) => send('/authorization/grants/' + id, 'DELETE'),
    createBinding: (body: Pick<LibraryBinding, 'target_id' | 'target_kind' | 'subject_type' | 'subject_id' | 'action' | 'effect' | 'expires_at'>) =>
      send('/knowledge-workspace/acl/bindings', 'POST', body, { 'Idempotency-Key': crypto.randomUUID() }),
    revokeBinding: (id: string) => send('/knowledge-workspace/acl/bindings/' + id, 'DELETE'),
  };
}

export type WorkspaceAuthorizationClient = ReturnType<typeof workspaceAuthorization>;
