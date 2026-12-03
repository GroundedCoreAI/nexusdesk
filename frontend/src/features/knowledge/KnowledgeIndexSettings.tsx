import { Alert, Button, Descriptions, InputNumber, Select, Space } from 'antd';
import { useState } from 'react';
import { t } from '../../i18n';
import { put } from '../../shared/api/client';
import { useAccess, useAction, useResource } from '../../shared/components/ui';
import type { LibraryWorkspace } from './libraryData';
import { knowledgeWorkspace } from './knowledgeOperations';

export type RetrievalMode = 'keyword' | 'vector' | 'hybrid';
export interface EmbeddingRef { id: string; version: number }
interface Profile { id: string; name: string; published_version: number | null }
interface ProfileVersion {
  version: number;
  snapshot: { routes?: { model?: { embedding_dimension?: number } }[] };
}

export const profileList = '/model-gateway/catalog/profiles?operation=embed&enabled=true&page_size=200';
const modeLabels = { keyword: 'knowledgeIndex.keyword', vector: '向量检索', hybrid: '混合检索' } as const;

export function KnowledgeEmbeddingSummary({ workspace }: { workspace: LibraryWorkspace }) {
  const mode = workspace.settings?.mode ?? 'keyword';
  const embedding = workspace.settings?.embedding;
  const catalog = useResource<{ items: Profile[] }>(mode === 'keyword' || !embedding ? null : profileList);
  const versions = useResource<ProfileVersion[]>(mode !== 'keyword' && embedding
    ? '/model-gateway/profiles/' + embedding.id + '/versions' : null);
  if (mode === 'keyword') return <span>{t(workspace.settings?.embedding === undefined ? '未配置' : modeLabels.keyword)}</span>;
  if (!embedding) return <span>{t('未配置')}</span>;
  const profile = catalog.data?.items.find(item => item.id === embedding.id);
  const dimension = versions.data?.find(item => item.version === embedding.version)
    ?.snapshot.routes?.[0]?.model?.embedding_dimension;
  return <span>{profile?.name ?? embedding.id} · v{embedding.version}
    {dimension != null && ' · ' + t('{{count}} dimensions', { count: dimension })}</span>;
}

interface Props {
  workspace: LibraryWorkspace;
  onSaved: (settings: LibraryWorkspace['settings'], revision: number) => void;
}

const defaultStrategies = {
  hybrid: 'knowledgeDocumentChunks.hybrid',
  fixed: '固定长度分片',
  recursive: '按段落分片',
} as const;

export function KnowledgeIndexSettings({ workspace, onSaved }: Props) {
  const { admin } = useAccess();
  const chunking = workspace.settings?.chunking;
  const [strategy, setStrategy] = useState(chunking?.strategy ?? 'hybrid');
  const [size, setSize] = useState(chunking?.size ?? 800);
  const [overlap, setOverlap] = useState(chunking?.overlap ?? 100);
  const [editingRevision, setEditingRevision] = useState<number>();
  const action = useAction();
  const locked = !admin || action.busy;
  const changed = strategy !== (chunking?.strategy ?? 'hybrid')
    || size !== (chunking?.size ?? 800) || overlap !== (chunking?.overlap ?? 100);
  const markEditing = () => setEditingRevision(revision => revision ?? workspace.revision);

  return <Space orientation="vertical" size={16} className="kl-index-settings">
    {action.error && <Alert type="error" showIcon title={action.error} />}
    {action.notice && <Alert type="success" showIcon title={action.notice} />}
    <Descriptions column={1} items={[
      { key: 'embedding', label: t('向量化模型'), children: <KnowledgeEmbeddingSummary workspace={workspace} /> },
      { key: 'mode', label: t('knowledgeIndex.mode'), children: t(modeLabels[workspace.settings?.mode ?? 'keyword']) },
      { key: 'strategy', label: t('默认分片策略'), children: <Select aria-label={t('默认分片策略')}
        value={strategy} disabled={locked} onChange={value => { markEditing(); setStrategy(value); }}
        options={Object.entries(defaultStrategies).map(([value, label]) => ({ value, label: t(label) }))} /> },
      { key: 'size', label: t('分片大小'), children: <InputNumber aria-label={t('分片大小')}
        value={size} min={100} max={4000} precision={0} disabled={locked}
        onChange={value => { markEditing(); setSize(value ?? 800); }} /> },
      { key: 'overlap', label: t('分片重叠'), children: <InputNumber aria-label={t('分片重叠')}
        value={overlap} min={0} max={500} precision={0} disabled={locked}
        onChange={value => { markEditing(); setOverlap(value ?? 0); }} /> },
    ]} />
    <Alert type="info" showIcon title={t('knowledgeIndex.locked')} />
    <Button type="primary" disabled={locked || !changed || overlap >= size}
      loading={action.busy} onClick={() => void action.run(async () => {
        const settings = { ...workspace.settings, chunking: { ...chunking, strategy, size, overlap } };
        const saved = await put<{ revision: number }>(knowledgeWorkspace + '/libraries/' + workspace.id + '/settings', {
          settings, revision: editingRevision ?? workspace.revision,
        });
        setEditingRevision(undefined);
        onSaved(settings, saved.revision);
      })}>{t('保存配置')}</Button>
  </Space>;
}
