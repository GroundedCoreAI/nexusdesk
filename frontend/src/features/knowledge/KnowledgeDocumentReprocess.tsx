import { Alert, Button, Form, InputNumber, Modal, Select } from 'antd';
import { useState } from 'react';
import { t } from '../../i18n';
import { post } from '../../shared/api/client';
import { useAction, useResource } from '../../shared/components/ui';
import { knowledgeWorkspace } from './knowledgeOperations';
import type { LibraryWorkspace } from './libraryData';

type DocumentRow = LibraryWorkspace['documents'][number];
interface Props {
  workspace: LibraryWorkspace;
  document: DocumentRow;
  onClose: () => void;
}
interface Profile {
  id: string;
  name: string;
  published_version: number | null;
}

const strategies = {
  hybrid: 'knowledgeDocumentChunks.hybrid',
  fixed: '固定长度分片',
  recursive: '按段落分片',
  llm_semantic: 'knowledgeLlmChunk.strategy',
} as const;
type Strategy = keyof typeof strategies;

const profiles = (operation: 'chat') =>
  '/model-gateway/catalog/profiles?operation=' + operation + '&enabled=true&page_size=200';

const modelOptions = (items: Profile[] | undefined) => (items ?? []).flatMap(item =>
  item.published_version == null ? [] : [{
    value: item.id + ':' + item.published_version,
    label: item.name + ' · v' + item.published_version,
  }],
);

function ref(value: string) {
  const [id, version] = value.split(':');
  return { id, version: Number(version) };
}

export function KnowledgeDocumentReprocess({ workspace, document, onClose }: Props) {
  const saved = document.document_chunking;
  const [strategy, setStrategy] = useState<Strategy>(
    saved?.strategy && Object.hasOwn(strategies, saved.strategy) ? saved.strategy as Strategy : 'hybrid',
  );
  const [size, setSize] = useState(saved?.size ?? 800);
  const [overlap, setOverlap] = useState(saved?.overlap ?? 100);
  const [chat, setChat] = useState<string>();
  const [taskId, setTaskId] = useState<string>();
  const action = useAction();
  const chatModels = useResource<{ items: Profile[] }>(strategy === 'llm_semantic' ? profiles('chat') : null);
  const tasks = useResource<{ id: string; status: string; error_code?: string }[]>(taskId
    ? knowledgeWorkspace + '/documents/' + document.document_id + '/tasks' : null, 1500);
  const task = tasks.data?.find(item => item.id === taskId);
  const active = !!taskId && (!task || ['queued', 'running'].includes(task.status));
  const disabled = active || action.busy || task?.status === 'completed';
  const availableChat = modelOptions(chatModels.data?.items);
  const selectedChat = chat ?? (saved?.llm_profile_id && saved.llm_profile_version
    ? saved.llm_profile_id + ':' + saved.llm_profile_version : undefined);
  const validChat = availableChat.some(item => item.value === selectedChat);
  return <Modal open title={t('knowledgeReprocess.title') + ' · ' + document.title}
    onCancel={onClose} okText={t('knowledgeReprocess.submit')} cancelText={t('关闭')}
    confirmLoading={action.busy}
    okButtonProps={{ disabled: disabled || overlap >= size || (strategy === 'llm_semantic' && !validChat) }}
    onOk={() => void action.run(async () => {
      const llm = strategy === 'llm_semantic' && selectedChat ? ref(selectedChat) : undefined;
      const result = await post<{ task_id: string }>(
        knowledgeWorkspace + '/libraries/' + workspace.id + '/documents/' + document.document_id + '/reprocess',
        {
          policy: { strategy, size, overlap, llm_profile_id: llm?.id, llm_profile_version: llm?.version },
        },
      );
      setTaskId(result.task_id);
    }, '')}>
    <Form layout="vertical" disabled={disabled}>
      <Form.Item label={t('分片策略')}>
        <Select aria-label={t('分片策略')} value={strategy} onChange={setStrategy}
          options={Object.entries(strategies).map(([value, label]) => ({ value, label: t(label) }))} />
      </Form.Item>
      {strategy === 'llm_semantic' && <Form.Item label={t('knowledgeLlmChunk.model')}>
        <Select aria-label={t('knowledgeLlmChunk.model')} value={selectedChat} onChange={setChat}
          loading={chatModels.loading} options={availableChat} placeholder={t('knowledgeLlmChunk.select')} />
      </Form.Item>}
      <Form.Item label={t('分片大小')}>
        <InputNumber aria-label={t('分片大小')} min={100} max={4000} precision={0} value={size} onChange={value => setSize(value ?? 800)} />
      </Form.Item>
      <Form.Item label={t('分片重叠')} validateStatus={overlap >= size ? 'error' : undefined}>
        <InputNumber aria-label={t('分片重叠')} min={0} max={500} precision={0} value={overlap} onChange={value => setOverlap(value ?? 0)} />
      </Form.Item>
    </Form>
    {(action.error || tasks.error || chatModels.error || task?.error_code) &&
      <Alert type="error" showIcon title={action.error || tasks.error || chatModels.error || t(task?.error_code ?? '加载失败')} />}
    {active && <Alert type="info" showIcon title={t('处理中')} />}
    {task?.status === 'completed' && <Alert type="success" showIcon title={t('knowledgeReprocess.done')} />}
  </Modal>;
}
