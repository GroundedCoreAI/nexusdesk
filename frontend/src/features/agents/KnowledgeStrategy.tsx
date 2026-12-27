import { useState } from 'react';
import { Checkbox, Select, Space } from 'antd';
import { t } from '../../i18n';
import type { AgentConfig } from '../../shared/api/client';
import { useResource } from '../../shared/components/ui';
import { wikiPath, type WikiRow, type WikiSettings } from '../knowledge/wiki/wikiApi';

type Strategy = NonNullable<AgentConfig['knowledge_strategies']>[string];
export const strategyLabel = (value:Strategy) => {
    if (value === 'wiki_fallback') return t('wiki.agentFallbackLabel');
    if (value === 'hybrid') return t('wiki.agentHybrid');
    return t(value === 'wiki' ? 'wiki.name' : 'wiki.rag');
};

interface Props {
    id: string;
    name: string;
    config: AgentConfig;
    scoped?: boolean;
    disabled: boolean;
    onChange: (value:Strategy) => void;
}

export function KnowledgeStrategy({id,name,config,disabled,onChange,scoped}:Props) {
    const mode = config.knowledge_strategies?.[id] ?? 'rag';
    const [open,setOpen] = useState(false);
    const root = wikiPath(id);
    const settings = useResource<WikiSettings>((open || mode !== 'rag') && !disabled ? root : null);
    const pages = useResource<WikiRow[]>(settings.data?.enabled ? root+'/pages' : null);
    const ready = settings.data?.enabled && !!pages.data?.length && !pages.error && !settings.error;
    const capable = (!config.engine || (config.engine.engine_id === 'react' && config.engine.protocol_id === 'native')) && !config.disabled_capabilities?.includes('tool_calling') && config.tool_names.includes('knowledge_search') && config.knowledge_base_ids.length <= 20;
    const choice = mode === 'wiki_fallback' ? 'wiki' : mode;
    return <Space orientation="vertical" size={4}>
        <Space wrap>
            <strong>{name}</strong>
            <Select style={{minWidth:168}} disabled={disabled} aria-label={name+' '+t('wiki.agentStrategy')}
                value={choice} onChange={onChange} onOpenChange={setOpen}
                loading={settings.loading || pages.loading}
                options={(['rag','wiki','hybrid'] as const).map(value=>({
                    value,label:strategyLabel(value),disabled:value!=='rag' && (!ready || !capable)
                }))}/>
            {choice==='wiki' && <Checkbox disabled={disabled} checked={mode==='wiki_fallback'}
                onChange={e=>onChange(e.target.checked?'wiki_fallback':'wiki')}>{t('wiki.agentFallback')}</Checkbox>}
        </Space>
        {!disabled && (mode!=='rag'||open) && <small className="agent-muted">
            {scoped===false && <span>{t('wiki.scopeOff')} </span>}
            {!capable?t('wiki.agentNeedsTool'):settings.loading||pages.loading?t('加载中'):
                !ready?t('wiki.agentUnavailable'):t('wiki.count {{count}}',{count:pages.data?.length??0})}
        </small>}
    </Space>;
}
