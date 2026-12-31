import { authorizationSections, authorizationSelection } from '../features/authorization-governance/sections';
import { currentWorkspace, eligibleScopes, selectWorkspace, type ConsoleWorkspace } from '../shared/api/consoleScope';
import { MenuVisibility, useMenuAccess } from './menuAccess';
import type { MenuAccess } from '../shared/api/workspaceAuthorization';
import { AuthorizationManagement } from '../features/authorization-governance/AuthorizationManagement';
import { GovernancePanel } from '../features/authorization-governance/GovernancePanel';
import { SystemSettingsPage } from '../features/system-settings/SystemSettingsPage';
import { defaultSettings, type Snapshot, type SystemSettings } from '../features/system-settings/settings';
import { SystemAssistant, type AssistantRequest } from './SystemAssistant';
import '../styles/console-frame.css';
import '../styles/workspace-surfaces.css';
import {AuthBoundary} from '../features/auth/AuthBoundary';
import {AccountMenu} from '../features/auth/AccountMenu';
import { NotificationButton } from '../features/notifications/NotificationButton';
import { useTranslation } from 'react-i18next';
import { LanguageSelector } from '../i18n/LanguageSelector';
import { applyPreferences, t } from '../i18n/index';
import { lazy, Suspense, useState, useRef, useEffect, type ReactNode } from 'react';
import { Alert as AntAlert, Layout, Button, Avatar, Tag, Spin, Grid, Select } from 'antd';
import { DownOutlined, MenuFoldOutlined, MenuUnfoldOutlined } from '@ant-design/icons';
import { api, type CapabilityObservability, setToken, token } from '../shared/api/client';
import { Alert, Empty, Field, Panel, AccessContext, useResource } from '../shared/components/ui';
import type { UiExtensionManifest, UiNavigationItem } from '../contracts';
import { TeamTaskCenter } from '../features/agents/TeamTaskCenter';
import { EmployeeTeamsPage } from '../features/agents/EmployeeTeamsPage';
import { AgentsPage } from '../features/agents/AgentsPage';
import { ServiceAppsPage } from '../features/service-apps/ServiceAppsPage';
const KnowledgePage = lazy(() => import('../features/knowledge/KnowledgePage').then(module => ({ default: module.KnowledgePage })));
const SkillsPage = lazy(() => import('../features/skills/SkillsPage').then(module => ({ default: module.SkillsPage })));
import { ConversationsPage } from '../features/conversations/ConversationsPage';
import { ToolsPage } from '../features/tools/ToolsPage';
import { HandoffPage } from '../features/handoff/HandoffPage';
const TicketsPage = lazy(() => import('../features/tickets/TicketsPage').then(module => ({ default: module.TicketsPage })));
const MemoryPage = lazy(() => import('../features/memory/MemoryPage').then(module => ({ default: module.MemoryPage })));
import { QualityPage } from '../features/evaluation/QualityPage';
import { ObservabilityPage } from '../features/observability/ObservabilityPage';
import { WorkbenchSso } from '../features/open-platform/SsoLogin';
import { StaffPanel } from '../features/handoff/StaffPanel';
import { ExtensionsPage } from '../features/extensions/ExtensionsPage';
import { SampleOperationsPage } from '../features/extensions/SampleOperationsPage';
import { knowledgeCreatePath, knowledgeLibraryPrefix, useHashRouter, type KnowledgeSection, type ModelSection } from './hashRouter';
import { ModelsPage } from '../features/models/ModelsPage';
import { SecurityPage } from '../features/access-control/AccessControlPages';
import { ConsoleSidebar, getConsoleSections, type SpaceId } from './ConsoleSidebar';
import { ConsoleSearch, type ConsoleSearchItem } from './ConsoleSearch';
const OpenPlatformPage = lazy(() => import('../features/open-platform/OpenPlatformPage').then(module => ({ default: module.OpenPlatformPage })));
const sections = () => ([['overview', t("平台总览")], ['business-analytics', t('数据分析')], ['enterprise', t("企业总工作台")], ['finance', t("AI 财务运营")], ['sales', t("AI 销售")], ['development', t("AI 研发")], ['conversations', t("会话工作台")], ['service-apps', t("服务应用")], ['employees', t('AI 员工管理')], ['employee-teams', t('员工团队')], ['team-tasks', t('teamOps.title')], ['models', t("模型网关")], ['knowledge', t("知识库")], ['tools', t("连接器中心")], ['skills', t("Skill 能力库")], ['handoff', t("人工协同")], ['tickets', t("服务工单")], ['memory', t("客户管理")], ['open-platform', t("开放平台")], ['evaluation', t("质量大盘")], ['observability', t("运行与审计")], ['access', t("访问与策略")], ['workspace-authorization', t('workspaceAuthorization.management')], ['system-settings', t('systemSettings.title')], ['security', t("会话与安全")], ['extensions', t("插件平台")]] as const);
type Page = ReturnType<typeof sections>[number][0] | 'approvals';

