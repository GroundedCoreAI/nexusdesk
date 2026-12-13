import { Alert, Button, Form, Input, Select, Space, Table, Tag } from 'antd';
import { useEffect, useState } from 'react';
import { useTranslation } from 'react-i18next';
import { api } from '../../shared/api/client';
import { useAccess, useRunStream } from '../../shared/components/ui';

interface LibraryChoice {
  id: string;
  name: string;
}

interface SkillChoice {
  key: string;
  name: string;
  versions: { version: number; semver: string }[];
}

interface ProfileChoice {
  agent_id: string;
  version: number;
  name: string;
}

interface SearchHit {
  chunk_id: string;
  title: string;
  excerpt: string;
}

interface CheckedRun {
  id: string;
  status: string;
  output: string | null;
  error_code: string | null;
}

type RuntimeCheckKind = 'skill' | 'connector' | 'tool';
export type AuthorizationResourceTab = 'knowledge' | RuntimeCheckKind;

interface RuntimeValues {
  profile: string;
  skill?: string;
  version?: number;
  message: string;
  conversation?: string;
}

function useCheckRequest() {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');

  async function runCheck(task: () => Promise<void>) {
    setBusy(true);
    setError('');
    try {
      await task();
    } catch (failure) {
      setError(failure instanceof Error ? failure.message : 'request_failed');
    } finally {
      setBusy(false);
    }
  }

  return { busy, error, runCheck };
}

function KnowledgeCheck({ workspace }: { workspace: string }) {
  const { t } = useTranslation();
  const [knowledgeForm] = Form.useForm();
  const chosenLibrary = Form.useWatch<string>('library', knowledgeForm);
  const [libraries, setLibraries] = useState<LibraryChoice[]>([]);
  const [libraryLoading, setLibraryLoading] = useState(true);
  const [catalogError, setCatalogError] = useState('');
  const [hits, setHits] = useState<SearchHit[]>();
  const { busy, error, runCheck } = useCheckRequest();
  const selectedLibrary = libraries.find(library => library.id === chosenLibrary);
  const bundledPolicyLibrary = selectedLibrary?.name === 'Authorization demo: returns policy'
    || selectedLibrary?.name === 'Authorization demo: vector policy';
  const knowledgeExamples = ['returnsExample', 'restrictedExample'].map(key => ({
    value: key,
    label: t('workspaceAuthorization.' + key + 'Label'),
  }));

  useEffect(() => {
    const controller = new AbortController();
    void api<{ items: LibraryChoice[] }>('/knowledge-workspace/search-library-choices', {
      signal: controller.signal, headers: { 'X-Workspace-ID': workspace },
    }).then(data => { if (!controller.signal.aborted) setLibraries(data.items); })
      .catch(failure => { if (!controller.signal.aborted) setCatalogError(String(failure.message)); })
      .finally(() => { if (!controller.signal.aborted) setLibraryLoading(false); });
    return () => controller.abort();
  }, [workspace]);

  return <Space orientation="vertical" size="middle" style={{ width: '100%' }}>
    {(error || catalogError) && <Alert showIcon type="error" title={t('workspaceAuthorization.requestFailed')}
      description={error || catalogError} />}
    <Form form={knowledgeForm} layout="vertical" initialValues={{ mode: 'keyword' }} onFinish={(values: {
      library: string; query: string; mode: string;
    }) => void runCheck(async () => {
      setHits(undefined);
      const result = await api<{ items: SearchHit[] }>('/knowledge-workspace/search', {
        method: 'POST', headers: { 'X-Workspace-ID': workspace }, body: JSON.stringify({
          kb_ids: [values.library], query: values.query.trim(), mode: values.mode,
        }),
      });
      setHits(result.items);
    })}>
      <Form.Item name="library" label={t('workspaceAuthorization.library')} rules={[{ required: true }]}>
        <Select aria-label={t('workspaceAuthorization.library')} showSearch optionFilterProp="label" loading={libraryLoading}
          placeholder={t('workspaceAuthorization.selectLibrary')}
          options={libraries.map(library => ({ value: library.id, label: library.name }))} />
      </Form.Item>
      <Form.Item label={t('workspaceAuthorization.example')}>
        <Select allowClear aria-label={t('workspaceAuthorization.example')} placeholder={t('workspaceAuthorization.chooseExample')}
          options={knowledgeExamples}
          onChange={key => {
            if (!key) return;
            const query = bundledPolicyLibrary
              ? t('workspaceAuthorization.' + key, { lng: 'en' })
              : t('workspaceAuthorization.' + key);
            knowledgeForm.setFieldValue('query', query);
          }} />
      </Form.Item>
      <Form.Item name="query" label={t('workspaceAuthorization.queryText')} rules={[{ required: true, whitespace: true }]}>
        <Input.TextArea maxLength={500} placeholder={t('workspaceAuthorization.knowledgeQueryPlaceholder')} />
      </Form.Item>
      <Form.Item name="mode" label={t('workspaceAuthorization.searchMode')}>
        <Select options={['keyword', 'vector', 'hybrid'].map(value => ({
          value, label: t('workspaceAuthorization.' + value),
        }))} />
      </Form.Item>
      <Button type="primary" htmlType="submit" loading={busy}>{t('workspaceAuthorization.search')}</Button>
    </Form>
    {hits && <Table size="small" rowKey="chunk_id" dataSource={hits} pagination={false} columns={[
      { title: t('workspaceAuthorization.document'), dataIndex: 'title' },
      { title: t('workspaceAuthorization.result'), dataIndex: 'excerpt' },
    ]} />}
  </Space>;
}

