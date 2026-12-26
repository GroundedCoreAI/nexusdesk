import { wikiPath, type WikiSettings } from './wiki/wikiApi';
import { Input, Segmented, Modal, Select, Table } from 'antd';
import { useState, useEffect } from 'react';
import { t } from '../../i18n';
import { api, post } from '../../shared/api/client';
import { useAccess, useAction, useResource } from '../../shared/components/ui';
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
  const {admin,permissions} = useAccess();
  const canTestWiki = admin || permissions.includes('knowledge.manage');
  const libraries = useResource<LibraryRecord[]>(libraryId ? null : '/knowledge-bases');
  const [selected, setSelected] = useState<string[]>([]);
  const [query, setQuery] = useState('');
  const [result, setResult] = useState<SearchHit[]>();
  const ids = libraryId ? [libraryId] : selected;
  const [mode, setMode] = useState('rag');
  const key = canTestWiki ? ids.join(',') : '';
  const [checked, check] = useState('');
  useEffect(()=>{
    const controller=new AbortController();
    check('');
    if(key) void Promise.all(key.split(',').map(id=>api<WikiSettings>(wikiPath(id), {signal:controller.signal})))
      .then(all=>{if(!controller.signal.aborted && all.every(s=>s.enabled)) check(key);})
      .catch(()=>{if(!controller.signal.aborted) check('');});
    return ()=>controller.abort();
  },[key]);
  const ready = !!key && checked===key;
  const wiki = mode === 'wiki' && ready;
  return <Modal open title={t('检索测试')} onCancel={onClose} onOk={() => void action.run(async () => {
    setResult(undefined);
    if (wiki) {
      const hits=await Promise.all(ids.map(id=>post<{items:SearchHit[]}>(wikiPath(id)+'/search',{query:query.trim()})));
      setResult(hits.flatMap(h=>h.items)); return;
    }
    const data = await post<{ items: SearchHit[] }>(knowledgeWorkspace + '/search', { query: query.trim(), kb_ids: ids });
    setResult(data.items);
  }, '')} okText={t('检索测试')} confirmLoading={action.busy} okButtonProps={{ disabled: !query.trim() || !ids.length }}>
    {!libraryId && <Select disabled={action.busy} mode="multiple" maxCount={20} style={{ width: '100%' }} loading={libraries.loading}
      placeholder={t('关联知识库')} options={(libraries.data ?? []).map(library => ({ value: library.id, label: library.name }))}
      value={selected} onChange={value=>{setResult(undefined);setMode('rag');setSelected(value);}} />}
    {canTestWiki && <p>{t('wiki.mode')} <Segmented disabled={action.busy} value={wiki?'wiki':'rag'} options={[
      {value:'rag',label:t('wiki.rag')},{value:'wiki',label:t('wiki.name'),disabled:!ready}
    ]} onChange={value=>{setMode(String(value));setResult(undefined);}}/></p>}
    {canTestWiki && (!ready || wiki) && <p>{t(wiki?'wiki.publishedOnly':'wiki.hint')}</p>}
    <Input.TextArea disabled={action.busy} className="kp-form-description" aria-label={t('检索测试')} maxLength={500} value={query} onChange={event => {setQuery(event.target.value);setResult(undefined);}} />
    {action.error && <p role="alert">{action.error}</p>}
    {result && <Table rowKey="chunk_id" pagination={false} dataSource={result} columns={[
      { title: wiki ? t('wiki.name') : t('文档名称'), dataIndex: 'title' }, { title: t('内容预览'), dataIndex: 'excerpt' },
    ]} />}
  </Modal>;
}
