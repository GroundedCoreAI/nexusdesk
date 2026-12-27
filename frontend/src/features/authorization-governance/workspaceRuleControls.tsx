import { useCallback, useEffect, useState, type ReactNode } from 'react';
import { Alert, Button, DatePicker, Form, Select } from 'antd';
import type { Dayjs } from 'dayjs';
import { useTranslation } from 'react-i18next';
import type { BusinessRole, RuleSubject, WorkspaceAuthorizationClient } from '../../shared/api/workspaceAuthorization';

export function useRequest<T>(load: () => Promise<T>) {
  const [result, setResult] = useState<{ load: typeof load; revision: number; data?: T; failed?: boolean }>();
  const [revision, setRevision] = useState(0);
  useEffect(() => {
    let active = true;
    void load().then(data => { if (active) setResult({ load, revision, data }); })
      .catch(() => { if (active) setResult({ load, revision, failed: true }); });
    return () => { active = false; };
  }, [load, revision]);
  const current = result?.load === load && result.revision === revision ? result : undefined;
  return { previous: !current && result?.load === load ? result.data : undefined, data: current?.data, failed: Boolean(current?.failed), loading: !current, refresh: () => setRevision(value => value + 1) };
}

export function useMutation() {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  async function run(mutation: () => Promise<unknown>, onSuccess: () => void) {
    setBusy(true);
    setError('');
    try {
      await mutation();
      onSuccess();
    } catch (failure) {
      setError(failure instanceof Error ? failure.message : 'request_failed');
    } finally {
      setBusy(false);
    }
  }
  return { busy, error, run, clear: () => setError('') };
}

export function ErrorAlert({ failed, error }: { failed?: boolean; error?: string }) {
  const { t } = useTranslation();
  return (failed || error) ? <Alert type="error" showIcon
    title={t('workspaceAuthorization.requestFailed')} description={error || undefined} /> : null;
}

export interface PolicyFields {
  subject_type: string;
  subject_id: string;
  effect: string;
  expires_at?: Dayjs;
}

export function PolicyForm<T extends PolicyFields>({ client, roles, busy, children, save, subject, fixedSubject, initialValues }: {
  client: WorkspaceAuthorizationClient;
  roles: BusinessRole[];
  busy: boolean;
  children: ReactNode;
  save: (values: T) => void;
  subject?: RuleSubject;
  fixedSubject?: boolean;
  initialValues?: Partial<T>;
}) {
  const { t } = useTranslation();
  const [form] = Form.useForm();
  const [memberSearch, setMemberSearch] = useState('');
  const members = useRequest(useCallback(() => client.members(memberSearch), [client, memberSearch]));
  return <Form form={form} layout="vertical" onFinish={save}
    initialValues={{ effect: 'ALLOW', ...initialValues, subject_type: subject?.type ?? 'ROLE', subject_id: subject?.id }}>
    {children}
    <Form.Item name="subject_type" label={t('workspaceAuthorization.subjectType')} rules={[{ required: true }]}>
      <Select disabled={fixedSubject} onChange={() => form.setFieldValue('subject_id', undefined)} options={[
        { value: 'ROLE', label: t('角色') },
        { value: 'USER', label: t('workspaceAuthorization.member') },
      ]} />
    </Form.Item>
    <Form.Item noStyle dependencies={['subject_type']}>
      {({ getFieldValue }) => {
        const kind = getFieldValue('subject_type');
        return <Form.Item name="subject_id" label={t('workspaceAuthorization.subject')} rules={[{ required: true }]}>
          <Select disabled={fixedSubject} showSearch optionFilterProp="label" filterOption={kind === 'USER' ? false : undefined}
            onSearch={kind === 'USER' ? setMemberSearch : undefined}
            options={kind === 'USER'
                ? members.data?.items.filter(row => row.enabled).map(row => ({ value: row.id, label: row.name }))
                : roles.filter(row => !row.retired_at).map(row => ({ value: row.id, label: row.builtin ? t('roleConsole.' + row.code) : row.name }))} />
        </Form.Item>;
      }}
    </Form.Item>
    <Form.Item name="effect" label={t('workspaceAuthorization.effect')} rules={[{ required: true }]}>
      <Select options={['ALLOW', 'DENY'].map(value => ({ value, label: t('workspaceAuthorization.' + value) }))} />
    </Form.Item>
    <Form.Item name="expires_at" label={t('workspaceAuthorization.expiry')}>
      <DatePicker showTime />
    </Form.Item>
    <Button type="primary" htmlType="submit" loading={busy}>{t('workspaceAuthorization.addRule')}</Button>
  </Form>;
}
