import { createPortal } from 'react-dom';
import { ExportOutlined, PlusOutlined, SafetyCertificateOutlined } from '@ant-design/icons';
import { MenuVisibility, refreshMenuAccess } from '../../app/menuAccess';
import { MenuTree, MenuVerification } from './MenuPages';
import { useCallback, useContext, useState } from 'react';
import { Alert, Button, Descriptions, Drawer, Form, Modal, Popconfirm, Radio, Select, Space, Table, Tag } from 'antd';
import { useTranslation } from 'react-i18next';
import { dateTime } from '../../i18n';
import type {
  AuthorizationPage, BusinessRole, GrantResource, ResourceGrant, RuleFilters, RuleState,
  RuleSubject, WorkspaceAuthorizationClient, WorkspaceLibraryBinding,
} from '../../shared/api/workspaceAuthorization';
import type { ConsoleRole } from '../../shared/api/rolesConsole';
import { RoleLibraryScope } from './RoleLibraryScope';
import { ResourceAuthorizationCheck } from './AuthorizationCheck';
import { ErrorAlert, PolicyForm, type PolicyFields, useMutation, useRequest } from './workspaceRuleControls';
import './workspace-rule-panel.css';

type ResourceType = Exclude<GrantResource['resource_type'], 'TOOL'> | 'KNOWLEDGE';
type ListedRule = WorkspaceLibraryBinding | ResourceGrant;

interface ResourceChoice {
  id: string;
  label: string;
  secondary?: string;
  grant?: GrantResource;
  enrolled?: boolean;
  enabled?: boolean;
}

interface EditorFields extends PolicyFields {
  resource: string;
  target?: string;
  action?: string;
}

const views = {
  KNOWLEDGE: { tab: 'knowledge', select: 'selectLibrary', link: 'knowledgePage', path: '#/knowledge/manage' },
  MENU: { tab: 'menu', select: 'menu', link: '', path: '' },
  SKILL: { tab: 'skill', select: 'selectSkillResource', link: 'skillsPage', path: '#/skills' },
  CONNECTOR: { tab: 'connector', select: 'selectConnector', link: 'connectorCenter', path: '#/tools' },
} as const;

const toolLabels: Record<string, string> = {
  'tool:customer.ticket.lookup': 'ticketLookupName',
  'tool:knowledge.search': 'knowledgeSearchName',
};
const states: RuleState[] = ['ACTIVE', 'SCHEDULED', 'EXPIRED', 'REVOKED', 'DISABLED'];
const ns = 'workspaceAuthorization.';

function KnowledgeTarget({ client, documentNames }: {
  client: WorkspaceAuthorizationClient;
  documentNames?: Map<string, string>;
}) {
  const { t } = useTranslation();
  const form = Form.useFormInstance<EditorFields>();
  const id = Form.useWatch('resource', form) as string | undefined;
  const documents = useRequest(useCallback(() => id ? client.libraryRules(id, 0) : Promise.resolve(undefined), [client, id]));
  return <>
    {documents.failed && <Alert type="error" showIcon title={t(ns + 'requestFailed')}
      action={<Button onClick={documents.refresh}>{t(ns + 'retryRules')}</Button>} />}
    <Form.Item name="target" label={t(ns + 'ruleTarget')} rules={[{ required: true }]}>
      <Select aria-label={t(ns + 'ruleTarget')} disabled={!id || documents.failed} loading={!!id && documents.loading}
        options={id ? [{ value: id, label: t(ns + 'wholeLibrary') },
          ...(documents.data?.documents ?? []).map(item => ({
            value: item.document_id,
            label: documentNames?.get(item.document_id) || item.title || t(ns + 'unknownDocument'),
          })),
        ] : []} />
    </Form.Item>
    <Form.Item name="action" label={t(ns + 'action')} rules={[{ required: true }]}>
      <Select options={['READ', 'SEARCH'].map(value => ({ value, label: t(ns + value) }))} />
    </Form.Item>
  </>;
}

