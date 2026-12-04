import { StatusLabel } from '../../shared/components/StatusLabel';
import { useEffect, useRef, useState } from 'react';
import { ArrowLeftOutlined, ArrowRightOutlined, BookOutlined, CheckCircleFilled, CloudUploadOutlined, DeleteOutlined, FileTextOutlined, InfoCircleOutlined } from '@ant-design/icons';
import { Button, Checkbox, Collapse, InputNumber, Progress, Radio, Select, Steps, Table, Tag, Upload, message, Modal, Space } from 'antd';
import { errorText, t } from '../../i18n';
import { KnowledgeEmbeddingSummary, KnowledgeIndexSettings } from './KnowledgeIndexSettings';
import type { LibraryWorkspace } from './libraryData';
import type { LibraryDetail } from './KnowledgeLibraryDetail';
import { useAccess, useResource } from '../../shared/components/ui';
import { importLibraryDocument, knowledgeWorkspace, type ImportChunkingPolicy } from './knowledgeOperations';
import type { LibraryChunking } from './CreateKnowledgePage';
import './knowledge-import.css';

interface ImportFile {
  id: string;
  name: string;
  size: number;
  type: string;
  source: File;
  uploaded?: boolean;
  chunks?: number;
  documentId?: string;
  error?: string;
}

const strategies = {
  hybrid: '智能分片（自动识别标题与段落）', fixed: '固定长度分片', recursive: '按段落分片', llm_semantic: 'knowledgeLlmChunk.strategy',
} as const;

const stages = ['文件上传','文档解析','内容分片','向量化','索引构建'];
const options = (values: string[]) => values.map(value => ({ value, label: t(value) }));

export interface KnowledgeImportPageProps {
  library: LibraryDetail;
  workspace: LibraryWorkspace;
  onSettingsSaved: (settings: LibraryWorkspace["settings"], revision: number) => void;
  chunking?: LibraryChunking;
  onBack: () => void;
  onComplete: () => void;
}

