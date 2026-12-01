import { Input, Modal, Select, Table } from 'antd';
import { useState } from 'react';
import { t } from '../../i18n';
import { post } from '../../shared/api/client';
import { useAction, useResource } from '../../shared/components/ui';
import { knowledgeWorkspace } from './knowledgeOperations';
import type { LibraryRecord } from './libraryData';

interface SearchHit {
  chunk_id: string;
  title: string;
  excerpt: string;
}

export interface KnowledgeSearchProps {
  libraryId?: string;
  onClose: () => void;
}

export function KnowledgeSearch({ libraryId, onClose }: KnowledgeSearchProps) {
  const action = useAction();
  const libraries = useResource<LibraryRecord[]>(libraryId ? null : '/knowledge-bases');
  const [selected, setSelected] = useState<string[]>([]);
  const [query, setQuery] = useState('');
  const [result, setResult] = useState<SearchHit[]>();
  const ids = libraryId ? [libraryId] : selected;
  return <Modal open title={t('检索测试')} onCancel={onClose} onOk={() => void action.run(async () => {
    setResult(undefined);
    const data = await post<{ items: SearchHit[] }>(knowledgeWorkspace + '/search', { query: query.trim(), kb_ids: ids });
    setResult(data.items);
  }, '')} okText={t('检索测试')} confirmLoading={action.busy} okButtonProps={{ disabled: !query.trim() || !ids.length }}>
    {!libraryId && <Select mode="multiple" maxCount={20} style={{ width: '100%' }} loading={libraries.loading}
      placeholder={t('关联知识库')} options={(libraries.data ?? []).map(library => ({ value: library.id, label: library.name }))}
      value={selected} onChange={setSelected} />}
    <Input.TextArea className="kp-form-description" aria-label={t('检索测试')} maxLength={500} value={query} onChange={event => setQuery(event.target.value)} />
    {action.error && <p role="alert">{action.error}</p>}
    {result && <Table rowKey="chunk_id" pagination={false} dataSource={result} columns={[
      { title: t('文档名称'), dataIndex: 'title' }, { title: t('内容预览'), dataIndex: 'excerpt' },
    ]} />}
  </Modal>;
}