interface RuleEditorProps {
  type: ResourceType;
  resources: ResourceChoice[];
  selectedId?: string;
  subject?: RuleSubject;
  fixedSubject?: boolean;
  documentNames?: Map<string, string>;
  roles: BusinessRole[];
  client: WorkspaceAuthorizationClient;
  busy: boolean;
  save: (values: EditorFields) => void;
}

function LibraryAccess({ library, available, busy, configure }: {
  library: ResourceChoice;
  available?: boolean;
  busy: boolean;
  configure: () => Promise<void>;
}) {
  const { t } = useTranslation();
  const [confirming, setConfirming] = useState(false);
  const restricted = Boolean(library.enrolled);
  return <section className="library-access">
    <div className="library-access-heading">
      <strong>{t(ns + 'libraryAccess')}</strong>
      {!restricted && available && <Button disabled={busy} onClick={() => setConfirming(true)}>
        {t(ns + 'protect')}
      </Button>}
    </div>
    <Radio.Group aria-label={t(ns + 'libraryAccess')} value={restricted ? 'restricted' : 'workspace'}
      onChange={() => setConfirming(true)}>
      <Radio value="workspace" disabled={restricted}>
        <strong>{t(ns + 'unprotectedLibrary')}</strong>
        <span className="library-access-help">{t(ns + 'unprotected')}</span>
      </Radio>
      <Radio value="restricted" disabled={!restricted && (!available || busy)}>
        <strong>{t(ns + 'protectedLibrary')}</strong>
        <span className="library-access-help">{t(ns + 'restrictedHelp')}</span>
      </Radio>
    </Radio.Group>
    {available === false && !restricted && <div className="library-access-help">{t(ns + 'knowledgeUnavailable')}</div>}
    <Modal open={confirming && !restricted && !!available} title={t(ns + 'protectConfirm')}
      okText={t(ns + 'confirmAccess')} confirmLoading={busy} cancelButtonProps={{ disabled: busy }}
      onCancel={() => { if (!busy) setConfirming(false); }}
      onOk={async () => { await configure(); setConfirming(false); }}>
      <strong>{library.label}</strong>
      <Alert showIcon type="warning" title={t(ns + 'accessWarning')} />
    </Modal>
  </section>;
}

function EditorResource({ resources, fixed, knowledge }: { resources: ResourceChoice[]; fixed: boolean; knowledge: boolean }) {
  const { t } = useTranslation();
  const form = Form.useFormInstance<EditorFields>();
  return <Form.Item name="resource" label={t(ns + 'resource')} rules={[{ required: true }]}>
    <Select aria-label={t(ns + 'resource')} disabled={fixed} showSearch optionFilterProp="label"
      onChange={id => { if (knowledge) form.setFieldValue('target', id); }}
      options={resources.map(resource => ({
        value: resource.id, label: [resource.label, resource.secondary].filter(Boolean).join(' · '),
      }))} />
  </Form.Item>;
}

function RuleEditor({ type, resources, selectedId, subject, fixedSubject, documentNames, roles, client, busy, save }: RuleEditorProps) {
  const { t } = useTranslation();
  return <PolicyForm<EditorFields> client={client} roles={roles} busy={busy}
    initialValues={{ resource: selectedId, target: type === 'KNOWLEDGE' ? selectedId : undefined }}
    subject={subject} fixedSubject={fixedSubject} save={save}>
    <EditorResource resources={resources} fixed={Boolean(selectedId)} knowledge={type === 'KNOWLEDGE'} />
    {type === 'KNOWLEDGE' ? <KnowledgeTarget client={client} documentNames={documentNames} />
      : <p>{t(ns + 'action')} <Tag>{t(ns + (type === 'MENU' ? 'ACCESS' : type === 'SKILL' ? 'USE' : 'INVOKE'))}</Tag></p>}
  </PolicyForm>;
}