interface ResolvedUiNavigation extends UiNavigationItem {
    extensionId: string;
    feature: string;
}

const uiFeatureRenderers: Record<string, () => ReactNode> = {
    'approval/workbench': () => <ApprovalPage />,
    'extensions/sample-operations': () => <SampleOperationsPage />,
};
const ApprovalPage = lazy(() => import('../features/approval/ApprovalPage').then(module => ({ default: module.ApprovalPage })));
const ServiceAnalytics = lazy(() => import('../features/overview/ServiceAnalytics'));
const OverviewPage = lazy(() => import('../features/overview/OverviewPage').then(module => ({ default: module.OverviewPage })));
const EnterpriseWorkspacePage = lazy(() => import('../features/enterprise/EnterpriseWorkspacePage').then(module => ({ default: module.EnterpriseWorkspacePage })));
const SpacePlaceholderPage = lazy(() => import('../features/enterprise/EnterpriseWorkspacePage').then(module => ({ default: module.SpacePlaceholderPage })));
function Access({ onChange }: {
    onChange: () => void;
}) {
    const [value, setValue] = useState(token().startsWith('web_') ? '' : token());
    const me = useResource<{
        role: string;
        tenant: string;
        actor: string;
    }>('/me');
    const policy = useResource<{
        model_backend: string;
        model_name: string;
        max_model_rounds: number;
        max_tool_calls: number;
        worker_concurrency: number;
        tool_allowed_hosts: string[];
    }>('/policy');
    return <div className="split"><Panel title={t("工作台访问凭据")}><Alert error={me.error || policy.error}/><WorkbenchSso onChange={onChange}/><form onSubmit={e => { e.preventDefault(); setToken(value.trim()); onChange(); }}><Field label={t("Bearer 服务令牌")}><input type="password" autoComplete="off" value={value} onChange={e => setValue(e.target.value)} placeholder={t("本地开发模式可留空")}/></Field><button>{t("应用凭据")}</button></form><p className="hint">{t("凭据仅保存在当前浏览器会话。模型密钥在后端配置，不通过此页面传入。")}</p>{me.data && <p>{t("租户：")}{me.data.tenant}{t(" \u00B7 当前角色：")}{me.data.role}</p>}</Panel><Panel title={t("权限与运行策略")}><table><thead><tr><th>{t("角色")}</th><th>{t("能力")}</th></tr></thead><tbody><tr><td>admin</td><td>{t("配置、发布、接入、评测及客服操作")}</td></tr><tr><td>operator</td><td>{t("会话、接管、工单确认与处理")}</td></tr><tr><td>viewer</td><td>{t("只读查看")}</td></tr></tbody></table>{policy.data && <dl><dt>{t("模型模式")}</dt><dd>{policy.data.model_backend} / {policy.data.model_name || t("演示模型")}</dd><dt>{t("单 Worker 并发")}</dt><dd>{policy.data.worker_concurrency}</dd><dt>{t("单次运行预算")}</dt><dd>{policy.data.max_model_rounds}{t(" 轮模型 / ")}{policy.data.max_tool_calls}{t(" 次工具")}</dd><dt>{t("可注册 API 主机")}</dt><dd>{policy.data.tool_allowed_hosts.join('、')}</dd></dl>}<p className="hint">{t("服务令牌提供基础角色划分；员工账号、SSO 和客户身份系统需要按实际部署接入。")}</p></Panel></div>;
}
function Shell({ reset }: {
    reset: () => void;
}) {
    const me = useResource<{
        role: string;
        tenant: string;
        actor: string;
        name?: string | null;
        permissions: string[];
        can_operate?: boolean;
        auth_source?: string;
        eligible_workspaces?: ConsoleWorkspace[];
        menu_access?: MenuAccess;
    }>('/me');
    const canReadSettings = me.data?.permissions?.includes('settings.read') ?? false;
    const [preferences, setPreferences] = useState<Snapshot<SystemSettings>>();
    const systemSettings = preferences?.values ?? defaultSettings;
    useEffect(() => {
      if (!preferences) return;
      return applyPreferences(preferences.values);
    }, [preferences]);
    const [settingsError, setSettingsError] = useState(false);
    const [settingsReload, reloadSettings] = useState(0);
    useEffect(() => {
      if (!canReadSettings) {
        setPreferences(undefined);
        return;
      }
      const controller = new AbortController();
      setSettingsError(false);
      api<Snapshot<SystemSettings>>('/system/settings/preferences', { signal: controller.signal })
        .then(data => { if (!controller.signal.aborted) setPreferences(data); })
        .catch(() => { if (!controller.signal.aborted) setSettingsError(true); });
      return () => controller.abort();
    }, [settingsReload, canReadSettings]);
    async function saveSystemSettings(value: SystemSettings) {
      if (!preferences) return false;
      try {
        const values = Object.fromEntries(Object.entries(value).filter(([key, v]) =>
          v !== preferences.values[key as keyof SystemSettings]).map(([key, v]) =>
            [key, v === defaultSettings[key as keyof SystemSettings] ? null : v]));
        const result = await api<Snapshot<SystemSettings>>('/system/settings/general', {
          method: 'PUT', body: JSON.stringify({ version: preferences.version, values }),
        });
        setPreferences(result);
        return true;
      } catch { return false; }
    }
    const leaveGuard = useRef<((destination?: string) => boolean) | null>(null);
    const navigation = useHashRouter(destination => !leaveGuard.current || leaveGuard.current(destination));
    const page = (navigation.path === '/extensions/sample-operations' ? 'sample-operations-home'
      : navigation.path.split('?')[0].split('/')[1]) as Page;
    const admin = me.data?.permissions?.includes('role.manage') ?? false;
    const canManageSettings = me.data?.permissions?.includes('settings.manage') ?? false;
    const operator = me.data?.can_operate ?? false;
    const workspaces = eligibleScopes(me.data?.eligible_workspaces);
    const menu = useMenuAccess(page, navigation.path, me.data);
    const router = { ...navigation, path: menu.path };
    const canShow = (id: string, check: (id: string) => boolean) => !!me.data && (id !== 'system-settings' || canManageSettings)
      && (menu.enabled ? check(id) : admin || id !== 'extensions');
    const visible = (id: string) => canShow(id, menu.visible);
    const openShortcuts = page === 'overview' && menu.enabled && !menu.pending && !menu.failed
        && !visible('overview') && visible('enterprise');
    useEffect(() => {
        if (openShortcuts) navigation.navigate('/enterprise', true);
    }, [openShortcuts, navigation.navigate]);
    const uiExtensions = useResource<UiExtensionManifest[]>('/extensions/ui');
    const capabilities = useResource<CapabilityObservability>(
        me.data?.permissions?.includes('platform.read') ? '/extensions/capabilities' : null, 5000);
    const screens = Grid.useBreakpoint();
    const mobile = !screens.lg;
    const [collapsed, setCollapsed] = useState(() => window.innerWidth < 992);
    const [assistantRequest, setAssistantRequest] = useState<AssistantRequest>();
    const [agentWorkspace, setAgentWorkspace] = useState(false);
    const previousCollapsed = useRef(false);
    function navigate(next: Page, entry: 'models' | 'profiles' = 'models') {
        if (next.startsWith('authz-')) {
          const workspace = new URLSearchParams(router.path.split('?')[1]).get('workspace') || currentWorkspace() || 'default';
          router.navigate('/workspace-authorization?' + new URLSearchParams({ section: next.slice(6), workspace }));
          return;
        }
        const extension = extensionNavigation.find(item => item.id === next);
        router.navigate(extension ? extension.path : next === 'models' ? `/models/${entry}` : next === 'workspace-authorization'
          ? '/workspace-authorization?section=members' : `/${next}`);
    }
    // The active space is derived from the route: the enterprise workspace and
    // not-yet-onboarded businesses own their routes, everything else belongs
    // to the AI customer-service space.
    const space: SpaceId = page === 'enterprise' || page === 'finance' || page === 'sales' || page === 'development'
      ? (page as SpaceId)
      : 'customer-service';
    function selectSpace(id: SpaceId) {
        if (id === 'customer-service') {
          const first = ['overview', 'conversations', 'tickets', 'memory', 'business-analytics', 'service-apps', 'handoff'].find(visible);
          if (first) router.navigate('/' + first);
        } else router.navigate('/' + id);
    }
    useEffect(() => {
        if (page !== 'employees') {
            if (page !== 'skills' && page !== 'workspace-authorization') leaveGuard.current = null;
            setAgentWorkspace(false);
            if (window.innerWidth < 992) setCollapsed(true);
        }
    }, [page]);
    function workspaceChanged(active: boolean) {
        setAgentWorkspace(active);
        if (active) previousCollapsed.current = collapsed;
        else setCollapsed(window.innerWidth < 992 || previousCollapsed.current);
    }
    const role = me.data?.role || 'viewer';
    const assistantEnabled = !!preferences && systemSettings.assistant && !!me.data?.permissions?.includes('runtime.run');
    // Header label: the account's display name. `actor` is a machine identity
    // such as "enterprise:<uuid>" and `tenant` is the tenant slug, so they are
    // only fallbacks for principals without a user record (service tokens).
    const accountLabel = me.data?.name || me.data?.actor || me.data?.tenant || t("未连接");
    const hasPermission = (permissions: readonly string[] | undefined) =>
        !permissions?.some(permission => !(me.data?.permissions || []).includes(permission));
    const hasCapability = (capability: string | undefined) => {
        if (!capability) return true;
        return Boolean(capabilities.data?.capabilities?.items?.some(item =>
            item.capability_id === capability && item.status !== 'stopped',
        ));
    };
    const uiExtensionManifests = Array.isArray(uiExtensions.data) ? uiExtensions.data : [];
    const extensionNavigation: ResolvedUiNavigation[] = uiExtensionManifests.flatMap(manifest => (manifest.navigation || []).flatMap(item => {
        const route = manifest.routes.find(candidate => candidate.path === item.path);
        if (!route || !uiFeatureRenderers[route.feature]) return [];
        if (!hasPermission(item.requiredPermissions) || !hasPermission(route.requiredPermissions)) return [];
        if (!hasCapability(item.requiredCapability) || !hasCapability(route.requiredCapability)) return [];
        return [{ ...item, extensionId: manifest.extensionId, feature: route.feature }];
    }));
    const extensionLabels = new Map(extensionNavigation.map(item => [item.id, t(item.labelKey)]));
    const labelFor = (id: string) => sections().find(item => item[0] === id)?.[1] || extensionLabels.get(id) || id;
    const extensionGroups = Array.from(extensionNavigation.reduce((groups, item) => {
        const ids = groups.get(item.group) || [];
        ids.push(item.id as Page);
        groups.set(item.group, ids);
        return groups;
    }, new Map<string, Page[]>())).map(([group, ids]) => ({
        title: group === 'approval' ? t('审批工作') : group,
        ids,
    }));
  const pages: Partial<Record<Page, ReactNode>> = { 'business-analytics': <ServiceAnalytics />, enterprise: <EnterpriseWorkspacePage visible={visible} onNavigate={id => navigate(id as Page)} onAskAssistant={assistantEnabled ? text => setAssistantRequest({ text }) : undefined} />, finance: <SpacePlaceholderPage kind="finance" />, sales: <SpacePlaceholderPage kind="sales" />, development: <SpacePlaceholderPage kind="development" />, 'service-apps': <ServiceAppsPage route={router.path} onNavigate={router.navigate}/>, 'open-platform': <OpenPlatformPage route={router.path} onNavigate={router.navigate}/>, models: <ModelsPage routeSection={router.path.split('/')[2] as ModelSection} onNavigate={section => router.navigate(`/models/${section}`)}/>, overview: <OverviewPage onAskAssistant={text => setAssistantRequest({ text })} />, conversations: <ConversationsPage route={router.path} onNavigate={router.navigate} />, 'team-tasks': <TeamTaskCenter route={router.path}/>, 'employee-teams': <EmployeeTeamsPage route={router.path} onNavigate={router.navigate} />, employees: <AgentsPage route={router.path} onNavigate={router.navigate} onConfigureModels={() => navigate('models', 'profiles')} onWorkspaceChange={workspaceChanged} onGuardChange={guard => { leaveGuard.current = guard; }}/>, knowledge: <KnowledgePage routeSection={router.path.split('/')[2] as KnowledgeSection} libraryId={router.path.startsWith(knowledgeLibraryPrefix) ? router.path.slice(knowledgeLibraryPrefix.length).split('/')[0] : undefined} importing={router.path.endsWith('/import')} onLibrary={(id, importing) => router.navigate(knowledgeLibraryPrefix + id + (importing ? '/import' : ''))} creating={router.path === knowledgeCreatePath} onCreate={() => router.navigate(knowledgeCreatePath)} onNavigate={section => router.navigate(`/knowledge/${section}`)} />, skills: <SkillsPage route={router.path} onNavigate={router.navigate} onGuardChange={guard => { leaveGuard.current = guard; }} />, tools: <ToolsPage route={router.path} onNavigate={router.navigate}/>, handoff: <HandoffPage key={router.path} />, tickets: <TicketsPage key={router.path} />, memory: <MemoryPage route={router.path} onNavigate={router.navigate} />, evaluation: <QualityPage onNavigate={router.navigate} />, observability: <ObservabilityPage />, access: <><Access onChange={reset}/><GovernancePanel /><StaffPanel /></>, 'workspace-authorization': me.data ? <AuthorizationManagement soleWorkspace={workspaces.length === 1 ? workspaces[0].workspace_id : undefined} onGuardChange={guard => { leaveGuard.current = guard; }} route={router.path} navigate={router.navigate} /> : null, 'system-settings': canManageSettings ? preferences ? <SystemSettingsPage key={preferences.version + "-" + settingsReload} value={systemSettings} version={preferences.version} onReload={() => reloadSettings(n => n + 1)} onSave={saveSystemSettings} onNavigate={router.navigate} /> : settingsError ? <button onClick={() => reloadSettings(n => n + 1)}>{t("managed.retry")}</button> : <span>{t("managed.loading")}</span> : undefined, security: <SecurityPage />, extensions: <ExtensionsPage /> };
    const extensionPage = extensionNavigation.find(item => item.id === page);
    const pageContent = me.error || menu.failed
      ? <AntAlert type="error" showIcon title={t('workspaceAuthorization.menuFailed')}
          action={<Button onClick={me.error ? me.refresh : menu.retry}>{t("重试")}</Button>} />
      : !me.data || menu.pending || openShortcuts ? <div className="console-frame-state" role="status"><Spin /></div>
      : !visible(page) ? <AntAlert type="warning" showIcon title={t("workspaceAuthorization.menuDenied")} />
      : extensionPage ? uiFeatureRenderers[extensionPage.feature]?.() : pages[page];
    const serviceAppsShell = page === 'service-apps';
    // The immersive shells (skills / workspace pages) share one chrome theme.
    const workspaceShell = ['overview', 'enterprise', 'finance', 'sales', 'development'].includes(page);
    const serviceApplicationWorkspace = page === 'service-apps' && /^\/service-apps\/(?!standards(?:\/|$))[a-z0-9-]+(?:\/(?:overview|agent|experience|skills|rules|conversations|release))?$/.test(router.path);
    const sidebarKey = JSON.stringify(['console-nav', me.data?.tenant, me.data?.actor, space]);
    const [searchTarget, setSearchTarget] = useState<{ id: string }>();
    useEffect(() => {
      if (searchTarget) setSearchTarget(undefined);
    }, [searchTarget]);
    const searchItems = new Map<string, ConsoleSearchItem>();
    for (const targetSpace of [space, 'customer-service'] as const) {
      for (const section of getConsoleSections({ admin, space: targetSpace, visible, extensionGroups, labelFor })) {
        for (const entry of section.items) {
          const leaves = entry.children ?? [entry];
          for (const leaf of leaves) {
            if (!leaf.planned && !searchItems.has(leaf.id)) {
              searchItems.set(leaf.id, { id: leaf.id, label: leaf.label, icon: leaf.icon,
                group: entry.children ? entry.label : section.title, alias: labelFor(leaf.id) });
            }
          }
        }
      }
    }
    const searchHeader = workspaceShell || ['skills', 'models', 'tools', 'employees', 'employee-teams', 'knowledge'].includes(page);
    const headerDescription = {
      memory: t("查看客户档案与记忆，处理待确认的写入。"),
      tickets: t("跟进每一个问题，记录每一次处理。"),
      evaluation: t("跨 Agent 查看评测通过率、待复核队列与回归。"),
      members: t("管理组织成员、角色和访问状态。"),
      roles: t("workspaceAuthorization.rolesPageDescription"),
      security: t("管理当前账号的登录会话和访问安全。"),
      extensions: t("管理插件生命周期、配置版本和运行状态。"),
      approvals: t("处理待审批请求，查看决策记录。"),
    } as Partial<Record<Page, string>>;
    const permissionShell = page === 'workspace-authorization';
    const selectedPermission = authorizationSelection(router.path);
    const illustratedAvatar = permissionShell || page === 'skills' || workspaceShell;
    return <MenuVisibility.Provider value={visible}><AccessContext.Provider value={{ admin, operator, permissions: me.data?.permissions ?? [] }}><Layout className={`console-layout ${permissionShell ? 'permission-shell' : ''} ${page === 'employees' ? 'agents-shell' : page === 'tools' ? 'tools-shell' : page === 'open-platform' ? 'open-platform-shell' : ''} ${page === 'skills' ? 'skills-shell' : ''} ${page === 'models' ? 'models-shell' : ''} ${page === 'knowledge' ? 'knowledge-shell' : ''} ${workspaceShell ? 'overview-shell' : ''} ${page === 'enterprise' ? 'enterprise-shell' : ''} ${serviceAppsShell ? 'service-apps-shell' : ''} ${serviceApplicationWorkspace ? 'service-app-workspace' : ''} ${agentWorkspace ? 'agent-focus' : ''}`}>
    {mobile && !collapsed && <button type="button" className="console-sidebar-mask" aria-label={t("收起导航")} onClick={() => setCollapsed(true)}/>}
    <Layout.Sider className="console-sider" theme="dark" width={184} collapsedWidth={mobile ? 0 : 72} collapsed={collapsed} breakpoint="lg" onBreakpoint={setCollapsed} trigger={null}>
      <ConsoleSidebar
        key={sidebarKey}
        storageKey={sidebarKey}
        searchTarget={searchTarget}
        page={permissionShell && admin ? 'authz-' + selectedPermission : page}
        admin={admin}
        systemName={systemSettings.name}
        ready={!!me.data && (!menu.enabled || menu.sidebarReady)}
        visible={id => canShow(id, menu.sidebarVisible)}
        showVersion={systemSettings.showVersion}
        collapsed={collapsed}
        mobile={mobile}
        space={space}
        extensionGroups={extensionGroups}
        labelFor={labelFor}
        onNavigate={id => navigate(id as Page)}
        onSpaceSelect={selectSpace}
        onCollapsedChange={setCollapsed}
      />
    </Layout.Sider><Layout className="console-body"><Layout.Header className="console-header console-frame-header">
      <div className="console-frame-leading">
        <Button type="text" className="console-frame-toggle" aria-label={collapsed ? t("展开导航") : t("收起导航")}
          aria-expanded={!collapsed} icon={collapsed ? <MenuUnfoldOutlined /> : <MenuFoldOutlined />}
          onClick={() => setCollapsed(!collapsed)} />
        {permissionShell && <div className="authz-crumb">
          <span>{t('permission.group')}</span><span>/</span><strong>{admin
            ? authorizationSections().find(item => item.key === selectedPermission)?.label
            : t('workspaceAuthorization.title')}</strong>
        </div>}
        {!permissionShell && !searchHeader && !serviceAppsShell && <div className="console-frame-title"><h1>{labelFor(page)}</h1>
          {headerDescription[page] && <p>{headerDescription[page]}</p>}
        </div>}
        <ConsoleSearch items={[...searchItems.values()]} onNavigate={id => {
          navigate(id as Page);
          setSearchTarget({ id });
          if (!mobile) setCollapsed(false);
        }} />
      </div>
      <div className="console-header-actions console-frame-actions">
        {workspaces.length > 1 && <Select aria-label={t('workspaceAuthorization.activeWorkspace')}
          data-testid="active-workspace" showSearch={{optionFilterProp:'label'}}
          prefix={mobile ? undefined : t('workspaceAuthorization.activeWorkspace')}
          value={currentWorkspace()} style={{width: mobile ? 124 : 238}}
          options={workspaces.map(row => ({value: row.workspace_id, label: row.name === row.workspace_id ? row.name : row.name + ' · ' + row.workspace_id}))}
          onChange={workspace => {
            if (leaveGuard.current && !leaveGuard.current('/overview')) return;
            selectWorkspace(workspace);
            history.replaceState(null, '', '#/overview');
            reset();
          }} />}
        {!workspaceShell && <LanguageSelector />}
        {me.data?.permissions?.includes('monitoring.read') && <NotificationButton onNavigate={path => router.navigate(path)} />}
        <AccountMenu workspaceAccess={!!me.data?.permissions?.some(p => ['runtime.run','team.task.submit','conversation.write'].includes(p))} access={visible('access') ? () => navigate('access') : undefined}>
          <Button type="text" className="console-frame-account" aria-label={t("账户菜单")}>
            <Avatar size={30} src={illustratedAvatar ? "/assets/skills/header-avatar.png" : undefined}>{role[0].toUpperCase()}</Avatar>
            <span>{accountLabel}</span>
            {illustratedAvatar ? <DownOutlined /> : <Tag>{role}</Tag>}
          </Button>
        </AccountMenu>
      </div>
    </Layout.Header>
    <Layout.Content className={`console-content${agentWorkspace || serviceApplicationWorkspace ? '' : ' console-frame-content'}`}>
      {(me.error && page !== 'access' || uiExtensions.error || capabilities.error) && <div className="console-frame-feedback">
        {me.error && page !== 'access' && <AntAlert type="error" showIcon title={t("无法连接后端或读取权限：")} description={me.error}
          action={<div className="console-frame-feedback-actions"><Button size="small" onClick={() => me.refresh()}>{t("重试")}</Button>
            <Button size="small" onClick={() => navigate('access')}>{t("设置凭据")}</Button></div>} />}
        {uiExtensions.error && <AntAlert type="error" showIcon title={t("无法加载 UI 扩展：")} description={uiExtensions.error}
          action={<Button size="small" onClick={uiExtensions.refresh}>{t("重试")}</Button>} />}
        {capabilities.error && <AntAlert type="error" showIcon title={t("无法加载扩展能力状态：")} description={capabilities.error}
          action={<Button size="small" onClick={capabilities.refresh}>{t("重试")}</Button>} />}
      </div>}
      <div className={`page module-page module-${page}`} key={page} inert={menu.refreshing}
        aria-busy={menu.refreshing} style={menu.refreshing ? { visibility: 'hidden' } : undefined}>
        <Suspense fallback={<div className="console-frame-state" role="status"><Spin /><span>{t("正在加载页面")}</span></div>}>
          {pageContent || <div className="console-frame-state"><Empty>{t("扩展页面不可用")}</Empty></div>}
        </Suspense>
      </div>
    </Layout.Content>
  </Layout></Layout>{assistantEnabled && <SystemAssistant key={me.data?.actor} page={page} request={assistantRequest} onConsumed={() => setAssistantRequest(undefined)} />}</AccessContext.Provider></MenuVisibility.Provider>;
}
export function App() { useTranslation(); const [revision, setRevision] = useState(0); return <AuthBoundary key={revision}><Shell reset={() => setRevision(v => v + 1)}/></AuthBoundary>; }
