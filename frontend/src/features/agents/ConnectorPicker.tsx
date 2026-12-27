import { Button, Checkbox, Empty, Modal, Space, Spin, Tag } from 'antd';
import { useMemo, useState } from 'react';
import { t } from '../../i18n';
import { SearchField } from '../../shared/components/SearchField';
import type { ToolBlockedReason, ToolCatalog, ToolConnector } from '../../shared/api/client';

function connectorLabel(connector: ToolConnector) {
    if (connector.kind === 'builtin') return t('agentConnector.builtin');
    if (connector.kind === 'configured') return t('agentConnector.configured');
    return connector.name || t('agentConnector.unassigned');
}

function blockedText(reason: ToolBlockedReason) {
    switch (reason) {
        case 'tool_disabled': return t('agentPicker.blocked.toolDisabled');
        case 'connector_disabled': return t('agentPicker.blocked.connectorDisabled');
        case 'connector_archived': return t('agentPicker.blocked.connectorArchived');
        default: return t('agentPicker.blocked.notPublished');
    }
}

interface Props {
    open: boolean;
    catalog: ToolCatalog | null;
    loading: boolean;
    selected: string[];
    disabled?: boolean;
    saving?: boolean;
    onToggle: (name: string) => void;
    onClose: () => void;
    onSave: () => void;
}

/**
 * Connector-shaped picker for an Agent's capabilities.
 *
 * The previous drawer listed `GET /tools` and dropped everything that was not
 * enabled, so a disabled connector made its capabilities disappear without a
 * word and the raw `source` enum (`builtin`, `configuration`) leaked into the
 * Chinese UI. This renders the catalog's connector axis instead: every row that
 * cannot be bound stays visible with its reason, and platform builtins are
 * labelled where the wording belongs — the console.
 */
