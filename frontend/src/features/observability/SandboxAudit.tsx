import { Button, Descriptions, Input, Space } from 'antd';
import { useState } from 'react';
import { t } from '../../i18n';
import { api } from '../../shared/api/client';
import { Panel } from '../../shared/components/ui';

interface Summary {
    status: string;
    phase: string;
    cleanup: string;
    revoked: boolean;
    outcome: string | null;
    error_code: string | null;
    artifact_count: number;
    timing_ms: Record<string, number>;
}

export function SandboxAudit() {
    const [id, setId] = useState('');
    const [busy, setBusy] = useState(false);
    const [failed, setFailed] = useState(false);
    const [result, setResult] = useState<Summary>();
    const valid = /^[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12}$/i.test(id.trim());
    async function lookup() {
        if (!valid || busy) return;
        setBusy(true);
        setFailed(false);
        setResult(undefined);
        try {
            setResult(await api<Summary>('/observability/sandbox/' + id.trim(), { cache: 'no-store' }));
        } catch {
            setFailed(true);
        } finally {
            setBusy(false);
        }
    }
    return <Panel title={t('sandboxOps.title')}>
        <p>{t('sandboxOps.help')}</p>
        <Space.Compact style={{width:'100%', maxWidth:560}}>
            <Input value={id} disabled={busy} aria-label={t('sandboxOps.id')} placeholder={t('sandboxOps.id')}
                onPressEnter={lookup} onChange={event => {
                    setId(event.target.value);
                    setResult(undefined);
                    setFailed(false);
                }}/>
            <Button type="primary" disabled={!valid} loading={busy} onClick={lookup}>{t('sandboxOps.search')}</Button>
        </Space.Compact>
        {failed && <p role="alert">{t('sandboxOps.failed')}</p>}
        {result && <Descriptions bordered size="small" style={{marginTop:16}} column={{xs:1,sm:2,lg:3}}>
            <Descriptions.Item label={t('状态')}>{result.status}</Descriptions.Item>
            <Descriptions.Item label={t('sandboxOps.phase')}>{t('sandboxPhase.'+result.phase)}</Descriptions.Item>
            <Descriptions.Item label={t('sandboxOps.code')}>{result.error_code ?? '—'}</Descriptions.Item>
            <Descriptions.Item label={t('sandboxOps.cleanup')}>{result.cleanup}</Descriptions.Item>
            <Descriptions.Item label={t('sandboxOps.outcome')}>{result.outcome ?? '—'}</Descriptions.Item>
            <Descriptions.Item label={t('sandboxOps.revoked')}>{result.revoked ? t('sandboxOps.yes') : t('sandboxOps.no')}</Descriptions.Item>
            <Descriptions.Item label={t('sandboxOps.files')}>{result.artifact_count}</Descriptions.Item>
            {Object.entries(result.timing_ms).map(([key,value]) =>
                <Descriptions.Item key={key} label={t('runDetail.'+(key==='run_first_text_ms'?'first':key))}>{value} ms</Descriptions.Item>)}
        </Descriptions>}
    </Panel>;
}
