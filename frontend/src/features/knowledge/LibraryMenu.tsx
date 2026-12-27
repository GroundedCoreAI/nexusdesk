import { Alert, Button, Dropdown, Input, Modal, Spin } from 'antd';
import { CopyOutlined, DeleteOutlined, MoreOutlined } from '@ant-design/icons';
import { useState } from 'react';
import { t } from '../../i18n';
import { api, post } from '../../shared/api/client';
import { useAction, useResource } from '../../shared/components/ui';
import { knowledgeWorkspace } from './knowledgeOperations';

interface LibraryTarget {
  id: string;
  name: string;
}

interface DeleteChecks {
  references: { kind: string; name: string }[];
  active_tasks: boolean;
}

const referenceKinds: Record<string, string> = {
  knowledge_application: '知识应用', agent: 'Agent', open_application: '开放平台应用', service_application: '服务应用',
};

export function LibraryMenu({ library, onCopy, onDelete }: {
  library: LibraryTarget;
  onCopy: (id: string) => void;
  onDelete: () => void;
}) {
  const [mode, setMode] = useState<'copy' | 'delete'>();
  const [name, setName] = useState('');
  const action = useAction();
  const path = knowledgeWorkspace + '/libraries/' + library.id;
  const checks = useResource<DeleteChecks>(mode === 'delete' ? path + '/delete-check' : null, 3000);
  const blocked = !checks.data || !!checks.error || checks.data.references.length > 0 || checks.data.active_tasks;

  function close() {
    action.clear();
    setMode(undefined);
  }

  return <>
    <Dropdown trigger={['click']} menu={{ items: [
      { key: 'copy', icon: <CopyOutlined />, label: t('复制') },
      { key: 'delete', icon: <DeleteOutlined />, label: t('删除'), danger: true },
    ], onClick: ({ key }) => {
      action.clear();
      if (key === 'copy') {
        const suffix = t('（副本）');
        setName(library.name.slice(0, 100 - suffix.length) + suffix);
        setMode('copy');
      } else {
        setMode('delete');
      }
    } }}>
      <Button type="text" icon={<MoreOutlined />} aria-label={t('操作') + ' · ' + library.name} />
    </Dropdown>
    {mode && <Modal open title={t(mode === 'copy' ? '复制知识库' : '删除知识库')}
      onCancel={close} closable={!action.busy} maskClosable={!action.busy} keyboard={!action.busy}
      cancelButtonProps={{ disabled: action.busy }} confirmLoading={action.busy}
      okText={t(mode === 'copy' ? '复制' : '删除')}
      okButtonProps={{ danger: mode === 'delete', disabled: mode === 'copy' ? !name.trim() : blocked }}
      onOk={() => void action.run(async () => {
        if (mode === 'copy') {
          const copy = await post<{ id: string }>(path + '/copy', { name: name.trim() });
          setMode(undefined);
          onCopy(copy.id);
        } else {
          try {
            await api<void>(path, { method: 'DELETE' });
          } catch (error) {
            checks.refresh();
            throw error;
          }
          setMode(undefined);
          onDelete();
        }
      })}>
      {mode === 'copy' ? <>
        <p>{t('副本复用原文件，分片独立，创建后为待发布。')}</p>
        <Input aria-label={t('知识库名称')} value={name} maxLength={100} onChange={event => setName(event.target.value)} />
      </> : <>
        <p><strong>{library.name}</strong></p>
        <p>{t('删除后将移出知识库列表，文档中心和其他知识库仍可使用共享文档。')}</p>
        {checks.error ? <Alert type="error" message={checks.error} /> : !checks.data ? <Spin /> : <>
          {checks.data.references.length > 0 && <Alert type="warning" message={t('请先解除以下引用')} description={
            <ul>{checks.data.references.map(ref => <li key={ref.kind + ':' + ref.name}>{t(referenceKinds[ref.kind] ?? ref.kind)} · {ref.name}</li>)}</ul>
          } />}
          {checks.data.active_tasks && <Alert type="warning" message={t('请等待处理任务结束或取消任务后再删除。')} />}
        </>}
      </>}
      {action.error && <Alert type="error" message={action.error} />}
    </Modal>}
  </>;
}