export function ConnectorPicker({ open, catalog, loading, selected, disabled, saving, onToggle, onClose, onSave }: Props) {
    const [query, setQuery] = useState('');
    const [expanded, setExpanded] = useState<Record<string, boolean>>({});
    const [showAll, setShowAll] = useState<Record<string, boolean>>({});
    const limit = catalog?.limit ?? 30;
    const atLimit = selected.length >= limit;
    const needle = query.trim().toLocaleLowerCase();
    const groups = useMemo(() => (catalog?.connectors ?? []).map(connector => {
        const label = connectorLabel(connector);
        const matched = (value: string | null | undefined) => !needle || (value ?? '').toLocaleLowerCase().includes(needle);
        // A connector that matches by name keeps all of its capabilities: the
        // operator is looking for the connector, not for a capability substring.
        const named = [label, connector.name, connector.description].some(matched);
        const tools = named ? connector.tools : connector.tools.filter(tool => [tool.name, tool.display_name, tool.description].some(matched));
        return { connector, label, tools, visible: named || tools.length > 0 };
    }).filter(group => group.visible), [catalog, needle]);

    function toggleGroup(names: string[], next: boolean) {
        if (disabled) return;
        const pending = names.filter(name => selected.includes(name) !== next);
        const room = limit - selected.length;
        pending.slice(0, next ? Math.max(0, room) : pending.length).forEach(onToggle);
    }

    function statusTag(connector: ToolConnector) {
        if (connector.status === 'archived') return <Tag>{t('agentConnector.status.archived')}</Tag>;
        if (connector.status === 'disabled') return <Tag>{t('agentConnector.status.disabled')}</Tag>;
        if (connector.kind === 'collection' && connector.status === 'unpublished') return <Tag>{t('agentConnector.status.unpublished')}</Tag>;
        return null;
    }

    // A modal, not a side drawer: connector rows carry a name, an identifier
    // and a description, and 460px forced every one of them onto three lines.
    return <Modal open={open} onCancel={onClose} width={760} centered destroyOnHidden
        className="agent-picker-modal"
        title={<div>
            <div>{t('agentPicker.title')}</div>
            <div className="agent-drawer-sub">{t('agentPicker.subtitle {{v0}}', { v0: catalog?.connectors.length ?? 0 })}</div>
        </div>}
        footer={<div className="agent-picker-footer">
            <span className="agent-muted">{atLimit ? t('agentPicker.limitHint {{v0}}', { v0: limit }) : t('agentPicker.selected {{v0}} / {{v1}}', { v0: selected.length, v1: limit })}</span>
            <Space size={8}>
                <Button onClick={onClose}>{t('agentPicker.cancel')}</Button>
                <Button type="primary" loading={saving} onClick={onSave}>{t('agentPicker.done')}</Button>
            </Space>
        </div>}>
        <div className="agent-picker-bar">
            <SearchField placeholder={t('agentPicker.search')} value={query} onChange={event => setQuery(event.target.value)} />
        </div>
        <p className="agent-muted agent-picker-hint">{t('agentPicker.saveHint')}</p>
        <div className="agent-picker-body">
            <Spin spinning={loading}>
                {!loading && !groups.length && <Empty description={t('agentPicker.empty')} />}
                {groups.map(({ connector, label, tools }) => {
                    const bindable = tools.filter(tool => tool.enabled).map(tool => tool.name);
                    const chosen = bindable.filter(name => selected.includes(name));
                    const all = bindable.length > 0 && chosen.length === bindable.length;
                    const open = expanded[connector.id] ?? true;
                    const shown = showAll[connector.id] ? tools : tools.slice(0, 3);
                    const hidden = tools.length - shown.length;
                    return <section className="agent-connector-group" key={connector.id}>
                        <div className="agent-connector-head">
                            <Checkbox checked={all} indeterminate={chosen.length > 0 && !all}
                                disabled={disabled || !bindable.length} onChange={() => toggleGroup(bindable, !all)}>{label}</Checkbox>
                            <span className="agent-connector-meta">
                                {statusTag(connector)}
                                {t('agentPicker.count {{v0}} / {{v1}}', { v0: connector.available_count, v1: connector.tool_count })}
                            </span>
                            <Button type="link" size="small" onClick={() => setExpanded(current => ({ ...current, [connector.id]: !open }))}>
                                {open ? t('agentPicker.collapse') : t('agentPicker.expand')}
                            </Button>
                        </div>
                        {open && <div className="agent-connector-tools">
                            {/* A connector created but not filled in yet stays visible:
                                the connector center lists it as 未发布, so hiding it here
                                is the one thing that made the two pages disagree. */}
                            {!connector.tool_count
                                ? <div className="agent-connector-note">{t('agentPicker.noApi')}</div>
                                : shown.map(tool => {
                                    const checked = selected.includes(tool.name);
                                    const locked = disabled || (!checked && (atLimit || !tool.enabled));
                                    return <label className={`agent-tool-row${locked ? ' is-locked' : ''}`} key={tool.id}>
                                        <Checkbox checked={checked} disabled={locked} onChange={() => onToggle(tool.name)} />
                                        <span className="agent-tool-body">
                                            <span className="agent-tool-name">{tool.display_name}
                                                {tool.display_name !== tool.name && <code>{tool.name}</code>}
                                            </span>
                                            {tool.description && <span className="agent-tool-desc">{tool.description}</span>}
                                            {tool.blocked_reason && <span className="agent-tool-blocked">{blockedText(tool.blocked_reason)}</span>}
                                            {tool.warnings.includes('credential_missing')
                                                && <span className="agent-tool-warning">{t('agentPicker.credentialMissing')}</span>}
                                        </span>
                                    </label>;
                                })}
                            {hidden > 0 && <Button type="link" size="small"
                                onClick={() => setShowAll(current => ({ ...current, [connector.id]: true }))}>
                                {t('agentPicker.more {{v0}}', { v0: hidden })}
                            </Button>}
                        </div>}
                    </section>;
                })}
            </Spin>
        </div>
    </Modal>;
}