function RuntimeCheck({ workspace, kind, admin, toolName }: { toolName?: string; workspace: string; kind: RuntimeCheckKind; admin: boolean }) {
  const { t } = useTranslation();
  const [form] = Form.useForm<RuntimeValues>();
  const chosenSkill = Form.useWatch('skill', form);
  const [skills, setSkills] = useState<SkillChoice[]>([]);
  const [profiles, setProfiles] = useState<ProfileChoice[]>([]);
  const [loading, setLoading] = useState(true);
  const [catalogError, setCatalogError] = useState('');
  const { busy, error, runCheck } = useCheckRequest();
  const [run, setRun] = useState<CheckedRun>();
  const skillCheck = kind === 'skill';
  const versions = skills.find(skill => skill.key === chosenSkill)?.versions ?? [];
  const stream = useRunStream(!skillCheck ? run?.id ?? null : null, workspace);
  const target = kind === 'tool' && toolName ? toolName : 'ticket_lookup';
  const knowledgeSearch = target === 'knowledge_search';
  const example = t(knowledgeSearch ? 'workspaceAuthorization.returnsExample' : 'workspaceAuthorization.ticketExample');
  const calls = stream.tools.filter(tool => tool.name === target);

  useEffect(() => {
    const controller = new AbortController();
    const options = { signal: controller.signal, headers: { 'X-Workspace-ID': workspace } };
    void Promise.all([
      api<{ items: ProfileChoice[] }>('/assistant-profiles?page_size=100', options),
      skillCheck ? api<{ items: SkillChoice[] }>('/skills/authorization-check', options) : Promise.resolve({ items: [] }),
    ]).then(([profileList, skillList]) => {
      if (controller.signal.aborted) return;
      setProfiles(profileList.items);
      setSkills(skillList.items);
    }).catch(failure => { if (!controller.signal.aborted) setCatalogError(String(failure.message)); })
      .finally(() => { if (!controller.signal.aborted) setLoading(false); });
    return () => controller.abort();
  }, [workspace, skillCheck]);

  function submit(values: RuntimeValues) {
    const profile = profiles.find(item => item.agent_id === values.profile);
    if (!profile || (skillCheck && !versions.some(item => item.version === values.version))) return;
    void runCheck(async () => {
      setRun(undefined);
      setRun(await api<CheckedRun>('/runs', {
        headers: { 'X-Workspace-ID': workspace }, method: 'POST', body: JSON.stringify({
          conversation_id: values.conversation?.trim() || crypto.randomUUID(), message: values.message.trim(),
          profile: { agent_id: profile.agent_id, version: profile.version },
          ...(skillCheck ? { query_skill_version: values.version } : {}),
        }),
      }));
    });
  }

  const purpose = {
    skill: 'workspaceAuthorization.skillCheckPurpose',
    connector: 'workspaceAuthorization.checkConnectorPurpose',
    tool: knowledgeSearch ? 'workspaceAuthorization.checkKnowledgeTool' : 'workspaceAuthorization.checkToolPurpose',
  }[kind];
  const button = {
    skill: 'workspaceAuthorization.checkSkill',
    connector: 'workspaceAuthorization.checkConnector',
    tool: 'workspaceAuthorization.checkTool',
  }[kind];

  return <Space orientation="vertical" size="middle" style={{ width: '100%' }}>
    <p>{t(purpose)}</p>
    {(error || catalogError || stream.error) && <Alert showIcon type="error"
      title={t('workspaceAuthorization.requestFailed')} description={error || catalogError || stream.error} />}
    {!loading && !catalogError && !profiles.length && <Alert showIcon type="info"
      title={t('workspaceAuthorization.checkNoProfiles')} />}
    {skillCheck && !loading && !catalogError && !skills.length && <Alert showIcon type="info"
      title={t('workspaceAuthorization.noRunnableSkills')}
      description={t(admin ? 'workspaceAuthorization.prepareReviewedSkillAdmin'
        : 'workspaceAuthorization.prepareReviewedSkillMember')} />}
    <Form form={form} layout="vertical" onFinish={submit}>
      <Form.Item name="profile" label={t('workspaceAuthorization.profile')} rules={[{ required: true }]}>
        <Select aria-label={t('workspaceAuthorization.profile')} showSearch optionFilterProp="label" loading={loading}
          options={profiles.map(item => ({ value: item.agent_id, label: item.name }))} />
      </Form.Item>
      {skillCheck && <>
        <Form.Item name="skill" label={t('workspaceAuthorization.skill')} rules={[{ required: true }]}>
          <Select aria-label={t('workspaceAuthorization.skill')} loading={loading}
            placeholder={t('workspaceAuthorization.selectSkill')}
            notFoundContent={t('workspaceAuthorization.noRunnableSkills')}
            options={skills.map(skill => ({ value: skill.key, label: skill.name }))}
            onChange={key => {
              const releases = skills.find(skill => skill.key === key)?.versions ?? [];
              form.setFieldValue('version', releases.length === 1 ? releases[0].version : undefined);
            }} />
        </Form.Item>
        <Form.Item name="version" label={t('workspaceAuthorization.skillVersion')} rules={[{ required: true }]}>
          <Select disabled={!chosenSkill} options={versions.map(item => ({
            value: item.version, label: item.semver + ' · #' + item.version,
          }))} />
        </Form.Item>
      </>}
      <Form.Item label={t('workspaceAuthorization.example')}>
        <Select allowClear aria-label={t('workspaceAuthorization.example')} placeholder={t('workspaceAuthorization.chooseExample')}
          options={[{ value: target, label: t(knowledgeSearch ? 'workspaceAuthorization.returnsExampleLabel' : 'workspaceAuthorization.ticketExampleLabel') }]}
          onChange={key => { if (key) form.setFieldValue('message', example); }} />
      </Form.Item>
      <Form.Item name="conversation" label={t('workspaceAuthorization.existingConversation')}>
        <Input maxLength={128} />
      </Form.Item>
      <Form.Item name="message" label={t('workspaceAuthorization.queryText')} rules={[{ required: true, whitespace: true }]}>
        <Input.TextArea maxLength={8000} placeholder={example} />
      </Form.Item>
      <Button type="primary" htmlType="submit" loading={busy} disabled={loading || !profiles.length || (skillCheck && !skills.length)}>
        {t(button)}
      </Button>
    </Form>
    {run && <Space orientation="vertical">
      <span>{run.id} · {run.status} {run.error_code}</span>
      {run.output && <p>{run.output}</p>}
      {(run.status === 'queued' || run.status === 'running') &&
        <Button loading={busy} onClick={() => void runCheck(async () => {
          setRun(await api<CheckedRun>('/runs/' + run.id, { headers: { 'X-Workspace-ID': workspace } }));
        })}>{t('workspaceAuthorization.refreshRun')}</Button>}
    </Space>}
    {calls.map(call => <Space key={call.callId}>
      <Tag color={call.ok ? 'green' : 'orange'}>{t(call.ok ? 'workspaceAuthorization.checkCallSuccess' : 'workspaceAuthorization.checkCallError')}</Tag>
      {call.error && <code>{call.error}</code>}
    </Space>)}
    {!skillCheck && stream.finished && !calls.length &&
      <Alert showIcon type="info" title={t('workspaceAuthorization.checkNoToolCall')} />}
  </Space>;
}

export interface ResourceAuthorizationCheckProps {
  workspace: string;
  resource: AuthorizationResourceTab;
  toolName?: string;
}

export function ResourceAuthorizationCheck({ workspace, resource, toolName }: ResourceAuthorizationCheckProps) {
  const { t } = useTranslation();
  const { admin, role } = useAccess();
  return <Space orientation="vertical" size="middle" style={{ width: '100%' }}>
    <Alert showIcon type="info" title={t('workspaceAuthorization.checkPurpose')} />
    {resource === 'knowledge' ? <KnowledgeCheck workspace={workspace} />
      : admin || role === 'operator' ? <RuntimeCheck workspace={workspace} toolName={toolName} kind={resource} admin={admin} />
        : <Alert showIcon type="info" title={t('workspaceAuthorization.checkRunRoleRequired')} />}
  </Space>;
}