export interface WorkspaceRulePanelProps {
  type: ResourceType;
  client: WorkspaceAuthorizationClient;
  roles: BusinessRole[];
  workspace: string;
  fixedLibraryId?: string;
  actions?: HTMLDivElement | 'inline' | null;
  legacyTool?: boolean;
  documentNames?: Map<string, string>;
  fixedRole?: ConsoleRole;
  onChanged?: () => void;
  initialSubject?: RuleSubject;
  onClearLinkedRole?: () => void;
  initialVerification?: boolean;
}

export function WorkspaceRulePanel({
  type, client, roles, workspace, fixedLibraryId, actions, legacyTool, documentNames, fixedRole, onChanged, initialSubject, onClearLinkedRole, initialVerification,
}: WorkspaceRulePanelProps) {
  const { t } = useTranslation();
  const [selection, setSelection] = useState<string>();
  const [subject, setSubject] = useState(initialSubject);
  const [selectedSubjectLabel, setSelectedSubjectLabel] = useState<string>();
  const [state, setState] = useState<RuleState>();
  const [offset, setOffset] = useState(0);
  const [memberSearch, setMemberSearch] = useState('');
  const [checking, setChecking] = useState(Boolean(initialVerification));
  const [editing, setEditing] = useState(false);
  const [details, setDetails] = useState<ListedRule>();
  const view = views[type];
  const visible = useContext(MenuVisibility);
  const menus = useRequest(useCallback(() => type === 'MENU' ? client.menus()
    : Promise.resolve(undefined), [client, type]));
  const pages = menus.data?.items ?? [];
  const resourceId = fixedLibraryId || selection || pages[0]?.resource_id;
  const [toolOnly, setToolOnly] = useState(legacyTool);
  const grantCatalog = useRequest(useCallback(() => type !== 'MENU' ? client.resources()
    : Promise.resolve(undefined), [client, type]));
  const libraries = useRequest(useCallback(() => type === 'KNOWLEDGE' ? client.libraries()
    : Promise.resolve(undefined), [client, type]));
  const catalog = useRequest(useCallback(() => type === 'CONNECTOR' ? client.connectorCatalog()
    : Promise.resolve(undefined), [client, type]));
  const members = useRequest(useCallback(() => fixedRole ? Promise.resolve(undefined)
    : client.members(memberSearch), [client, memberSearch, fixedRole]));
  const action = useMutation();

  const connectors = catalog.data?.connectors ?? [];
  const tools = new Map(connectors.flatMap(connector => connector.tools).map(tool => [tool.name, tool.display_name]));
  const currentGrants: GrantResource[] = type === 'MENU'
    ? pages.map(page => ({
      resource_type: 'MENU', resource_id: page.resource_id, resource_version: page.resource_version,
      resource_name: t(page.label_key), action: 'ACCESS',
    }))
    : grantCatalog.data?.items.filter(item => item.resource_type === type
      || (type === 'CONNECTOR' && item.resource_type === 'TOOL')) ?? [];
  const connectorNames = new Map(connectors.map(item => ['connector:' + item.id,
    item.name || t(item.kind === 'builtin' ? '平台内置' : '服务端配置')]));
  const noGrantableSkills = type === 'SKILL' && !!grantCatalog.data && !currentGrants.length;
  const inventory = useRequest(useCallback(() => noGrantableSkills
    ? client.skillInventory() : Promise.resolve(undefined), [client, noGrantableSkills]));
  const grantsById = new Map(currentGrants.map(item => [item.resource_id, item]));

  function grantName(row: Pick<ResourceGrant, 'resource_id' | 'resource_name'>) {
    const key = toolLabels[row.resource_id];
    const catalogName = tools.get(grantsById.get(row.resource_id)?.tool_name ?? '');
    const canonicalName = grantsById.get(row.resource_id)?.tool_name;
    if (catalogName && catalogName !== canonicalName) return catalogName;
    return row.resource_name || grantsById.get(row.resource_id)?.resource_name || connectorNames.get(row.resource_id) || (key ? t(ns + key) : t(ns + 'unknownResource'));
  }

  function scopeLabel(id: string) {
    const item = grantsById.get(id);
    if (type === 'MENU') return t(ns + 'ACCESS');
    if (item?.resource_type === 'TOOL') {
      const parent = item.connector_resource && connectorNames.get(item.connector_resource);
      return parent ? t(ns + 'tools') + ' · ' + parent : t(ns + (item.connector_resource ? 'tools' : 'independentTool'));
    }
    return t(ns + 'wholeConnector');
  }

  const available: ResourceChoice[] = type === 'KNOWLEDGE'
    ? (libraries.data?.items ?? []).map(library => ({
      id: library.id, label: library.name, enrolled: library.enrolled, enabled: library.enabled,
      secondary: t(ns + (library.enrolled ? 'protectedLibrary' : 'unprotectedLibrary')),
    }))
    : [
      ...currentGrants.slice().sort((a, b) => Number(a.resource_type === 'TOOL') - Number(b.resource_type === 'TOOL')).map(item => ({
        id: item.resource_id, label: grantName(item), grant: item,
        secondary: type === 'SKILL' ? item.version_label ?? undefined : scopeLabel(item.resource_id),
      })),
      ...Array.from(connectorNames).filter(([id]) => type === 'CONNECTOR' && !grantsById.has(id))
        .map(([id, label]) => ({ id, label })),
    ];
  const selected = available.find(item => item.id === resourceId);
  const eligible = available.filter(item => type === 'KNOWLEDGE' ? item.enrolled && item.enabled !== false : item.grant);
  const canCreate = Boolean(resourceId ? selected && eligible.includes(selected) : eligible.length);
  const version = type === 'CONNECTOR' ? selected?.grant?.resource_version : undefined;
  const rules = useRequest<AuthorizationPage<ListedRule>>(useCallback(() => {
    const filters: RuleFilters = { resourceId, version, subject, state };
    if (type === 'MENU' && !resourceId) return Promise.resolve({ items: [], has_more: false });
    return type === 'KNOWLEDGE' ? client.knowledgeRules(offset, filters)
      : client.grants(offset, type === 'CONNECTOR' && toolOnly && !resourceId ? 'TOOL' : type, filters);
  }, [client, offset, resourceId, state, subject, type, version, toolOnly]));

  const subjectOptions = [
    ...roles.filter(role => !role.retired_at).map(role => ({
      type: 'ROLE' as const, id: role.id, label: role.builtin ? t('roleConsole.' + role.code) : role.name,
    })),
    ...(members.data?.items ?? []).map(member => ({ type: 'USER' as const, id: member.id, label: member.name })),
  ].map(option => ({ ...option, value: option.type + ':' + option.id }));
  const subjectValue = subject && subject.type + ':' + subject.id;
  if (subject && subjectValue && !subjectOptions.some(option => option.value === subjectValue) && subject.type === 'USER') {
    subjectOptions.push({ ...subject, type: 'USER', label: selectedSubjectLabel || t(ns + 'unknownSubject'), value: subjectValue });
  }

  function describe(row: ListedRule) {
    if ('target_kind' in row) {
      return {
        title: row.library_name || t(ns + 'unknownLibrary'),
        subtitle: row.target_kind === 'KB' ? t(ns + 'wholeLibrary')
          : row.document_title || documentNames?.get(row.target_id) || t(ns + 'unknownDocument'),
        id: row.target_id,
        libraryId: row.library_id,
        release: null,
      };
    }
    const subtitle = type === 'SKILL'
      ? row.version_label ? row.version_label + ' · ' + t(ns + (row.is_current_version ? 'currentRelease' : 'historicalRelease'))
        : t(ns + 'unresolvedRelease')
      : row.resource_type === 'TOOL' && !grantsById.has(row.resource_id) ? t(ns + 'tools') : scopeLabel(row.resource_id);
    return { title: grantName(row), subtitle, id: row.resource_id, libraryId: null, release: row.resource_version };
  }

  function subjectName(row: ListedRule) {
    const role = row.subject_type === 'ROLE' && roles.find(item => item.id === row.subject_id);
    if (role) return role.builtin ? t('roleConsole.' + role.code) : role.name;
    return row.subject_name ?? t(ns + 'unknownSubject');
  }

  function create(values: EditorFields) {
    const choice = eligible.find(item => item.id === values.resource);
    if (!choice) return;
    if (fixedRole && (values.subject_type !== 'ROLE' || values.subject_id !== fixedRole.id)) return;
    const expiry = values.expires_at?.toISOString() ?? null;
    if (type === 'KNOWLEDGE' && values.target && values.action) {
      const target = values.target;
      const actionName = values.action;
      void action.run(() => client.createBinding({
        target_kind: target === choice.id ? 'KB' : 'DOCUMENT', target_id: target,
        subject_type: values.subject_type, subject_id: values.subject_id,
        effect: values.effect, action: actionName, expires_at: expiry,
      }), () => {
        setEditing(false);
        setOffset(0);
        rules.refresh();
        onChanged?.();
      });
    } else if (choice.grant) {
      const grant = choice.grant;
      void action.run(() => client.createGrant(grant, values.subject_type, values.subject_id, values.effect, expiry),
        () => {
          if (type === 'MENU') refreshMenuAccess();
          if (grant.resource_type === 'CONNECTOR') setToolOnly(false);
          setEditing(false); setOffset(0); rules.refresh();
          onChanged?.();
        });
    }
  }

  function clearFilters() {
    if (type !== 'MENU') setSelection(undefined);
    setToolOnly(false);
    if (!fixedRole) setSubject(undefined);
    setSelectedSubjectLabel(undefined);
    setState(undefined);
    setOffset(0);
    onClearLinkedRole?.();
  }

  function rowState(row: ListedRule) {
    return row.rule_state ?? row.status;
  }

  function revoke(row: ListedRule) {
    void action.run(() => type === 'KNOWLEDGE' ? client.revokeBinding(row.id) : client.revokeGrant(row.id),
      () => {
        if (type === 'MENU') refreshMenuAccess();
        if (state && offset && rules.data?.items.length === 1) setOffset(offset - 50);
        rules.refresh();
        onChanged?.();
      });
  }

  const catalogFailed = menus.failed || grantCatalog.failed || libraries.failed || catalog.failed || members.failed;
  const filtered = Boolean((selection && type !== 'MENU') || (!fixedRole && subject) || state || toolOnly);
  const activeRule = details && describe(details);

  const controls = <div className="authorization-rule-actions">
    {view.path && visible(view.path.split('/')[1]) && <Button type="link" href={view.path}
      target="_blank" rel="noopener noreferrer" onClick={event => {
        // Only a blank same-origin document inherits the session. Detach the
        // opener before loading the fixed center destination.
        const tab = window.open('about:blank', '_blank');
        if (!tab) return;
        event.preventDefault();
        tab.opener = null;
        tab.location.replace(new URL(view.path, window.location.href).href);
      }} icon={<ExportOutlined aria-hidden />} iconPlacement="end">{t(ns + view.link)}</Button>}
    <Button icon={<SafetyCertificateOutlined aria-hidden />} onClick={() => setChecking(true)}>
      {t(fixedRole ? 'roleConsole.checkSelf' : ns + 'check')}
    </Button>
    <Button type="primary" icon={<PlusOutlined aria-hidden />} disabled={!canCreate}
      onClick={() => setEditing(true)}>{t(ns + 'addRule')}</Button>
  </div>;

  return <div className={type === 'MENU' ? 'authorization-menu-layout' : undefined}>
    {actions === 'inline' ? controls : actions && createPortal(controls, actions)}
    {type === 'MENU' && <MenuTree pages={pages} value={resourceId}
      change={id => { setSelection(id); setOffset(0); }} />}
    <div className="authorization-rule-panel">
    {type === 'MENU' && <div className="authorization-menu-title">
      <strong>{selected?.label}</strong> <Tag color="blue">{t(ns + 'ACCESS')}</Tag>
    </div>}
    <ErrorAlert error={!editing ? action.error : ''} />
    <div className="authorization-rule-toolbar workspace-controls">
      <div className="authorization-rule-controls">
        {type !== 'MENU' && !fixedLibraryId && !noGrantableSkills && <Select value={selection} aria-label={t(ns + view.select)} showSearch allowClear
          loading={type === 'KNOWLEDGE' ? libraries.loading : grantCatalog.loading || catalog.loading}
          placeholder={t(ns + view.select)} optionFilterProp="label" disabled={editing}
          options={available.map(item => ({
            value: item.id, label: [item.label, item.secondary].filter(Boolean).join(' · '),
          }))} onChange={id => { setSelection(id); setToolOnly(false); setOffset(0); }} />}
        {toolOnly && <Tag closable onClose={() => setToolOnly(false)}>{t(ns + 'tools')}</Tag>}
        {!fixedRole && <Select aria-label={t(ns + 'ruleSubjectFilter')} value={subjectValue} placeholder={t(ns + 'ruleSubjectFilter')}
          allowClear showSearch onSearch={setMemberSearch} filterOption={(search, option) =>
            option?.type === 'USER' || Boolean(option?.label.toLocaleLowerCase().includes(search.toLocaleLowerCase()))}
          options={subjectOptions} onChange={value => {
            const match = subjectOptions.find(item => item.value === value);
            setSubject(match && { type: match.type, id: match.id });
            setSelectedSubjectLabel(match?.label);
            setOffset(0);
            if (!match && initialSubject) onClearLinkedRole?.();
          }} />}
        <Select aria-label={t(ns + 'ruleStatusFilter')} value={state} placeholder={t(ns + 'ruleStatusFilter')}
          allowClear options={states.map(value => ({ value, label: t(ns + value) }))}
          onChange={value => { setState(value); setOffset(0); }} />
        {filtered && <Button type="link" onClick={clearFilters}>{t(ns + 'clearRuleFilters')}</Button>}
      </div>
      {fixedLibraryId && <Button type="primary" disabled={!canCreate} onClick={() => setEditing(true)}>{t(ns + 'addRule')}</Button>}
    </div>
    {noGrantableSkills && <Alert showIcon type="info"
      title={t(ns + (inventory.data?.total === 0 ? 'emptySkillLibrary' : 'noGrantableSkills'))}
      description={t(ns + 'skillEligibility')} />}
    {catalogFailed && <Alert showIcon type="warning" title={t(ns + 'catalogUnavailable')}
      action={<Button onClick={() => { menus.refresh(); grantCatalog.refresh(); libraries.refresh(); catalog.refresh(); members.refresh(); }}>
        {t(ns + 'retryRules')}
      </Button>} />}
    {type === 'MENU' && <Alert showIcon type="info" title={t(ns + 'menuHint')} />}
    {type !== 'MENU' && type !== 'KNOWLEDGE' && grantCatalog.data && grantCatalog.data.authorization_mode !== 'enforce'
      && <Alert type="info" showIcon title={t(ns + 'modeUnavailable')} />}
    {fixedRole && type === 'KNOWLEDGE' && libraries.data?.items && (
      <RoleLibraryScope role={fixedRole} libraries={libraries.data.items} selection={selection}
        onSelect={id => { setSelection(id); setOffset(0); }} />
    )}
    {!fixedRole && type === 'KNOWLEDGE' && selected && selected.enabled !== false &&
      <LibraryAccess key={selected.id} library={selected} busy={action.busy}
        available={grantCatalog.data?.knowledge_protection}
        configure={() => action.run(() => client.protectLibrary(selected.id), () => {
          libraries.refresh();
          rules.refresh();
        })} />}
    {type === 'KNOWLEDGE' && selected?.enabled === false &&
      <Alert showIcon type="info" title={t(ns + 'libraryDisabled')} />}
    {type === 'CONNECTOR' && selected && selected.grant?.resource_type !== 'TOOL' &&
      <Alert showIcon type="info" title={t(ns + (selected.grant ? 'connectorGrantable' : 'connectorUnavailable'))}
        description={selected.grant ? t(ns + 'connectorScope') : undefined} />}
    {fixedRole && type === 'KNOWLEDGE' && libraries.data && !canCreate && !grantCatalog.loading &&
      selected?.enabled !== false && !grantCatalog.failed && (
        <div className="library-access-help">
          {grantCatalog.data?.knowledge_protection ? t('roleConsole.enableFirst') : t(ns + 'knowledgeUnavailable')}
        </div>
      )}
    {fixedRole && <strong>{t('roleConsole.directRules')}</strong>}
    {rules.failed ? <Alert showIcon type="error" title={t(ns + 'requestFailed')}
      action={<Button onClick={rules.refresh}>{t(ns + 'retryRules')}</Button>} />
      : fixedRole && !rules.loading && !rules.data?.items?.length
        ? <div className="rc-rule-empty">{filtered ? t(ns + 'noMatchingRules')
          : type === 'MENU' ? t(ns + 'menuDefault') : t('roleConsole.noDirectRules')}</div>
      : <Table<ListedRule> className="authorization-rules-table" size="small" rowKey={row =>
        'target_kind' in row ? row.id + ':' + (row.library_id ?? '') : row.id}
        pagination={false} scroll={{ x: (type === 'MENU' ? 620 : 860) - (fixedRole ? 160 : 0) }} loading={rules.loading} dataSource={rules.data?.items ?? []}
        locale={{ emptyText: rules.loading ? null : t(ns + (filtered ? 'noMatchingRules' : type === 'MENU' ? 'menuDefault' : 'noRules')) }}
        columns={[
          { title: t(ns + 'resource'), hidden: type === 'MENU', width: 220, render: (_, row) => {
            const label = describe(row);
            return <div className="authorization-rule-label"><span>{label.title}</span><small>{label.subtitle}</small></div>;
          } },
          { title: t(ns + 'subject'), hidden: !!fixedRole, width: 160, render: (_, row) =>
            <div className="authorization-rule-label"><span>{subjectName(row)}</span>
              <small>{t(ns + 'subjectType.' + row.subject_type, { defaultValue: row.subject_type })}</small></div> },
          { title: t(ns + 'action'), hidden: type === 'MENU', width: 75, dataIndex: 'action', render: value => t(ns + value) },
          { title: t(ns + 'effect'), width: 75, dataIndex: 'effect', render: value =>
            <Tag color={value === 'ALLOW' ? 'green' : 'red'}>{t(ns + value)}</Tag> },
          { title: t(ns + 'status'), width: 90, render: (_, row) =>
            <Tag color={rowState(row) === 'ACTIVE' ? 'green' : rowState(row) === 'SCHEDULED' ? 'blue' : undefined}>
              {t(ns + rowState(row))}
            </Tag> },
          { title: t(ns + 'expiry'), width: 140, render: (_, row) => row.expires_at ? dateTime(row.expires_at) : t(ns + 'noExpiry') },
          { title: t(ns + 'operations'), width: 145, render: (_, row) => <Space size={2} wrap>
            <Button type="link" size="small" onClick={() => setDetails(row)}>{t(ns + 'ruleDetails')}</Button>
            {['ACTIVE', 'SCHEDULED'].includes(rowState(row)) && <Popconfirm title={t(ns + 'revokeConfirm')}
              onConfirm={() => revoke(row)}>
              <Button danger type="link" loading={action.busy} size="small">{t(ns + 'revoke')}</Button>
            </Popconfirm>}
          </Space> },
        ]} />}
    {(!fixedRole || offset > 0 || rules.data?.has_more) && <div className="authorization-rule-footer">
      <Space wrap>
        {type === 'SKILL' && visible('skills') && grantCatalog.data?.reviewed_skill_authoring && !currentGrants.length &&
          <Button loading={action.busy} onClick={() => void action.run(async () => {
            const skill = await client.createReviewedSkill();
            window.location.hash = '/skills/' + encodeURIComponent(skill.key) + '/edit';
          }, grantCatalog.refresh)}>{t(ns + 'createReviewedSkill')}</Button>}
      </Space>
      <Space>
        {rules.data?.total !== undefined && <span>{t('共 {{v0}} 条', { v0: rules.data.total })}</span>}
        <Button disabled={!offset || rules.loading} onClick={() => setOffset(offset - 50)}>{t(ns + 'previous')}</Button>
        <Button disabled={!rules.data?.has_more} onClick={() => setOffset(offset + 50)}>{t(ns + 'next')}</Button>
      </Space>
    </div>}
    <Drawer title={t(ns + 'check')} open={checking} onClose={() => setChecking(false)} size="large" destroyOnHidden>
      <Alert showIcon type="info" title={t('memberConsole.selfOnly')} />
      {view.tab === 'menu' ? <MenuVerification client={client} initial={resourceId} />
        : <ResourceAuthorizationCheck workspace={workspace} toolName={selected?.grant?.tool_name} resource={view.tab === 'connector'
          && (toolOnly || selected?.grant?.resource_type === 'TOOL') ? 'tool' : view.tab} />}
    </Drawer>
    <Drawer title={t(ns + 'addRule')} open={editing} onClose={() => setEditing(false)} destroyOnHidden>
      <ErrorAlert error={action.error} />
      <RuleEditor type={type} resources={eligible} selectedId={selected?.id} subject={subject} fixedSubject={!!fixedRole}
        documentNames={documentNames} roles={roles} client={client} busy={action.busy} save={create} />
    </Drawer>
    <Drawer className="authorization-rule-details" title={t(ns + 'ruleDetails')} open={Boolean(details)} onClose={() => setDetails(undefined)} destroyOnHidden>
      {details && activeRule && <Descriptions column={1} size="small" items={[
        { label: t(ns + 'workspaceName'), children: workspace },
        { label: t(ns + 'resource'), children: activeRule.title + ' · ' + activeRule.subtitle },
        { label: t(ns + 'ruleResourceId'), children: <code>{activeRule.id}</code> },
        ...(activeRule.libraryId ? [{ label: t(ns + 'libraryId'), children: <code>{activeRule.libraryId}</code> }] : []),
        ...(activeRule.release ? [{ label: t(ns + 'ruleVersionId'), children: <code>{activeRule.release}</code> }] : []),
        { label: t(ns + 'subject'), children: subjectName(details) },
        { label: t(ns + 'ruleSubjectId'), children: <code>{details.subject_id}</code> },
        { label: t(ns + 'ruleId'), children: <code>{details.id}</code> },
        { label: t(ns + 'action'), children: t(ns + details.action) },
        { label: t(ns + 'effect'), children: t(ns + details.effect) },
        { label: t(ns + 'status'), children: t(ns + rowState(details)) },
        ...(details.effective_at ? [{ label: t(ns + 'effectiveAt'), children: dateTime(details.effective_at) }] : []),
        { label: t(ns + 'expiry'), children: details.expires_at ? dateTime(details.expires_at) : t(ns + 'noExpiry') },
      ]} />}
    </Drawer>
    </div>
  </div>;
}
