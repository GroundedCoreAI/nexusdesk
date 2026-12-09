import { Input, Select } from 'antd';
import { t } from '../../i18n/index';
import type { AgentProfile } from '../../shared/api/client';
import { Alert, Field, useResource } from '../../shared/components/ui';

interface DirectoryOptions {
  departments: { id: string; namespace: string; external_id: string }[];
  owners: { id: string; name: string }[];
}

export function EmployeeCreationFields({ profile, onChange, organization = false }: {
  profile: Partial<AgentProfile>;
  onChange: (profile: Partial<AgentProfile>) => void;
  organization?: boolean;
}) {
  const directory = useResource<DirectoryOptions>(organization ? '/agents/profile/options' : null);
  // departmentKey 保留 namespace：directory_nodes 主键是 (tenant_id, namespace, id)，
  // 不同目录源可能存在同名部门，必须靠 namespace 区分。但 label 只展示部门名——
  // namespace 是内部数据源标识（当前 mock 数据是 "mock-org"），拼进 label 只会挤掉
  // 真正的部门名。将来接入多个目录源时，应改用 Select 分组而非拼字符串。
  const departmentKey = (namespace: string, id: string) => JSON.stringify([namespace, id]);
  if (organization) return <>
    <Alert error={directory.error}/>
    <Field label={t('employeeProfile.department')}>
      <Select allowClear loading={directory.loading} showSearch optionFilterProp="label"
        aria-label={t('employeeProfile.department')} disabled={!!directory.error}
        value={profile.department_id && profile.department_namespace
          ? departmentKey(profile.department_namespace, profile.department_id) : undefined}
        options={directory.data?.departments?.map(item => ({
          value: departmentKey(item.namespace, item.id), label: item.external_id,
        }))}
        onChange={value => {
          const [department_namespace, department_id] = value ? JSON.parse(value) as [string, string] : [null, null];
          onChange({ ...profile, department_namespace, department_id });
        }}/>
    </Field>
    <Field label={t('employeeProfile.owner')}>
      <Select allowClear showSearch optionFilterProp="label" loading={directory.loading}
        aria-label={t('employeeProfile.owner')} disabled={!!directory.error} value={profile.owner_id ?? undefined}
        options={directory.data?.owners?.map(owner => ({ value: owner.id, label: owner.name }))}
        onChange={owner_id => onChange({ ...profile, owner_id: owner_id ?? null })}/>
    </Field>
  </>;
  return <>
    {/* 工号留空即可：后端首次建档时自动分配下一个可用工号（EMP-####），需要调整时到详情页改。
        岗位名称与岗位职责可由「AI 生成」补全，这里只是让用户能手动覆盖。 */}
    {(['employee_no', 'job_title', 'job_description', 'work_scope'] as const).map((field, index) => {
      const label = t(['employeeProfile.number', 'employeeProfile.jobTitle', 'employeeProfile.duties', 'employeeProfile.scope'][index]);
      return <Field key={field} label={field === 'employee_no' ? t('employeeProfile.numberAuto') : label}>
        <Input.TextArea value={profile[field] ?? ''} aria-label={label} rows={index < 2 ? 1 : 3}
          maxLength={[64, 128, 4000, 4000][index]} onChange={event => onChange({ ...profile, [field]: event.target.value })}/>
      </Field>;
    })}
  </>;
}
