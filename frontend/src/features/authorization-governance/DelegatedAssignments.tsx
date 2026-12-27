import { useCallback, useState } from 'react';
import { Alert, Button, Select, Space, Tag } from 'antd';
import { useTranslation } from 'react-i18next';
import { api } from '../../shared/api/client';
import { commitRoleBatch, previewRoleBatch, type RolePreview } from '../../shared/api/rolesConsole';
import { ErrorAlert, useMutation, useRequest } from './workspaceRuleControls';

interface Options {
  revision: number;
  members: { id: string; name: string }[];
  roles: { id: string; name: string; actions: string[] }[];
}

export function DelegatedAssignments({ workspace }: { workspace: string }) {
  const { t } = useTranslation();
  const directory = useRequest(useCallback(async () => {
    const headers = { 'X-Workspace-ID': workspace };
    const me = await api<{ permissions?: string[] }>('/me', { headers });
    if (!me.permissions?.includes('role.assign')) return null;
    return api<Options>('/authorization/console/delegation', { headers });
  }, [workspace]));
  const [member, setMember] = useState<string>();
  const [role, setRole] = useState<string>();
  const [preview, setPreview] = useState<RolePreview>();
  const [key, setKey] = useState('');
  const [saved, setSaved] = useState(false);
  const action = useMutation();
  const data = directory.data;
  if (!data) return null;
  function submit() {
    if (!data || !member || !role) return;
    const body = { revision: data.revision, member_ids: [member], add: [role], remove: [] };
    setSaved(false);
    if (!preview) {
      void action.run(async () => {
        setPreview(await previewRoleBatch(workspace, body));
      }, () => setKey(crypto.randomUUID()));
    } else {
      void action.run(() => commitRoleBatch(workspace, body, preview, false, key), () => {
        setMember(undefined);
        setRole(undefined);
        setPreview(undefined);
        setSaved(true);
        directory.refresh();
      });
    }
  }
  return <section className="mc-list">
    <h2>{t('memberConsole.assign')} · {workspace}</h2>
    <p>{t('actionHelp.role.assign')}</p>
    <ErrorAlert error={action.error} />
    {saved && <Alert type="success" title={t('已保存')} />}
    <Space wrap>
      <Select showSearch optionFilterProp="label" disabled={!!preview || action.busy} style={{width:220}}
        value={member} onChange={setMember} aria-label={t('成员')} placeholder={t('成员')}
        options={data.members.map(item => ({ value:item.id, label:item.name+' · '+item.id.slice(0,8) }))}/>
      <Select disabled={!!preview || action.busy} style={{width:220}} value={role} onChange={setRole}
        aria-label={t('角色')} placeholder={t('角色')}
        options={data.roles.map(item => ({value:item.id,label:item.name}))}/>
      <Button type="primary" disabled={!role || !member} loading={action.busy} onClick={submit}>
        {t(preview ? 'memberConsole.apply' : 'memberConsole.preview')}
      </Button>
      <Button disabled={action.busy} onClick={() => {
        setPreview(undefined); setRole(undefined); setMember(undefined); setSaved(false); directory.refresh();
      }}>{t('重置')}</Button>
    </Space>
    {preview && <div aria-live="polite">{preview.changes[0].gained.length ?
      preview.changes[0].gained.map(code => <Tag key={code}>{t('actionHelp.' + code)}</Tag>) :
      t('memberConsole.unchanged')}</div>}
  </section>;
}
