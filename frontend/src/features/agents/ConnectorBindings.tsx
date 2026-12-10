import { Button, Tag } from 'antd';
import { t } from '../../i18n';
import type { ToolCatalog, ToolConnector } from '../../shared/api/client';

function connectorLabel(connector: ToolConnector) {
    if (connector.kind === 'builtin') return t('agentConnector.builtin');
    if (connector.kind === 'configured') return t('agentConnector.configured');
    return connector.name || t('agentConnector.unassigned');
}

interface Props {
    catalog: ToolCatalog | null;
    selected: string[];
    disabled?: boolean;
    onRemove: (name: string) => void;
}

/**
 * The bound capabilities, grouped the way they were chosen.
 *
 * A flat list of tool names hid the two facts an operator needs here: which
 * connector each capability belongs to, and whether that connector can actually
 * be called (its credential is bound, and it is still enabled). Names that left
 * the catalog through a rename are kept visible under their own heading instead
 * of being rendered as if nothing were wrong.
 */
export function ConnectorBindings({ catalog, selected, disabled, onRemove }: Props) {
    if (!selected.length) {
        return <div className="agent-binding-empty">{t('agentConnector.empty')}</div>;
    }
    const connectors: ToolConnector[] = catalog?.connectors ?? [];
    const known = new Set<string>();
    const groups = connectors.map(connector => {
        const tools = connector.tools.filter(tool => selected.includes(tool.name));
        tools.forEach(tool => known.add(tool.name));
        return { connector, tools };
    }).filter(group => group.tools.length > 0);
    const unknown = selected.filter(name => !known.has(name));
    return <>
        {groups.map(({ connector, tools }) => <div className="agent-connector-bound" key={connector.id}>
            <div className="agent-connector-head">
                <strong>{connectorLabel(connector)}</strong>
                {connector.kind === 'collection' && connector.status !== 'enabled'
                    && <Tag>{connector.status === 'archived' ? t('agentConnector.status.archived') : t('agentConnector.status.disabled')}</Tag>}
                {!connector.credential_bound && <Tag color="orange">{t('agentPicker.credentialMissing')}</Tag>}
                <span className="agent-connector-meta">{t('agentPicker.bound {{v0}}', { v0: tools.length })}</span>
            </div>
            {tools.map(tool => <div className="agent-binding" key={tool.id}>
                <span>{tool.display_name}{tool.display_name !== tool.name && <code>{tool.name}</code>}</span>
                <Button type="text" disabled={disabled} onClick={() => onRemove(tool.name)}>{t('移除')}</Button>
            </div>)}
        </div>)}
        {unknown.length > 0 && <div className="agent-connector-bound">
            <div className="agent-connector-head">
                <strong>{t('agentConnector.unknown')}</strong>
                <span className="agent-connector-meta">{t('agentConnector.unknownHint')}</span>
            </div>
            {unknown.map(name => <div className="agent-binding" key={name}>
                <span>{name}</span>
                <Button type="text" disabled={disabled} onClick={() => onRemove(name)}>{t('移除')}</Button>
            </div>)}
        </div>}
    </>;
}
