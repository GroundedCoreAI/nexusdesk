import { KnowledgeStrategy, strategyLabel } from './KnowledgeStrategy';
import { EmployeeSkills, usePinnedSkills, skillEngine } from './EmployeeSkills';
import { SearchField } from '../../shared/components/SearchField';
import { StatusLabel } from '../../shared/components/StatusLabel';
import {consoleTheme} from '../../styles/theme';
import { t, number, dateTime, errorText } from '../../i18n/index';
import { useEffect, useRef, useState } from 'react';
import { Button, Card, Checkbox, ConfigProvider, Descriptions, Drawer, Dropdown, Empty, Input, InputNumber, Modal, Pagination, Radio, Select, Space, Spin, Switch, Tag, Tooltip } from 'antd';
import { ArrowLeftOutlined, ClockCircleOutlined, EditOutlined, ExperimentOutlined, FullscreenExitOutlined, FullscreenOutlined, HistoryOutlined, MoreOutlined, PlusOutlined, ReloadOutlined, RobotOutlined, SaveOutlined, SendOutlined } from '@ant-design/icons';
import { api, patch, post, put, currentReactBinding, engineUsesPlatformModel, normalizeExecutionForEngine, readExecution, type Agent, type AgentConfig, type AgentConfigSchema, type AgentProfile, type AvatarResult, type KnowledgeBase, type MemoryConfigCaps, type ReactExecutionConfig, type ToolCatalog } from '../../shared/api/client';
import { Alert, Field, time, toast, useAccess, useAction, useResource } from '../../shared/components/ui';
import { AvatarImage } from '../../shared/components/AvatarImage';
import { AvatarEditor } from '../../shared/components/AvatarEditor';
import { useCatalogOptions } from '../models/useCatalogOptions';
import { ConnectorBindings } from './ConnectorBindings';
import { ConnectorPicker } from './ConnectorPicker';
import { EmployeeAnalytics } from './EmployeeAnalytics';
import { CountedTextArea, EmployeeAiExamples, EmployeeAvatarField, EmployeeCreationFields, WizardOrganizationFields } from './EmployeeCreationFields';
import { AgentModelPicker } from './AgentModelPicker';
import { ExecutionConfigSection, executionIssues } from './ExecutionConfigSection';
import { AgentChat, AgentRecords } from './Conversations';
import { readFilters, filterSuffix, type Filters } from './AgentFilters';
import './agents.css';
import './workspace.css';
export interface PageResult<T> {
    items: T[];
    total: number;
    page: number;
    page_size: number;
}
// A CLI-engine save is normalised by the backend so the draft it echoes back
// has no React block and null root aliases — by design (fail-closed). The user's
// pre-switch Chat profile therefore cannot survive on the server; keep it in
// this browser keyed by agent id so a later switch back (even after a full
// reload) restores what the user actually bound, never a fabricated profile.
const REACT_BINDING_STORAGE_KEY = 'nexusdesk.agent-react-binding.v1';
function bindingStore(): Record<string, ReactExecutionConfig> {
    try {
        const raw = localStorage.getItem(REACT_BINDING_STORAGE_KEY);
        const parsed = raw ? JSON.parse(raw) : {};
        return parsed && typeof parsed === 'object' && !Array.isArray(parsed) ? parsed as Record<string, ReactExecutionConfig> : {};
    }
    catch {
        return {};
    }
}
function rememberReactBinding(agentId: string | null | undefined, binding: ReactExecutionConfig | null): void {
    if (!agentId)
        return;
    try {
        const store = bindingStore();
        if (binding?.model_profile_id != null && binding.model_profile_version != null)
            store[agentId] = binding;
        else
            delete store[agentId];
        localStorage.setItem(REACT_BINDING_STORAGE_KEY, JSON.stringify(store));
    }
    catch {
        // Storage disabled/quota: the in-memory snapshot still covers the
        // current session; this is only a best-effort reload durability layer.
    }
}
function withRememberedBinding(agentId: string | undefined, draft: AgentConfig): AgentConfig {
    if (!agentId)
        return draft;
    const remembered = bindingStore()[agentId];
    if (remembered?.model_profile_id == null || remembered.model_profile_version == null)
        return draft;
    // Restore only when the loaded draft itself has no binding (the CLI save
    // boundary cleared it). Never overwrite a binding the user currently holds.
    const hasBinding = (draft.model_profile_id != null && draft.model_profile_version != null)
        || (draft.react?.model_profile_id != null && draft.react?.model_profile_version != null);
    return hasBinding ? draft : { ...draft, reactBindingMemory: remembered };
}
// Labels come from the server catalog (`label_key`), so adding a field does not
// require a second edit in this file. Before the schema loads the map is empty
// and callers fall back to the raw field name.
const fieldLabels = (schema?: AgentConfigSchema | null): Record<string, string> => Object.fromEntries((schema?.fields ?? []).map(field => [field.name, t(field.label_key)]));
type MemoryType = "profile" | "preference" | "event";
const MEMORY_TYPES: MemoryType[] = ["profile", "preference", "event"];
const memoryTypeLabel = (type: MemoryType) => type === 'profile' ? t("客户画像") : type === 'preference' ? t("客户偏好") : t("事件记忆");
// Fill only the fields an older draft is missing, using the server's idea of a
// default. Composite blocks (engine/react/codex) are skipped: they belong to the
// execution section and inventing one here would send a config the browser
// cannot validate.
const withConfigDefaults = (config: AgentConfig, schema?: AgentConfigSchema | null): AgentConfig => {
    // AgentConfig has no index signature, so writing a server-named field needs
    // one widening step. Every name written here came from the server's own
    // projection of the same model, so the write is type-safe by construction.
    const merged = { ...config } as unknown as Record<string, unknown>;
    for (const field of schema?.fields ?? []) {
        if (field.kind === 'composite' || field.default === undefined)
            continue;
        if (merged[field.name] !== undefined)
            continue;
        merged[field.name] = field.default;
    }
    if (!(merged.memory_types as unknown[] | undefined)?.length)
        merged.memory_types = [...MEMORY_TYPES];
    return merged as unknown as AgentConfig;
};
const wizardConfig = (schema?: AgentConfigSchema | null): AgentConfig => withConfigDefaults({
    system_prompt: t('agentConfig.wizard.systemPrompt'),
    tool_names: [...((schema?.wizard?.defaults?.tool_names as string[] | undefined) ?? [])],
    knowledge_base_ids: [],
    // Fallback only for the window before the catalog lands; the live value
    // comes from `max_model_rounds.default`.
    max_model_rounds: Number(schema?.fields.find(field => field.name === 'max_model_rounds')?.default ?? 6),
    model_profile_id: null,
    model_profile_version: null,
    reply_language: 'auto',
    ...((schema?.wizard?.defaults ?? {}) as Partial<AgentConfig>),
}, schema);
function memorySettings(config: AgentConfig) {
    const { summary_enabled, memory_enabled, memory_read_enabled, memory_write, memory_write_mode, memory_types,
        memory_search_enabled, memory_inject_max_items, memory_search_limit, memory_blacklist_auto_handoff } = config;
    return { summary_enabled, memory_enabled, memory_read_enabled, memory_write, memory_write_mode, memory_types,
        memory_search_enabled, memory_inject_max_items, memory_search_limit, memory_blacklist_auto_handoff };
}
interface MemoryPreset { key: string; label: string; summary_enabled: boolean; memory_enabled: boolean; memory_read_enabled: boolean; memory_write: boolean; memory_write_mode: "auto" | "review"; memory_types: MemoryType[]; memory_search_enabled: boolean; memory_inject_max_items: number | null; memory_search_limit: number | null; memory_blacklist_auto_handoff: boolean; }
const memoryPresets = (): MemoryPreset[] => [
    { key: 'standard', label: t("普通客服"), summary_enabled: true, memory_enabled: true, memory_read_enabled: true, memory_write: true, memory_write_mode: "auto", memory_types: [...MEMORY_TYPES], memory_search_enabled: true, memory_inject_max_items: null, memory_search_limit: null, memory_blacklist_auto_handoff: false },
    { key: 'compliance', label: t("高合规客服"), summary_enabled: true, memory_enabled: true, memory_read_enabled: true, memory_write: true, memory_write_mode: "review", memory_types: [...MEMORY_TYPES], memory_search_enabled: true, memory_inject_max_items: null, memory_search_limit: null, memory_blacklist_auto_handoff: false },
    { key: 'knowledge', label: t("知识问答"), summary_enabled: true, memory_enabled: false, memory_read_enabled: false, memory_write: false, memory_write_mode: "auto", memory_types: [...MEMORY_TYPES], memory_search_enabled: false, memory_inject_max_items: null, memory_search_limit: null, memory_blacklist_auto_handoff: false },
    { key: 'short_term', label: t("短期问答"), summary_enabled: true, memory_enabled: true, memory_read_enabled: false, memory_write: false, memory_write_mode: "auto", memory_types: [...MEMORY_TYPES], memory_search_enabled: false, memory_inject_max_items: null, memory_search_limit: null, memory_blacklist_auto_handoff: false },
    { key: 'demo', label: t("演示 Agent"), summary_enabled: false, memory_enabled: false, memory_read_enabled: false, memory_write: false, memory_write_mode: "auto", memory_types: [...MEMORY_TYPES], memory_search_enabled: false, memory_inject_max_items: null, memory_search_limit: null, memory_blacklist_auto_handoff: false },
];
function MemoryToggle({ label, hint, checked, onChange, disabled, tooltip }: { label: string; hint?: string; checked: boolean; onChange: (checked: boolean) => void; disabled: boolean; tooltip?: string }) {
    const tile = <label className={`agent-memory-toggle${checked ? ' is-on' : ''}${disabled ? ' is-disabled' : ''}`}><Switch size="small" aria-label={label} checked={checked} disabled={disabled} onChange={onChange}/><span className="agent-memory-toggle-text"><span className="agent-memory-toggle-label">{label}</span>{hint && <span className="agent-memory-toggle-hint">{hint}</span>}</span></label>;
    return tooltip ? <Tooltip title={tooltip}><span className="agent-memory-toggle-wrap">{tile}</span></Tooltip> : tile;
}
interface Props {
    route: string;
    onNavigate: (path: string, replace?: boolean) => void;
    onConfigureModels: () => void;
    onWorkspaceChange: (active: boolean) => void;
    onGuardChange: (guard: ((destination?: string) => boolean) | null) => void;
}
export function AgentsPage({ onWorkspaceChange, onGuardChange, onConfigureModels, route, onNavigate }: Props) {
    const { admin } = useAccess();
    const action = useAction();
    const [deleteTarget, setDeleteTarget] = useState<Agent | null>(null);
    const filters = readFilters(route);
    const suffix = filterSuffix(filters);
    const { q: search, archived, page, pageSize } = filters;
    const [query, setQuery] = useState(search);
    const listFilters = useRef(suffix);
    const targetId = route.split('?')[0].split('/')[2];
    const editor = !!targetId;
    if (!editor)
        listFilters.current = suffix;
    function changeFilters(patch: Partial<Filters>, replace = false) { onNavigate('/employees' + filterSuffix({ ...filters, page: 1, ...patch }), replace); }
    const extra = new URLSearchParams();
    if (filters.department) extra.set('department_id', filters.department);
    if (filters.team) extra.set('team_id', filters.team);
    const facets = useResource<{ departments: { id: string; name: string; namespace: string }[]; teams: { id: string; name: string }[] }>(editor ? null : '/agents/catalog/filters');
    // 行业 / 用途 / 案例三个筛选维度已下线：不再向后端传 industry、tag、examples_only，
    // 走路由默认值（不筛）。「发布状态」与「范围」也已下线：不再传 status 与 mine_only，
    // 后端默认 status=all、mine_only=false，行为与原先选中「全部」完全一致。
    // include_archived 由工具栏的「仅看已归档」勾选框驱动：勾选后只看归档员工
    // （archived_only），未勾选只看未归档员工。两者互斥，不做「混合显示」。
    const rows = useResource<PageResult<Agent>>(`/agents/catalog?q=${encodeURIComponent(search)}&archived_only=${archived}&page=${page}&page_size=${pageSize}&${extra}`);
    // 「当前页排序」已下线：前端不再对已加载的当前页做二次排序，直接按后端返回顺序渲染。
    const catalogItems = rows.data?.items ?? [];
    const displayedAgents = catalogItems;
    const [selected, setSelected] = useState<Agent | null>(null);
    const routePath = route.split('?')[0];
    const routeSection = routePath.split('/')[3] || 'config';
    const wizard = targetId === 'new' && routeSection === 'wizard';
    const view = wizard ? 'config' : routeSection === 'conversations' ? 'records' : routeSection;
    const [wizardProfile, setWizardProfile] = useState<Partial<AgentProfile>>({});
    const [suggesting, setSuggesting] = useState(false);
    const [suggestError, setSuggestError] = useState('');
    // AI 生成的输入是一句自然语言描述，与表单字段解耦：操作者可以先描述再生成，
    // 也可以完全不用它、直接手填左侧表单。
    const [brief, setBrief] = useState('');
    // 岗位职责是唯一对外的职责字段（agents.description 已不对前端暴露），
    // 概览页直接可编辑，保存走 PATCH /agents/{id}/profile。
    const [dutiesDraft, setDutiesDraft] = useState<{ job_description: string; work_scope: string } | null>(null);
    const [routeError, setRouteError] = useState('');
    const [loadRevision, setLoadRevision] = useState(0);
    function setView(next: string) {
        if (wizard && next === 'config') return;
        const section = next === 'records' ? 'conversations' : next;
        onNavigate('/employees/' + targetId + '/' + section + suffix);
    }
    const [name, setName] = useState('');
    const [description, setDescription] = useState('');
    const [config, setConfig] = useState<AgentConfig>(() => wizardConfig(null));
    const pinned = usePinnedSkills(config.skill_refs);
    const skillMode = skillEngine(config);
    // 名称在 topbar 内联编辑：点铅笔切到输入框，回车或失焦提交。
    const [nameEditing, setNameEditing] = useState(false);
    const value = JSON.stringify({ name, description, config });
    const [saved, setSaved] = useState(value);
    const dirty = editor && value !== saved;
    const [savedAt, setSavedAt] = useState('');
    const [history, setHistory] = useState(false);
    const [picker, setPicker] = useState<'tools' | 'knowledge' | null>(null);
    const [pickQuery, setPickQuery] = useState('');
    const [previewExpanded, setPreviewExpanded] = useState(false);
    const [memoryDraft, setMemoryDraft] = useState<ReturnType<typeof memorySettings> | null>(null);
    const [preset, setPreset] = useState<string | null>(null);
    const form = useRef<HTMLFormElement>(null);
    const nameInput = useRef<HTMLInputElement>(null);
    const models = useCatalogOptions('profiles', editor);
    const catalog = useResource<ToolCatalog>(editor ? '/agents/tool-catalog' : null);
    const bases = useResource<KnowledgeBase[]>(editor ? '/knowledge-bases' : null);
    const memoryCaps = useResource<MemoryConfigCaps>(editor ? '/agents/memory-config-caps' : null);
    // Field catalog for the config form: labels, defaults and bounds are read
    // from the backend's projection of AgentConfig instead of being restated
    // here. Editor-only, like the other form resources above.
    const configSchema = useResource<AgentConfigSchema>(editor ? '/agents/config-schema' : null);
    // Deployment switches for the Phase 3 editing entries (03 §7.4, R-25): read
    // once per editor lifetime, alongside the memory caps. A failed read leaves
    // `flags` null, and the section fails closed by hiding the entries.
    const caps = memoryCaps.data;
    const globalMode = config.resource_mode === "global";
    const formDisabled = !admin || action.busy || !!selected?.archived;
    // Memory read/write/summary are the Agent's own statement, so there is no
    // platform-side off state to project into the form any more; only the
    // deployment ceiling and the blacklist handoff policy come from the caps.
    const blacklistForced = caps ? !!caps.memory_blacklist_auto_handoff : false;
    // 上限字段初始化为平台默认值（caps 未加载时回退到后端内置默认 20/5）。
    const defaultInjectLimit = caps?.memory_inject_max_items ?? 20;
    const defaultSearchLimit = caps?.memory_search_limit ?? 5;
    const memoryEnabled = config.memory_enabled !== false;
    const readEffective = memoryEnabled && config.memory_read_enabled !== false;
    const writeEffective = memoryEnabled && config.memory_write !== false;
    const advancedRead = memoryDraft?.memory_read_enabled !== false;
    const advancedWrite = memoryDraft?.memory_write !== false;
    const advancedSearch = memoryDraft?.memory_search_enabled !== false;
    const memorySummary = !memoryEnabled ? t("关闭后，此 Agent 不再读取、写入或检索客户记忆。")
        : [readEffective ? t("读取记忆") : t("读取已关闭"), writeEffective
            ? t(config.memory_write_mode === 'review' ? "写入需人工确认" : "自动写入") : t("写入已关闭"),
        ].join(' · ');
    const versions = useResource<{
        version: number;
        created_at: string;
    }[]>(history && selected ? `/agents/${selected.id}/versions` : null);
    const differences = useResource<{
        changes: {
            field: string;
            published: unknown;
            draft: unknown;
        }[];
    }>(history && selected?.published_version ? `/agents/${selected.id}/diff?version=${selected.published_version}` : null);
    const guard = (destination?: string) => !action.busy && (destination?.startsWith(`/employees/${targetId}/`) || (!dirty && !(wizard && Object.keys(wizardProfile).length)) || window.confirm(t("有尚未保存的修改，确定放弃修改并离开吗？")));
    useEffect(() => { onGuardChange(editor ? guard : null); });
    useEffect(() => setQuery(search), [search]);
    useEffect(() => { if (editor || query === search)
        return; const timer = setTimeout(() => changeFilters({ q: query }, true), 300); return () => clearTimeout(timer); }, [query, search, editor, suffix]);
    useEffect(() => { if (rows.data && page > 1 && !rows.data.items.length)
        changeFilters({ page: Math.max(1, Math.ceil(rows.data.total / pageSize)) }, true); }, [rows.data, page, pageSize]);
    useEffect(() => { const listener = (e: BeforeUnloadEvent) => { if (dirty || action.busy) {
        e.preventDefault();
        e.returnValue = '';
    } }; window.addEventListener('beforeunload', listener); return () => window.removeEventListener('beforeunload', listener); }, [dirty, action.busy]);
    function applyAvatar(result: AvatarResult) {
        setSelected(previous => previous ? { ...previous, avatar_url: result.avatar_url, avatar_source: result.avatar_source } : previous);
        rows.refresh();
    }
    function apply(agent: Agent) { const draft = withRememberedBinding(agent.id, withConfigDefaults(agent.draft, configSchema.data)); setSelected(previous => previous?.id === agent.id ? { ...previous, ...agent } : agent); setName(agent.name); setDescription(agent.description); setDutiesDraft(null); setConfig(draft); setNameEditing(false); setPreset(null); setMemoryDraft(null); setSaved(JSON.stringify({ name: agent.name, description: agent.description, config: draft })); setSavedAt(agent.updated_at || ''); }
    function updateMemoryDraft(changes: Partial<ReturnType<typeof memorySettings>>) {
        setMemoryDraft(current => current && { ...current, ...changes });
    }
    function applyMemoryPreset(key: string) {
        const values = memoryPresets().find(item => item.key === key);
        if (!values) return;
        const { key: selectedKey, label: _label, memory_enabled: _enabled, ...settings } = values;
        setPreset(selectedKey);
        updateMemoryDraft(settings);
    }
    function memoryOverCap(): string | null {
        if (!caps)
            return null;
        const inject = config.memory_inject_max_items;
        if (inject != null && inject > caps.memory_inject_max_items)
            return t("{{v0}} 超过平台上限 {{v1}}，保存后将被截断为平台上限 {{v1}}。确定继续吗？", { v0: t("单次注入上限"), v1: caps.memory_inject_max_items });
        const search = config.memory_search_limit;
        if (search != null && search > caps.memory_search_limit)
            return t("{{v0}} 超过平台上限 {{v1}}，保存后将被截断为平台上限 {{v1}}。确定继续吗？", { v0: t("检索返回上限"), v1: caps.memory_search_limit });
        return null;
    }
    useEffect(() => { onWorkspaceChange(editor); }, [editor]);
    useEffect(() => {
        setRouteError('');
        setHistory(false);
        setPicker(null);
        action.clear();
        setPreset(null);
        if (!targetId) {
            setSelected(null);
            rows.refresh();
            return;
        }
        if (targetId === 'new') {
            setSelected(null);
            setWizardProfile({});
            setName('');
            setDescription('');
            setConfig({ ...wizardConfig(configSchema.data) });
            setNameEditing(false);
            setSaved(JSON.stringify({ name: '', description: '', config: wizardConfig(configSchema.data) }));
            setSavedAt('');
            return;
        }
        if (selected?.id === targetId && !loadRevision)
            return;
        const controller = new AbortController();
        api<Agent>(`/agents/${encodeURIComponent(targetId)}`, { signal: controller.signal })
            .then(agent => { if (!controller.signal.aborted)
            apply(agent); })
            .catch(error => { if (!controller.signal.aborted)
            setRouteError(error instanceof Error ? error.message : t("加载 Agent 失败")); });
        return () => controller.abort();
    }, [targetId, loadRevision]);
    function open(agent: Agent | null, records = false) { onNavigate(`/employees/${agent?.id || 'new'}/${records ? 'conversations' : agent ? 'overview' : 'wizard'}${suffix}`); }
    function back() { onNavigate('/employees' + listFilters.current); }
    function editName() {
        if (formDisabled)
            return;
        if (wizard) {
            requestAnimationFrame(() => requestAnimationFrame(() => {
                nameInput.current?.focus();
                nameInput.current?.select();
            }));
            return;
        }
        // 概览页已不再渲染「基本信息」卡，名称改在 topbar 内联编辑。
        setNameEditing(true);
        requestAnimationFrame(() => requestAnimationFrame(() => {
            nameInput.current?.focus();
            nameInput.current?.select();
        }));
    }
    function commitName() {
        setNameEditing(false);
        if (!name.trim()) {
            setName(selected?.name ?? '');
            return;
        }
        if (selected && name.trim() !== selected.name)
            submit();
    }
    async function save() {
        // The editor may hold both engine blocks while the user switches back
        // and forth; the wire contract accepts exactly one. Normalise at the
        // boundary so a save can never be rejected for an editor-only shape.
        // Before the CLI boundary clears the React aliases, keep the user's
        // binding in this browser so switching back stays lossless after reload.
        const bindingToRemember = () => engineUsesPlatformModel(config)
            ? currentReactBinding(config)
            : (config.reactBindingMemory ?? null);
        rememberReactBinding(selected?.id, bindingToRemember());
        // The Codex version has no UI control; inject the deployment allowlist
        // here so every saved draft (new or stale) carries a legal version.
        // Flags load asynchronously — read the latest loaded value at click
        // time; an empty/absent allowlist injects nothing (fail-closed).
        const wireConfig = normalizeExecutionForEngine(config, configSchema.data?.codex?.allowed_versions);
        // industry / tags / is_example 刻意不传：后端按 model_fields_set 判断是否更新，
        // 不传即保留原值。若继续传空 state，会把已有员工的 is_example 全部改成 false，
        // 而 is_example 决定会话是否做客户身份解析与长期记忆写入。
        const body = { name: name.trim(), description: description.trim(), config: wireConfig };
        const agent = selected ? await put<Agent>(`/agents/${selected.id}`, { ...body, revision: selected.draft_revision }) : await post<Agent>('/agents', body);
        if (!selected)
            rememberReactBinding(agent.id, bindingToRemember());
        apply(agent);
        setSavedAt(new Date().toISOString());
        if (targetId === 'new' && !wizard)
            onNavigate(`/employees/${agent.id}/config${suffix}`, true);
        return agent;
    }
    // 向导只收一句自然语言描述，名称 / 岗位名称 / 岗位职责 / 工作范围 / 行为指令全部由模型补全。
    // 生成结果只是预填草稿：每个字段仍可手改，失败也只提示、不阻断手动填写与创建——
    // 没有可用模型方案时后端返回 model_profile_unavailable，此时照常手动填即可。
    async function suggestProfile() {
        if (!brief.trim() || suggesting)
            return;
        setSuggesting(true);
        setSuggestError('');
        try {
            const draft = await post<{
                name: string; job_title: string; job_description: string;
                work_scope: string; system_prompt: string;
            }>('/agents/suggest-profile', { brief: brief.trim() });
            setName(draft.name);
            setConfig(current => ({ ...current, system_prompt: draft.system_prompt }));
            setWizardProfile(current => ({
                ...current,
                job_title: draft.job_title,
                job_description: draft.job_description,
                work_scope: draft.work_scope,
            }));
        }
        catch (error) {
            // post() throws `Error("<status> · <detail>")`, which errorText maps to a readable
            // sentence; anything else falls back to the generic failure copy.
            setSuggestError(errorText(error instanceof Error ? error.message : String(error)) || t("wizard.ai.failed"));
        }
        finally {
            setSuggesting(false);
        }
    }
    function submit(publish = false) {
        if (!name.trim() || !config.system_prompt.trim()) {
            if (wizard) editName();
            else if (!name.trim()) editName();
            else setView('config');
            return;
        }
        // D-1 parity: only engines that bind a platform Chat profile require
        // one to publish. A CLI engine owns its provider/model in its own
        // config, and the server normalises its legacy aliases to null, so a
        // React-only gate here made every Codex Agent unpublishable (P7 defect).
        // Read the *effective* React binding (typed block or legacy aliases),
        // not one physical location: a restored/published draft may carry it in
        // either form, and both must be empty before the publish is blocked.
        const reactToPublish = engineUsesPlatformModel(config) ? readExecution(config).react : null;
        if (publish && engineUsesPlatformModel(config) && (!reactToPublish?.model_profile_id || !reactToPublish?.model_profile_version)) {
            setView('config');
            requestAnimationFrame(() => document.getElementById('agent-model-settings')?.scrollIntoView({ block: 'start' }));
            void action.run(async () => { throw new Error(t("请先选择已发布的 Chat 配置方案；没有可选方案时，请前往模型网关配置并发布。")); }, '');
            return;
        }
        // 创建页只收基础信息，能力配置（模型/记忆/工具）留到详情页补全：
        // 草稿允许不完整，发布时仍由详情页的同一套校验拦住。
        if (!wizard && !(config.memory_types?.length)) {
            setView('config');
            requestAnimationFrame(() => document.getElementById('agent-memory')?.scrollIntoView({ block: 'start' }));
            void action.run(async () => { throw new Error(t("请至少选择一种记忆类型")); }, '');
            return;
        }
        // 工号不再由向导收集：后端在首次建档时自动分配下一个可用工号（EMP-####），
        // 需要调整时到详情页改。这里只把用户填了的档案字段发出去。
        const overCap = memoryOverCap();
        if (overCap && !window.confirm(overCap))
            return;
        // An alias conflict or an unregistered triple is reported against the
        // field the contract names, and never sent as a half-applied draft.
        // 创建页不再暴露模型设置，因此这里也不拦草稿——否则用户没有任何入口能消掉这个报错。
        const blockers = wizard ? [] : executionIssues(config);
        if (blockers.length) {
            requestAnimationFrame(() => document.getElementById('agent-model-settings')?.scrollIntoView({ block: 'start' }));
            void action.run(async () => { throw new Error(blockers.join('\n')); }, '');
            return;
        }
        requestAnimationFrame(() => {
            if (!wizard && view === 'config' && !form.current?.reportValidity())
                return;
            void action.run(async () => {
                const agent = dirty || !selected ? await save() : selected;
                if (wizard) {
                    const profile = Object.fromEntries(Object.entries(wizardProfile).map(([key, value]) =>
                        [key, typeof value === 'string' ? value.trim() || null : value]));
                    if (Object.keys(profile).length) await patch('/agents/' + agent.id + '/profile', profile);
                    onNavigate('/employees/' + agent.id + '/overview' + suffix, true);
                }
                if (publish) {
                    await post(`/agents/${agent.id}/publish`, { revision: agent.draft_revision });
                    apply(await api<Agent>(`/agents/${agent.id}`));
                }
                rows.refresh();
                versions.refresh();
                differences.refresh();
            }, publish ? t("当前配置已保存并发布") : t("草稿已保存"));
        });
    }
    function setWorkEnabled(agent: Agent, enabled: boolean) {
        Modal.confirm({
            title: t(enabled ? 'employeeProfile.enable' : 'employeeProfile.disable'),
            content: t(enabled ? 'employeeProfile.enableHint' : 'employeeProfile.disableHint'),
            okText: t('确认'),
            cancelText: t('取消'),
            onOk: () => action.run(async () => {
                const status = await patch<Pick<Agent, 'work_enabled'>>(
                    '/agents/' + encodeURIComponent(agent.id) + '/work-status', { enabled },
                );
                setSelected(previous => previous?.id === agent.id ? { ...previous, ...status } : previous);
                rows.refresh();
            }),
        });
    }

    async function archive(agent: Agent) { await patch(`/agents/${agent.id}/archive`, { archived: !agent.archived, revision: agent.draft_revision }); rows.refresh(); }
    function saveDuties() {
        if (!selected || !dutiesDraft)
            return;
        const agentId = selected.id;
        void action.run(async () => {
            const profile = await patch<AgentProfile>(`/agents/${agentId}/profile`, {
                job_description: dutiesDraft.job_description.trim() || null,
                work_scope: dutiesDraft.work_scope.trim() || null,
            });
            setSelected(previous => previous && previous.id === agentId ? { ...previous, profile } : previous);
            setDutiesDraft(null);
            rows.refresh();
        }, t('employeeProfile.dutiesSaved'));
    }
    function deleteAgent() {
        if (!deleteTarget || !admin)
            return;
        void action.run(async () => {
            try {
                await api(`/agents/${deleteTarget.id}?revision=${deleteTarget.draft_revision}`, { method: 'DELETE' });
                setDeleteTarget(null);
                rows.refresh();
            }
            catch (error) {
                const detail = error instanceof Error ? error.message : t("删除失败，请重试。");
                const reasons: Record<string, string> = {
                    agent_referenced_by_application: t("该智能体仍被服务应用引用，暂不能删除。请先解除应用绑定。"),
                    agent_referenced_by_applications: t("该智能体仍被服务应用引用，暂不能删除。请先解除应用绑定。"),
                    agent_referenced_by_service_applications: t("该智能体仍被服务应用引用，暂不能删除。请先解除应用绑定。"),
                    agent_referenced_by_evaluations: t("该智能体仍有关联的评测用例或报告，暂不能删除，以保留评测追溯关系。"),
                    agent_has_active_runs: t("该智能体还有排队或运行中的任务，请等待结束或取消任务后重试。"),
                    agent_has_open_handoffs: t("该智能体还有未完成的人工接管，请先结束人工协同。"),
                    agent_has_pending_actions: t("该智能体还有待确认操作，请先完成处理后重试。"),
                    agent_must_be_archived: t("只能删除已归档的智能体，请刷新列表后检查状态。"),
                    agent_revision_conflict: t("智能体已被修改或恢复，请关闭弹窗并刷新列表后重新操作。"),
                    agent_not_found: t("该智能体已不存在，请关闭弹窗并刷新列表。"),
                };
                throw new Error(Object.entries(reasons).find(([code]) => detail.includes(code))?.[1] || detail);
            }
        }, t("智能体已永久删除，历史对话和运行记录已保留"));
    }
    function toggle(key: 'tool_names' | 'knowledge_base_ids', id: string) {
        setConfig(c => {
            const next = { ...c, [key]: c[key].includes(id) ? c[key].filter(x => x !== id) : [...c[key], id] };
            if (key === 'knowledge_base_ids' && c.knowledge_strategies) {
                next.knowledge_strategies = { ...c.knowledge_strategies };
                delete next.knowledge_strategies[id];
            }
            return next;
        });
    }
    // 发布态（配置维度）与接单态（运营维度）并列展示，互不替代：published_version 是
    // 运行时硬依赖——运行时用它 join agent_versions 取 config，取不到就 409
    // agent_not_published；团队默认执行者判定也是 published_version AND work_enabled。
    // 所以 work_enabled / work_status 只能补充，不能顶替发布徽标。
    // 一致性约定：work_enabled 为 false 时不渲染 work_status，避免「已停用 · 工作中」
    // 这种自相矛盾的组合（两个字段在库里没有任何一致性约束）。
    // work_status 为 NULL 表示未知（见迁移 0093 的注释），不静默当成空闲。
    function workBadges(agent: Agent | null | undefined) {
        if (!agent || agent.work_enabled === undefined)
            return null;
        const enabled = agent.work_enabled !== false;
        const status = agent.profile?.work_status;
        return <>
            <StatusLabel tone={enabled ? 'success' : 'neutral'}>{enabled ? t("已启用") : t("已停用")}</StatusLabel>
            {enabled && status === 'working' && <StatusLabel tone="info">{t("工作中")}</StatusLabel>}
            {enabled && status === 'idle' && <StatusLabel tone="neutral">{t("空闲")}</StatusLabel>}
            {enabled && status === 'error' && <StatusLabel tone="danger">{t("运行异常")}</StatusLabel>}
        </>;
    }
    // 卡片上的发布态徽标只渲染「已归档」与「未发布」两种，「已发布」已按产品要求
    // 从列表隐藏：列表是运营视角，关心的是这个员工现在能不能接单（work_enabled /
    // work_status），发布与否属于配置视角，详情页 topbar 与概览页「发布状态」仍可查。
    // 这里仅是不渲染，published_version 仍是运行时硬依赖，字段与后端 API 均未改动。
    function cardPublishBadge(agent: Agent) {
        if (agent.archived)
            return <StatusLabel status="archived">{t("已归档")}</StatusLabel>;
        if (!agent.published_version)
            return <StatusLabel status="unpublished">{t("未发布")}</StatusLabel>;
        return null;
    }
    function showValue(field: string, value: unknown) {
        if (field==='knowledge_strategies' && value && typeof value==='object')
            return Object.entries(value).map(([id,mode])=>(bases.data?.find(b=>b.id===id)?.name||id)+' · '+strategyLabel(mode)).join('、')||t('wiki.rag');
        if (value == null)
        return t("未设置"); if (Array.isArray(value))
        return value.map(id => field === 'skill_refs' ? id.id + ' v' + id.version : field === 'knowledge_base_ids' ? bases.data?.find(b => b.id === id)?.name || id : id).join('、') || t("无"); if (field === 'model_profile_id')
        return models.data?.find(m => m.id === value)?.name || String(value); return String(value); }
    if (editor && targetId !== 'new' && selected?.id !== targetId)
        return <div className="agent-workspace"><Button onClick={back}>{t("返回列表")}</Button>{routeError ? <><Alert error={t("无法打开 Agent：{{v0}}", { v0: errorText(routeError) })}/><Button onClick={() => setLoadRevision(v => v + 1)}>{t("重试加载")}</Button></> : <Spin tip={t("正在加载 Agent")}><div style={{ minHeight: 160 }}/></Spin>}</div>;
    if (!editor)
        return <div className="agent-list-page">
    <div className="agent-toolbar workspace-controls ui-filterbar"><SearchField aria-label={t("搜索 Agent")} placeholder={t('employeeDetail.search')} value={query} maxLength={100} onChange={e => setQuery(e.target.value)}/><Select allowClear aria-label={t('employeeProfile.department')} placeholder={t('employeeProfile.department')}
        value={filters.department || undefined} onChange={department => changeFilters({ department: department ?? '' })}
        options={facets.data?.departments?.map(item => ({ label: item.name, value: item.id }))}/>
      <Select allowClear aria-label={t('团队管理')} placeholder={t('团队管理')}
        value={filters.team || undefined} onChange={team => changeFilters({ team: team ?? '' })}
        options={facets.data?.teams?.map(item => ({ label: item.name, value: item.id }))}/>
      <Checkbox className="agents-archived-toggle" checked={archived} onChange={e => changeFilters({ archived: e.target.checked })}>{t("仅看已归档")}</Checkbox><Button onClick={() => { setQuery(''); changeFilters({ archived: false, department: '', team: '' }); }} icon={<ReloadOutlined aria-hidden/>} aria-label={t("重置")}>{t("重置")}</Button><Button type="primary" icon={<PlusOutlined aria-hidden/>} disabled={!admin} className="agents-create" onClick={() => open(null)}>{t("创建 Agent")}</Button><Button className="agents-reload" icon={<ReloadOutlined />} aria-label={t("刷新")} onClick={() => rows.refresh()} loading={rows.loading} /></div>
    {!admin && <p className="agent-muted">{t("当前为只读角色，可查看配置和对话记录。")}</p>}
    <Alert error={rows.error || action.error}/>{rows.error && <Button onClick={rows.refresh}>{t("重新加载")}</Button>}
    <Spin spinning={rows.loading}><div className="agent-card-grid">{displayedAgents.map((agent, index) => <Card key={agent.id} className={`agent-card ui-card-interactive ${agent.archived ? 'is-archived' : ''}`}>
      <button className="agent-card-main" onClick={() => open(agent)} aria-label={t('employeeDetail.open {{v0}}', { v0: agent.name })}><span className={`agent-card-icon tone-${index % 4}`} aria-hidden="true"><AvatarImage url={agent.avatar_url} fallback={<RobotOutlined />} /></span><div className="agent-card-body"><div className="agent-card-title"><h2 title={agent.name}>{agent.name}</h2><span className="agent-card-badges">{cardPublishBadge(agent)}{workBadges(agent)}</span></div><p>{agent.profile?.job_description || t("这个员工还没有填写岗位职责")}</p></div></button>
      {(agent.profile?.employee_no || agent.profile?.job_title || agent.profile?.department_name || agent.team_names?.length) ? (
        <div className="agent-card-employee-meta">
          {[agent.profile?.employee_no, agent.profile?.job_title, agent.profile?.department_name, ...(agent.team_names ?? [])].filter(Boolean).join(' · ')}
        </div>
      ) : null}
      <div className="agent-card-footer"><div className="agent-card-meta"><span className="agent-card-version">{agent.archived ? t("已归档") : agent.published_version ? `v${agent.published_version}` : t("未发布")}</span>
        {agent.updated_at && <span className="agent-card-time" title={t("更新时间")}><ClockCircleOutlined /> {dateTime(agent.updated_at)}</span>}</div><Dropdown trigger={['click']} menu={{ items: [{ key: 'edit', label: t("查看配置") }, { key: 'records', label: t("对话记录") }, { key: 'archive', label: agent.archived ? t("恢复 Agent") : t("归档 Agent"), disabled: !admin || action.busy }, ...(agent.archived && admin ? [{ key: 'delete', label: t("永久删除"), danger: true, disabled: action.busy }] : [])], onClick: ({ key }) => { if (key === 'delete') {
                    action.clear();
                    setDeleteTarget(agent);
                }
                else if (key === 'archive')
                    void action.run(() => archive(agent), t("归档状态已更新"));
                else
                    if (key === 'edit') onNavigate(`/employees/${agent.id}/config${suffix}`); else open(agent, key === 'records'); } }}><Button type="text" aria-label={t("{{v0}} 更多操作", { v0: agent.name })} icon={<MoreOutlined aria-hidden/>}/></Dropdown></div>
    </Card>)}</div>{!rows.loading && !rows.error && !rows.data?.items.length && <Empty description={t("暂无符合条件的 Agent")}/>}</Spin>
    <Modal title={t("永久删除智能体")} open={!!deleteTarget} onCancel={() => { if (!action.busy) {
            setDeleteTarget(null);
            action.clear();
            rows.refresh();
        } }} onOk={deleteAgent} okText={t("确认永久删除")} cancelText={t("取消")} confirmLoading={action.busy} okButtonProps={{ danger: true, disabled: !admin }} cancelButtonProps={{ disabled: action.busy }} closable={!action.busy} maskClosable={!action.busy} keyboard={!action.busy}>
      <p>{t("确定永久删除「")}<strong>{deleteTarget?.name}</strong>{t("」吗？此操作无法恢复。")}</p>
      <p>{t("智能体配置和发布版本将被删除。历史对话与运行记录会保留，相关会话将转为只读，可在「会话工作台」查看。")}</p>
      <p className="agent-muted">{t("存在服务应用、评测引用或未完成的任务时，系统会阻止删除。")}</p>
      <Alert error={action.error}/>
    </Modal>
    <Pagination className="agent-pagination" current={page} pageSize={pageSize} total={rows.data?.total || 0} showSizeChanger pageSizeOptions={[12, 24, 48]} showTotal={total => t("总共 {{v0}} 条", { v0: total })} onChange={(p, size) => { changeFilters({ page: size === pageSize ? p : 1, pageSize: size }); }}/>
  </div>;
    // 创建页已收敛为单页：原「组织与团队」「能力配置」两步的组织字段并入基础信息，
    // 模型/记忆/工具等能力配置留到详情页补全，创建时不再逐步引导。
    const employeeTabs = [
        ['overview', t('employeeDetail.overview')],
        ['config', t('employeeDetail.capabilities')],
        ['memory', t('employeeDetail.memory')],
        ['records', t('employeeDetail.records')],
        ['analysis', t('employeeDetail.analytics')],
    ];
    // 「基本信息」卡只在新建向导里出现，且只保留名称：所属行业 / 用途标签 / 案例数据
    // 三个分类维度已下线（方案 A），概览页改由 topbar 内联编辑名称。
    const basicSection = (<section id="agent-basic"><h2>{t("基本信息")}</h2><div className="agent-setting-card agent-basic-fields"><Field label={t("名称")}><input ref={nameInput} aria-label={t("Agent 名称")} required maxLength={100} value={name} onChange={e => setName(e.target.value)}/></Field></div></section> );
    const promptSection = (<section id="agent-prompt"><h2>{t("行为指令")}</h2><p className="agent-section-description">{t("告诉 Agent 应该扮演什么角色、如何思考和回答。")}</p><div className="agent-setting-card agent-prompt-card"><textarea aria-label={t("行为指令")} required maxLength={16000} rows={6} value={config.system_prompt} onChange={e => setConfig({ ...config, system_prompt: e.target.value })} placeholder={t("描述角色、任务目标与回答要求\u2026")}/><div className="agent-input-footer"><span>{t("清晰的指令有助于获得稳定的回答")}</span><span>{number(config.system_prompt.length)} / 16,000</span></div></div></section> );
    const replyLanguage = (<section id="agent-runtime"><h2>{t("回复语言")}</h2><div className="agent-setting-card"><Field label={t("回复语言")}><select aria-label={t("回复语言")} value={config.reply_language || 'auto'} onChange={e => setConfig({ ...config, reply_language: e.target.value as AgentConfig['reply_language'] })}><option value="auto">{t("跟随用户语言")}</option><option value="zh-CN">{t("简体中文")}</option><option value="zh-TW">{t("繁體中文")}</option><option value="en">English</option><option value="hi">हिन्दी</option></select></Field><p className="agent-muted">{t("回复语言独立于界面语言，保存并发布后生效。")}</p></div></section> );
    const memorySection = (<section id="agent-memory">
      <h2>{t("记忆")}</h2>
      <div className="agent-memory-summary">
        <div>
          <div className="agent-memory-summary-heading"><strong id="agent-memory-switch-label">{t("客户长期记忆")}</strong>
            <Switch aria-labelledby="agent-memory-switch-label" checked={memoryEnabled} disabled={formDisabled}
              onChange={value => setConfig(current => ({ ...current, memory_enabled: value }))} />
          </div>
          <p>{memorySummary}</p>
        </div>
        <Button onClick={() => { setPreset(null); setMemoryDraft(memorySettings(config)); }}>{t("高级配置")}</Button>
      </div>
    </section> );
    return <ConfigProvider theme={consoleTheme}><div className="agent-workspace agent-editor-workspace">
    <Alert error={action.error}/>
    <div className="agent-workspace-body">
    <main className="agent-work-area">
    <div className="employee-overview-back">
      <Button type="text" icon={<ArrowLeftOutlined />} onClick={back} disabled={action.busy}>{t("返回列表")}</Button>
    </div>
    <header className="agent-topbar"><div className="agent-topbar-identity">{selected ? <AvatarEditor entity="agent" id={selected.id} url={selected.avatar_url} source={selected.avatar_source} className="agent-topbar-avatar" disabled={!admin || !!selected.archived || action.busy} fallback={<RobotOutlined />} onChanged={applyAvatar} /> : <span className="agent-topbar-avatar avatar-editor"><span className="avatar-editor-face"><RobotOutlined /></span></span>}<div className="agent-topbar-copy"><Space wrap size={6}>{nameEditing && !wizard && targetId !== 'new'
      ? <input ref={nameInput} className="agent-name-input" aria-label={t("Agent 名称")} required maxLength={100} value={name}
          onChange={e => setName(e.target.value)}
          onKeyDown={e => { if (e.key === 'Enter') { e.preventDefault(); commitName(); } else if (e.key === 'Escape') { setName(selected?.name ?? ''); setNameEditing(false); } }}
          onBlur={commitName}/>
      : <><Tooltip title={t("修改名称")}><strong title={name || t("新建 Agent")}>{name || t("新建 Agent")}</strong></Tooltip><Button className="agent-name-edit" type="text" size="small" aria-label={t("修改名称")} disabled={formDisabled} icon={<EditOutlined aria-hidden/>} onClick={editName}/></>}<StatusLabel status={selected?.archived ? 'archived' : selected?.published_version ? 'published' : 'unpublished'}>{selected?.archived ? t("已归档") : selected?.published_version ? t("已发布 v{{v0}}", { v0: selected.published_version }) : t("未发布")}</StatusLabel>{workBadges(selected)}<span className={`agent-save-state ${dirty ? 'is-dirty' : ''}`}>{dirty ? t("有未保存修改") : savedAt ? t("已保存 {{v0}}", { v0: time(savedAt) }) : t("尚未保存")}</span></Space>{view === 'overview' && selected && (selected.profile?.employee_no || selected.profile?.job_title) &&
      <p>{[selected.profile?.employee_no, selected.profile?.job_title].filter(Boolean).join(' · ')}</p>}
    {selected?.profile?.job_description && <p title={selected.profile.job_description}>{selected.profile.job_description}</p>}</div></div><Space className="agent-topbar-actions" wrap>
      {!wizard && selected && view !== 'test' && <Button icon={<ExperimentOutlined />} onClick={() => { setPreviewExpanded(false); setView('test'); }}>{t('employeeDetail.test')}</Button>}
      {view === 'test' && <Button onClick={() => setView('config')}>{t('employeeDetail.capabilities')}</Button>}
      {!wizard && selected && !selected.archived && admin && selected.work_enabled !== undefined &&
        <Button disabled={action.busy} onClick={() => setWorkEnabled(selected, !selected.work_enabled)}>
          {t(selected.work_enabled ? 'employeeProfile.disable' : 'employeeProfile.enable')}
        </Button>}
{!wizard && <><Button icon={<HistoryOutlined aria-hidden/>} disabled={!selected} onClick={() => setHistory(true)}>{t("版本历史")}</Button><Button icon={<SaveOutlined aria-hidden/>} disabled={!admin || selected?.archived} loading={action.busy} onClick={() => submit()}>{t("保存草稿")}</Button><Button type="primary" icon={<SendOutlined aria-hidden/>} disabled={formDisabled} loading={action.busy} onClick={() => submit(true)}>{t("发布")}</Button></>}</Space></header>
    {!wizard && selected && <nav className="agent-config-tabs employee-detail-tabs" aria-label={t('employeeDetail.navigation')}>
      {employeeTabs.map(([section, label]) => <button type="button" key={section} disabled={section === 'memory'}
        aria-current={view === section ? 'page' : undefined} onClick={() => setView(section)}>{label}</button>)}
    </nav>}
    {view === 'overview' && selected && <div className="employee-overview">
      <div className="employee-overview-grid">
        <Card title={t('employeeProfile.title')}>
          <Descriptions column={1} size="small" items={[
            { key: 'number', label: t('employeeProfile.number'), children: selected.profile?.employee_no || '—' },
            { key: 'position', label: t('employeeProfile.jobTitle'), children: selected.profile?.job_title || '—' },
            { key: 'department', label: t('employeeProfile.department'), children: selected.profile?.department_name || selected.profile?.department_id || '—' },
            { key: 'owner', label: t('employeeProfile.owner'), children: selected.profile?.owner_name || selected.profile?.owner_id || '—' },
          ]} />
        </Card>
        <Card title={t('employeeDetail.status')}>
          <Descriptions column={1} size="small" items={[
            { key: 'published', label: t("发布状态"), children: selected.archived ? t("已归档") : selected.published_version ? t("已发布 v{{v0}}", { v0: selected.published_version }) : t("未发布") },
            { key: 'intake', label: t('employeeDetail.intake'), children: selected.work_enabled === false ? t('employeeProfile.disabled') : selected.work_enabled === true ? t("已启用") : '—' },
            { key: 'updated', label: t("最近更新"), children: selected.updated_at ? dateTime(selected.updated_at) : '—' },
          ]} />
        </Card>
        <Card title={t('employeeProfile.duties')} extra={dutiesDraft
          ? <Space>
              <Button disabled={action.busy} onClick={() => setDutiesDraft(null)}>{t("取消")}</Button>
              <Button type="primary" disabled={action.busy} onClick={saveDuties}>{t("保存")}</Button>
            </Space>
          : <Button type="link" disabled={formDisabled} onClick={() => setDutiesDraft({
              job_description: selected.profile?.job_description ?? '',
              work_scope: selected.profile?.work_scope ?? '',
            })}>{t("编辑")}</Button>}>
          {dutiesDraft
            ? <fieldset disabled={formDisabled} className="agent-basic-fields">
                <Field label={t('employeeProfile.duties')}>
                  <Input.TextArea aria-label={t('employeeProfile.duties')} rows={4} maxLength={4000}
                    value={dutiesDraft.job_description}
                    onChange={event => setDutiesDraft({ ...dutiesDraft, job_description: event.target.value })}/>
                </Field>
                <Field label={t('employeeProfile.scope')}>
                  <Input.TextArea aria-label={t('employeeProfile.scope')} rows={3} maxLength={4000}
                    value={dutiesDraft.work_scope}
                    onChange={event => setDutiesDraft({ ...dutiesDraft, work_scope: event.target.value })}/>
                </Field>
              </fieldset>
            : <Descriptions column={1} size="small" items={[
                { key: 'duties', label: t('employeeProfile.duties'), children: selected.profile?.job_description || '—' },
                { key: 'scope', label: t('employeeProfile.scope'), children: selected.profile?.work_scope || '—' },
              ]} />}
        </Card>
        <Card title={t('employeeDetail.summary')} extra={<Button type="link" onClick={() => setView('config')}>{t("查看配置")}</Button>}>
          {selected.draft.resource_mode === 'global' ? <>
            <Tag color="blue">{t('employeeDetail.globalMode')}</Tag>
            <p className="agent-section-description">{t('employeeDetail.globalActive')}</p>
          </> : <Descriptions column={1} size="small" items={[
            { key: 'tools', label: t("能力与工具"), children: selected.draft.tool_names?.length ?? 0 },
            { key: 'skills', label: t('employeeDetail.skills'), children: selected.draft.skill_refs?.length ?? 0 },
            { key: 'bases', label: t("知识库"), children: selected.draft.knowledge_base_ids?.length ?? 0 },
          ]} />}
        </Card>
      </div>
    </div>}
    <div className={targetId === 'new' ? 'agent-config-view agent-capability-scroll' : 'agent-config-view agent-capability-scroll is-capability-grid'} hidden={view !== 'config'}>
    <form ref={form} onSubmit={e => { e.preventDefault(); if (!wizard) submit(); }} className="agent-config-form" data-wizard-step={wizard ? 0 : undefined}><Alert error={models.error || catalog.error || bases.error}/>{!admin && <p className="agent-muted">{t("当前为只读角色")}</p>}{selected?.archived && <p className="agent-muted">{t("此 Agent 已归档，请返回列表恢复后编辑。")}</p>}<fieldset disabled={!admin || action.busy || selected?.archived}>
    {!wizard && targetId === 'new' && basicSection}
    {wizard && <section id="wizard-step-basic" className="wizard-basic-layout">
      <div className="wizard-basic-main">
        <div className="agent-section-heading">
          <h2><RobotOutlined aria-hidden/> {t('wizard.basic.title')}</h2>
        </div>
        <p className="agent-section-description">{t('wizard.basic.hint')}</p>
        <div className="agent-setting-card wizard-basic-card">
          <div className="wizard-field-grid">
            <Field label={`${t('wizard.basic.name')} *`}>
              <input ref={nameInput} aria-label={t("Agent 名称")} required maxLength={100} value={name}
                placeholder={t('wizard.basic.namePlaceholder')} onChange={e => setName(e.target.value)}/>
            </Field>
            <EmployeeCreationFields profile={wizardProfile} onChange={setWizardProfile}/>
            <WizardOrganizationFields profile={wizardProfile} onChange={setWizardProfile}/>
          </div>
          <CountedTextArea value={wizardProfile.job_description ?? ''} max={300} rows={3} required
            label={t('wizard.basic.duties')} placeholder={t('wizard.basic.dutiesPlaceholder')}
            onChange={job_description => setWizardProfile(current => ({ ...current, job_description }))}/>
          <CountedTextArea value={wizardProfile.work_scope ?? ''} max={300} rows={2}
            label={t('wizard.basic.scope')} placeholder={t('wizard.basic.scopePlaceholder')}
            onChange={work_scope => setWizardProfile(current => ({ ...current, work_scope }))}/>
          <EmployeeAvatarField/>
        </div>
      </div>
      <aside className="wizard-ai-panel">
        <div className="agent-section-heading">
          <h2><ExperimentOutlined aria-hidden/> {t('wizard.ai.title')}</h2>
        </div>
        <p className="agent-section-description">{t('wizard.ai.hint')}</p>
        <div className="agent-setting-card wizard-ai-card">
          <Input.TextArea value={brief} aria-label={t('wizard.ai.title')} rows={4} maxLength={200}
            placeholder={t('wizard.ai.placeholder')} onChange={event => setBrief(event.target.value)}/>
          <span className="wizard-char-count">{brief.length} / 200</span>
          {suggestError && <Alert error={suggestError}/>}
          <Button type="primary" block icon={<ExperimentOutlined aria-hidden/>} loading={suggesting}
            disabled={!admin || !brief.trim()} onClick={() => void suggestProfile()}>
            {t('wizard.ai.generate')}
          </Button>
          <EmployeeAiExamples onPick={setBrief}/>
        </div>
      </aside>
    </section>}
    {/* 创建页只收基础信息：模型/提示词/工具/知识库/记忆全部留到详情页补全。 */}
    {!wizard && <section id="agent-model" className="agent-model-runtime">
      <ExecutionConfigSection pinned={pinned} config={config} onChange={setConfig} agentId={selected?.id ?? null} canEdit={admin && !selected?.archived} busy={action.busy} saveError={action.error} profiles={models.data} replyLanguage={replyLanguage} schema={configSchema.data}
        modelPicker={engineUsesPlatformModel(config) ? <AgentModelPicker key={selected?.id || 'new'} config={config} onChange={setConfig} profiles={models.data} refresh={models.refresh} onConfigure={onConfigureModels} disabled={!admin || action.busy || !!selected?.archived}/> : null}/>
    </section>}
    {!wizard && promptSection}
    {!wizard && <section id="agent-resource-mode">
      <div className="agent-section-heading">
        <h2 id="global-mode-label">{t('employeeDetail.globalMode')}</h2>
        <Switch aria-labelledby="global-mode-label" aria-describedby="global-mode-help"
          checked={globalMode} disabled={formDisabled}
          onChange={checked => setConfig(current => ({ ...current, resource_mode: checked ? 'global' : 'manual' }))}/>
      </div>
      <p id="global-mode-help" role="status" className="agent-section-description">
        {globalMode ? t('employeeDetail.globalActive') : t('employeeDetail.globalHint')}
      </p>
    </section>}
    {!wizard && <EmployeeSkills key={selected?.id + skillMode} engine={skillMode} pinned={pinned} onLibrary={() => onNavigate('/skills')} value={config.skill_refs ?? []}
      disabled={formDisabled || globalMode}
      onChange={skill_refs => setConfig(current => ({ ...current, skill_refs }))}/>}
    {!wizard && <section id="agent-tools"><div className="agent-section-heading"><h2>{t('employeeDetail.connectors')}</h2><Button type="text" icon={<PlusOutlined aria-hidden/>} disabled={formDisabled || globalMode} onClick={() => setPicker('tools')}>{t("添加")}</Button></div><div className="agent-setting-card"><ConnectorBindings catalog={catalog.data} selected={config.tool_names} disabled={formDisabled || globalMode} onRemove={name => toggle('tool_names', name)}/></div></section>}
    {!wizard && <section id="agent-knowledge"><div className="agent-section-heading"><h2>{t("知识库")}</h2><Button type="text" icon={<PlusOutlined aria-hidden/>} disabled={formDisabled || globalMode} onClick={() => { setPickQuery(''); setPicker('knowledge'); }}>{t("添加")}</Button></div><div className="agent-setting-card">{config.knowledge_base_ids.length ? config.knowledge_base_ids.map(id => <div className="agent-binding" key={id}><KnowledgeStrategy id={id} name={bases.data?.find(b => b.id === id)?.name || id}
          scoped={configSchema.data?.knowledge_runtime_scoped} config={config} disabled={formDisabled || globalMode} onChange={mode=>setConfig(current=>{
              return {...current,knowledge_strategies:{...current.knowledge_strategies,[id]:mode}};
          })}/><Button type="text" disabled={formDisabled || globalMode} onClick={() => toggle('knowledge_base_ids', id)}>{t("移除")}</Button></div>) : <div className="agent-binding-empty">{t("点击「添加」选择")}{t("可访问的知识库")}</div>}</div></section>}
    </fieldset>
    {!wizard && view !== 'memory' && memorySection}

    </form></div>
    {selected && <div className="employee-test-workspace agent-chat-panel" hidden={view !== 'test'}>
      <AgentChat key={selected.id} agent={selected} inlineTrace={view === 'test' && !previewExpanded} previewAction={<Button
        icon={previewExpanded ? <FullscreenExitOutlined /> : <FullscreenOutlined />} size="small" aria-pressed={previewExpanded}
        onClick={() => setPreviewExpanded(!previewExpanded)}>{t(previewExpanded ? "退出全屏" : "全屏调试")}</Button>}/>
    </div>}
    {wizard && <div className="employee-create-footer">
      {/* 单页表单：左侧「取消」随时退出已填内容不保留，右侧直接保存草稿。 */}
      <Button disabled={action.busy} onClick={back}>{t('wizard.footer.cancel')}</Button>
      <span className="employee-create-footer-gap"/>
      <Button type="primary" loading={action.busy} disabled={!admin || !name.trim()} onClick={() => submit()}>{t('保存草稿')}</Button>
    </div>}
    {view === 'records' && selected && <div className="employee-detail-scroll"><AgentRecords agentId={selected.id}/></div>}
    {view === 'analysis' && selected && <div className="employee-detail-scroll"><EmployeeAnalytics key={selected.id} agentId={selected.id}/></div>}
    {view === 'memory' && selected && <div className="employee-detail-scroll">
      <Card title={t('employeeDetail.memory')}>{memorySection}</Card>
    </div>}

    </main></div>
    <Modal title={t("记忆高级配置")} open={memoryDraft !== null} onCancel={() => setMemoryDraft(null)}
      className="agent-memory-modal" width={690} okText={t("应用到草稿")} cancelText={t("取消")} okButtonProps={{ disabled: formDisabled }}
      footer={(_, { OkBtn, CancelBtn }) => <div className="agent-memory-modal-footer">
        <Button disabled={formDisabled} onClick={() => {
            setPreset(null);
            setMemoryDraft(memorySettings(withConfigDefaults({ ...wizardConfig(configSchema.data), memory_enabled: config.memory_enabled }, configSchema.data)));
        }}>{t("恢复默认")}</Button><div><CancelBtn /><OkBtn /></div>
      </div>}
      onOk={() => {
          if (formDisabled || !memoryDraft) return;
          setConfig(current => ({ ...current, ...memoryDraft }));
          setMemoryDraft(null);
      }}>
      {memoryDraft && <div className="agent-memory-advanced">
        <Field label={t("应用预设")}><Select aria-label={t("应用预设")} value={preset ?? undefined} disabled={formDisabled}
          onChange={applyMemoryPreset} placeholder={t("选择预设模板")} options={memoryPresets().map(item => ({ value: item.key, label: item.label }))} /></Field>
        <section><h3>{t("读取与检索")}</h3>
          <div className="agent-memory-grid">
            <MemoryToggle label={t("读取记忆")} checked={advancedRead} disabled={formDisabled}
              onChange={value => updateMemoryDraft({ memory_read_enabled: value })} />
            <MemoryToggle label={t("启用 memory_search 检索")} checked={advancedRead && advancedSearch}
              disabled={formDisabled || !advancedRead}
              onChange={value => updateMemoryDraft({ memory_search_enabled: value })} />
          </div>
          <div className="agent-memory-grid agent-memory-limits">
            <Field label={t("单次注入上限")}><InputNumber aria-label={t("单次注入上限")} min={1} precision={0}
              placeholder={t("使用平台默认值")} value={memoryDraft.memory_inject_max_items ?? null} disabled={formDisabled || !advancedRead}
              onChange={value => updateMemoryDraft({ memory_inject_max_items: value })} /><small>{t("平台上限 {{v0}}", { v0: defaultInjectLimit })}</small></Field>
            <Field label={t("检索返回上限")}><InputNumber aria-label={t("检索返回上限")} min={1} precision={0}
              placeholder={t("使用平台默认值")} value={memoryDraft.memory_search_limit ?? null} disabled={formDisabled || !advancedRead || !advancedSearch}
              onChange={value => updateMemoryDraft({ memory_search_limit: value })} /><small>{t("平台上限 {{v0}}", { v0: defaultSearchLimit })}</small></Field>
          </div>
        </section>
        <section><h3>{t("写入与审批")}</h3>
          <MemoryToggle label={t("自动写入记忆")} checked={advancedWrite} disabled={formDisabled}
            onChange={value => updateMemoryDraft({ memory_write: value })} />
          <div className="field"><span>{t("写入策略")}</span><Radio.Group aria-label={t("写入策略")} value={memoryDraft.memory_write_mode ?? 'auto'} disabled={formDisabled || !advancedWrite}
            onChange={event => updateMemoryDraft({ memory_write_mode: event.target.value })}><Radio value="auto">{t("自动写入")}</Radio><Radio value="review">{t("全部人工确认")}</Radio></Radio.Group></div>
          <Field label={t("记忆类型")}><Checkbox.Group aria-label={t("记忆类型")} disabled={formDisabled} value={memoryDraft.memory_types ?? []}
            options={MEMORY_TYPES.map(type => ({ value: type, label: memoryTypeLabel(type) }))} onChange={types => {
              if (types.length) updateMemoryDraft({ memory_types: types as MemoryType[] });
              else toast.error(t("请至少选择一种记忆类型"));
            }} /></Field>
        </section>
        <section><h3>{t("对话与转人工")}</h3>
          <div className="agent-memory-grid">
            <MemoryToggle label={t("滚动摘要")} hint={t("长对话自动压缩为摘要，保持上下文")}
              checked={memoryDraft.summary_enabled !== false} disabled={formDisabled}
              onChange={value => updateMemoryDraft({ summary_enabled: value })} />
            <MemoryToggle label={t("黑名单客户自动转人工")} hint={blacklistForced ? t("平台已开启自动转人工") : undefined}
              checked={blacklistForced || memoryDraft.memory_blacklist_auto_handoff === true} disabled={formDisabled || blacklistForced}
              onChange={value => updateMemoryDraft({ memory_blacklist_auto_handoff: value })} />
          </div>
        </section>
      </div>}
    </Modal>
    <ConnectorPicker open={picker === 'tools'} catalog={catalog.data} loading={catalog.loading} selected={config.tool_names} disabled={!admin || action.busy || selected?.archived} saving={action.busy} onToggle={name => toggle('tool_names', name)} onClose={() => setPicker(null)} onSave={() => { setPicker(null); submit(); }}/>
    <Modal title={t("选择知识库")} open={picker === 'knowledge'} onCancel={() => setPicker(null)} width={560} centered destroyOnHidden className="agent-picker-modal"
      footer={<div className="agent-picker-footer">
        <span className="agent-muted">{t('agentPicker.selected {{v0}} / {{v1}}', { v0: config.knowledge_base_ids.length, v1: 30 })}</span>
        <Space size={8}>
          <Button onClick={() => setPicker(null)}>{t('agentPicker.cancel')}</Button>
          <Button type="primary" loading={action.busy} onClick={() => { setPicker(null); submit(); }}>{t('agentPicker.done')}</Button>
        </Space>
      </div>}>
      <div className="agent-picker-bar"><SearchField placeholder={t("搜索名称")} value={pickQuery} onChange={e => setPickQuery(e.target.value)}/></div>
      <p className="agent-muted agent-picker-hint">{t('agentPicker.saveHint')}</p>
      <div className="agent-picker-body"><Spin spinning={bases.loading}>
        {!bases.loading && !bases.data?.some(b => b.enabled && b.name.toLowerCase().includes(pickQuery.toLowerCase())) && <Empty description={t("没有匹配的知识库")}/>}
        {bases.data?.filter(b => b.enabled && b.name.toLowerCase().includes(pickQuery.toLowerCase())).map(b => <label className="agent-tool-row" key={b.id}>
          <Checkbox checked={config.knowledge_base_ids.includes(b.id)} disabled={!config.knowledge_base_ids.includes(b.id) && config.knowledge_base_ids.length >= 30} onChange={() => toggle('knowledge_base_ids', b.id)}/>
          <span className="agent-tool-body"><span className="agent-tool-name">{b.name}</span></span>
        </label>)}
      </Spin></div>
    </Modal>
    <Drawer title={t("版本历史与差异")} open={history} onClose={() => setHistory(false)} size={640}><Alert error={versions.error || differences.error || action.error}/><Spin spinning={versions.loading}><h3>{t("发布历史")}</h3>{!versions.data?.length && <Empty description={t("尚无发布版本")}/>}{versions.data?.map(v => <div className="agent-version" key={v.version}><div><strong>{t("版本 ")}{v.version}</strong>{v.version === selected?.published_version && <Tag color="green">{t("当前发布")}</Tag>}<p className="agent-muted">{time(v.created_at)}</p></div><Button disabled={!admin || action.busy || selected?.archived || v.version === selected?.published_version} onClick={() => void action.run(async () => { await post(`/agents/${selected!.id}/rollback`, { version: v.version }); setSelected(previous => previous ? { ...previous, published_version: v.version } : previous); versions.refresh(); differences.refresh(); rows.refresh(); }, t("已切换发布版本，草稿保持不变"))}>{t("切换到此版本")}</Button></div>)}</Spin>{selected?.published_version && <><h3>{t("已保存草稿与当前发布版本")}</h3>{dirty && <p className="agent-muted">{t("下方比较不包含尚未保存的修改。")}</p>}{differences.data?.changes.length === 0 && <Empty description={t("配置一致")}/>}{differences.data?.changes.map(c => <div className="agent-diff" key={c.field}><strong>{c.field === 'skill_refs' ? t('employeeDetail.skills') : fieldLabels(configSchema.data)[c.field] || c.field}</strong><div><span>{t("发布版本")}</span><p>{showValue(c.field, c.published)}</p></div><div><span>{t("已保存草稿")}</span><p>{showValue(c.field, c.draft)}</p></div></div>)}</>}</Drawer>
  </div></ConfigProvider>;
}