export function KnowledgeImportPage({ library, workspace, onSettingsSaved, chunking, onBack, onComplete }: KnowledgeImportPageProps) {
  const { admin } = useAccess();
  const [files, setFiles] = useState<ImportFile[]>([]);
  const [selected, setSelected] = useState<string[]>([]);
  const [folder, setFolder] = useState('');
  const [size, setSize] = useState(chunking?.size ?? 800);
  const [overlap, setOverlap] = useState(chunking?.overlap ?? 100);
  const [strategy, setStrategy] = useState<ImportChunkingPolicy['strategy']>(chunking?.strategy && chunking.strategy in strategies ? chunking.strategy : 'hybrid');
  const [llmProfile, setLlmProfile] = useState<string>();
  const llmCatalog = useResource<{ items: { id: string; name: string; published_version: number | null }[] }>(
    strategy === 'llm_semantic' ? '/model-gateway/catalog/profiles?operation=chat&enabled=true&page_size=200' : null,
  );
  const selectedLlm = llmCatalog.data?.items.find(profile => profile.published_version != null
    && profile.id + ':' + profile.published_version === llmProfile);
  const llmReady = strategy !== 'llm_semantic' || Boolean(selectedLlm);
  const [started, setStarted] = useState(false);
  const [indexSettings, setIndexSettings] = useState(false);
  const operation = useRef<AbortController | null>(null);
  useEffect(() => () => operation.current?.abort(), []);
  const [messages, holder] = message.useMessage();
  const folders = useResource<{ id: string; name: string; parent_id: string | null }[]>(knowledgeWorkspace + '/folders');
  const capabilities = useResource<{ allowed_formats?: string[]; local_formats?: string[]; max_bytes: number; max_files: number }>(knowledgeWorkspace + '/capabilities');
  const folderById = new Map(folders.data?.map(item => [item.id, item]));
  const folderOptions = (folders.data ?? []).map(item => {
    const path = [item.name];
    let parent = item.parent_id;
    const visited = new Set([item.id]);
    while (parent && !visited.has(parent)) {
      visited.add(parent);
      const ancestor = folderById.get(parent);
      if (!ancestor) break;
      path.unshift(ancestor.name);
      parent = ancestor.parent_id;
    }
    return { value: item.id, label: '/' + path.join('/') };
  });
  const formats = capabilities.data?.allowed_formats ?? capabilities.data?.local_formats ?? [];
  const chosen = files.filter(file => selected.includes(file.id));
  const total = chosen.reduce((sum, file) => sum + file.size, 0);
  const uploaded = chosen.filter(file => file.uploaded).length;
  const finished = chosen.filter(file => file.chunks !== undefined).length;
  const done = chosen.length > 0 && finished === chosen.length;
  const vectorMode = (workspace.settings?.mode ?? 'keyword') !== 'keyword';
  const embedded = chosen.filter(file => workspace.documents.some(row =>
    row.document_id === file.documentId && ['draft','published'].includes(row.embedding_count_source ?? ''),
  )).length;
  const progressed = started || uploaded > 0 || finished > 0;
  const progress = chosen.length ? Math.round((uploaded + finished * 2) / (chosen.length * 3) * 100) : 0;

  async function submit() {
    if (operation.current || !admin || !capabilities.data || !llmReady) return;
    if (overlap >= size) {
      void messages.error(t('分片重叠必须小于分片大小'));
      return;
    }
    if (chosen.length > capabilities.data.max_files) {
      void messages.warning(t('文件过多'));
      return;
    }
    const controller = new AbortController();
    operation.current = controller;
    setStarted(true);
    const update = (id: string, fields: Partial<ImportFile>) =>
      setFiles(previous => previous.map(file => file.id === id ? { ...file, ...fields } : file));
    try {
      for (const file of chosen.filter(file => file.chunks === undefined)) {
        if (controller.signal.aborted) break;
        update(file.id, { error: undefined });
        try {
          const result = await importLibraryDocument(library.id, file.source, folder, { strategy, size, overlap, llmProfile: selectedLlm?.published_version == null ? undefined : { id: selectedLlm.id, version: selectedLlm.published_version } },
            controller.signal, () => update(file.id, { uploaded: true }));
          update(file.id, result);
        } catch (error) {
          if (controller.signal.aborted) break;
          const detail = errorText(error instanceof Error ? error.message : t('操作失败'));
          update(file.id, { error: detail });
          void messages.error(file.name + ' · ' + detail);
        }
      }
    } finally {
      operation.current = null;
      if (!controller.signal.aborted) setStarted(false);
    }
  }

  return <div className="ki-page">
    {holder}
    <div className="ki-title"><div><Button icon={<ArrowLeftOutlined />} aria-label={t('返回')} onClick={onBack} /><h2>{t('文档导入与处理配置')}</h2></div>
      <Steps current={progressed ? 2 : chosen.length ? 1 : 0} status={done ? 'finish' : 'process'} items={options(['上传文件','处理配置','确认导入']).map(option => ({ title: option.label }))} />
      <div className="ki-actions"><Button onClick={onBack}>{t('取消')}</Button>
        <Button type="primary" icon={<ArrowRightOutlined />} iconPlacement="end" loading={started} disabled={!chosen.length || started || !admin || !capabilities.data || (!done && !llmReady)}
          onClick={() => done ? onComplete() : void submit()}>{t(done ? '查看文档' : '确认导入')}</Button></div>
    </div>
    <div className="ki-layout">
      <section className="kd-panel ki-files">
        <h3><b>1</b> {t('文件上传')}</h3>
        <Upload.Dragger multiple disabled={started || !admin || !capabilities.data} showUploadList={false} accept={formats.join(',')}
          beforeUpload={file => {
            const ext = file.name.split('.').pop()?.toLowerCase() ?? '';
            if (!formats.includes('.' + ext) || !file.size || file.size > (capabilities.data?.max_bytes ?? 0)) {
              void messages.warning(t('请选择受支持且符合大小限制的文件'));
              return Upload.LIST_IGNORE;
            }
            setFiles(previous => [...previous, { id: file.uid, name: file.name, size: file.size / 1000000, type: ext.toUpperCase(), source: file }]);
            setSelected(previous => [...previous, file.uid]);
            return false;
          }}>
          <CloudUploadOutlined className="ki-upload-icon" />
          <strong>{t('拖拽文件到此处，或点击选择文件')}</strong>
          <span>{capabilities.data ? Math.floor(capabilities.data.max_bytes / 1000000) + ' MB' : '—'}</span>
        </Upload.Dragger>
        <div className="ki-formats">{t('支持格式')}{formats.map(format => <Tag key={format}>{format}</Tag>)}</div>
        <div className="kp-toolbar ki-selection"><span>{t('已选择 {{count}} 个文件', { count: chosen.length })} · {total.toFixed(1)} MB</span>
          <Button type="link" icon={<DeleteOutlined />} disabled={started || !files.length} onClick={() => { setFiles([]); setSelected([]); }}>{t('清空文件')}</Button></div>
        <Table size="small" rowKey="id" pagination={false} dataSource={files} scroll={{x: 420}} rowSelection={{
          selectedRowKeys: selected, onChange: keys => setSelected(keys.map(String)), getCheckboxProps: () => ({ disabled: started }),
        }} columns={[
          { title: t('文件名称'), render: (_, file) => <span className="ki-filename"><FileTextOutlined /> {file.name}</span> },
          { title: t('类型'), dataIndex: 'type' },
          { title: t('大小'), render: (_, file) => file.size.toFixed(1) + ' MB' },
          { title: t('状态'), render: (_, file) => {
            const state = file.error ? 'error' : file.chunks !== undefined ? 'completed' : started && selected.includes(file.id) ? 'running' : 'pending';
            return <span title={file.error}><StatusLabel status={state}>
              {t(state === 'error' ? '失败' : state === 'completed' ? '已完成' : state === 'running' ? '处理中' : '待处理')}
            </StatusLabel></span>;
          } },
          { title: t('操作'), render: (_, file) => <Button type="text" aria-label={t('移除文件') + ' ' + file.name} disabled={started} onClick={() => {
            setFiles(previous => previous.filter(item => item.id !== file.id));
            setSelected(previous => previous.filter(id => id !== file.id));
          }}>×</Button> },
        ]} />
      </section>
      <section className="kd-panel ki-config">
        <h3><b>2</b> {t('导入配置')}</h3>
        <fieldset disabled={started}>
          <label>{t('目标知识库')}<Select value={library.name} disabled suffixIcon={<BookOutlined />} options={[{ value: library.name, label: library.name }]} /></label>
          <label>{t('文档目录')}<Select value={folder} disabled={started || !!folders.error} onChange={setFolder}
            options={[{ value: '', label: '/' }, ...folderOptions]} /></label>
          <div className="ki-field"><span>{t('重复文件处理')}</span><Radio.Group disabled={started} defaultValue="跳过（保留已有文件）" options={options(['跳过（保留已有文件）','覆盖（使用新文件）','保留两份（创建新版本）']).map((item, i) => ({ ...item, disabled: i > 0 }))} /></div>
          <h4>{t('处理配置')}</h4>
          <div className="ki-field"><span>{t('解析方式')}</span><Radio.Group className="ki-horizontal" disabled={started} defaultValue="智能解析（自动识别）" options={options(['智能解析（自动识别）','自定义解析']).map((item, i) => ({ ...item, disabled: i > 0 }))} /></div>
          <label>{t('分片策略')}<Select value={strategy} onChange={setStrategy} disabled={started} options={Object.entries(strategies).map(([value, label]) => ({ value, label: t(label) }))} /></label>
          {strategy === 'llm_semantic' && <>
            <label>{t('knowledgeLlmChunk.model')}<Select aria-label={t('knowledgeLlmChunk.model')} value={llmProfile} onChange={setLlmProfile}
              disabled={started} loading={llmCatalog.loading} showSearch optionFilterProp="label"
              placeholder={t('knowledgeLlmChunk.select')} notFoundContent={t('knowledgeLlmChunk.empty')}
              options={(llmCatalog.data?.items ?? []).flatMap(profile => profile.published_version == null ? [] : [{
                value: profile.id + ':' + profile.published_version,
                label: profile.name + ' · v' + profile.published_version,
              }])} /></label>
            {llmCatalog.error && <Button type="link" onClick={llmCatalog.refresh}>{t('重试')}</Button>}
          </>}
          <label>{t('分片大小')}<InputNumber min={100} max={4000} precision={0} value={size} disabled={started} suffix="Token" onChange={value => setSize(value ?? 800)} /></label>
          <label>{t('分片重叠')}<InputNumber min={0} max={500} precision={0} value={overlap} onChange={value => setOverlap(value ?? 100)} disabled={started} suffix="Token" /></label>
          <div className="ki-field"><span>{t('向量化模型')}</span><Space wrap>
            <KnowledgeEmbeddingSummary workspace={workspace} />
            {admin && <Button type="link" size="small" disabled={started} onClick={() => setIndexSettings(true)}>
              {t('knowledgeIndex.edit')}
            </Button>}
          </Space></div>
          <Modal open={indexSettings} title={t('索引配置')} footer={null} onCancel={() => setIndexSettings(false)}>
            {indexSettings && <KnowledgeIndexSettings workspace={workspace} onSaved={(settings, revision) => {
              onSettingsSaved(settings, revision);
              setIndexSettings(false);
            }} />}
          </Modal>
          <Collapse size="small" items={[{ key:'advanced', label:t('高级选项'), children:<Checkbox disabled defaultChecked>{t('保留文档元数据')}</Checkbox> }]} />
        </fieldset>
      </section>
      <aside className="ki-side">
        <section className="kd-panel"><h3>{t('导入进度')}</h3>
          <div className="ki-progress"><Progress type="circle" size={79} percent={progress ?? 0} /><strong>{t(done ? '导入完成' : started ? '导入中' : '等待确认导入')}</strong></div>
          <ul>{stages.map((stage, i) => {
            const count = i === 0 ? uploaded : i < 3 ? finished : embedded;
            return <li key={stage}><span className={count && count === chosen.length ? 'ki-done' : ''}><CheckCircleFilled /> {t(stage)}</span><span>{i >= 3 && !vectorMode ? t('knowledgeIndex.keyword') : count + ' / ' + chosen.length}</span></li>;
          })}</ul>
        </section>
        <section className="kd-panel"><h3>{t('处理结果预估')}</h3>
          <ul>{[['预估分片数',finished ? chosen.reduce((sum, file) => sum + (file.chunks ?? 0), 0).toLocaleString() : '—'],['预估向量数','—'],['预计耗时','—']].map(([label,value]) => <li key={label}><span>{t(label)}</span><strong>{value}</strong></li>)}</ul>
        </section>
        <section className="kd-panel"><div className="kw-tips ki-tips"><h4><InfoCircleOutlined /> {t('提示')}</h4><ul><li>{t('导入完成后可在发布管理中发布')}</li><li>{t('相同文件会复用现有文档')}</li></ul></div></section>
      </aside>
    </div>
  </div>;
}
