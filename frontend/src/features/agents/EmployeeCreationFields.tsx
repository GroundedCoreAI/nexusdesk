import { useState } from 'react';
import { AutoComplete, Avatar, Button, Input, Select, Upload } from 'antd';
import { ExperimentOutlined, RobotOutlined, UserOutlined } from '@ant-design/icons';
import { t } from '../../i18n/index';
import type { AgentProfile } from '../../shared/api/client';
import { Alert, Field, useResource } from '../../shared/components/ui';

interface DirectoryOptions {
  departments: { id: string; namespace: string; external_id: string }[];
  owners: { id: string; name: string }[];
}

/** 岗位名称没有字典表，用常见岗位做 AutoComplete 建议，操作者仍可自由输入。 */
const JOB_TITLE_SUGGESTIONS = ['客服专员', '销售顾问', '数据分析师', '运维工程师', '内容运营', '财务审核'];

export function EmployeeCreationFields({ profile, onChange }: {
  profile: Partial<AgentProfile>;
  onChange: (profile: Partial<AgentProfile>) => void;
}) {
  return <>
    {/* 工号留空即可：后端首次建档时自动分配下一个可用工号（EMP-####），需要调整时到详情页改。
        岗位名称与岗位职责可由「AI 生成」补全，这里只是让用户能手动覆盖。 */}
    <Field label={t('employeeProfile.numberAuto')}>
      <Input value={profile.employee_no ?? ''} aria-label={t('employeeProfile.number')}
        placeholder={t('wizard.basic.numberPlaceholder')} maxLength={64}
        onChange={event => onChange({ ...profile, employee_no: event.target.value })}/>
    </Field>
    <Field label={t('wizard.basic.jobTitle')}>
      <AutoComplete value={profile.job_title ?? ''} aria-label={t('employeeProfile.jobTitle')}
        placeholder={t('wizard.basic.jobTitlePlaceholder')} maxLength={128}
        options={JOB_TITLE_SUGGESTIONS.map(value => ({ value }))}
        onChange={job_title => onChange({ ...profile, job_title })}/>
    </Field>
  </>;
}

/**
 * 部门 + 人工负责人。创建页已收敛成单页，「组织与团队」不再是独立步骤，
 * 这两个字段直接并进基础信息网格——不能让简化把字段一起简化掉。
 */
export function WizardOrganizationFields({ profile, onChange }: {
  profile: Partial<AgentProfile>;
  onChange: (profile: Partial<AgentProfile>) => void;
}) {
  const directory = useResource<DirectoryOptions>('/agents/profile/options');
  // departmentKey 保留 namespace：directory_nodes 主键是 (tenant_id, namespace, id)，
  // 不同目录源可能存在同名部门，必须靠 namespace 区分。label 只展示部门名——
  // namespace 是内部数据源标识（当前 mock 数据是 "mock-org"），拼进 label 只会挤掉
  // 真正的部门名。将来接入多个目录源时，应改用 Select 分组而非拼字符串。
  const departmentKey = (namespace: string, id: string) => JSON.stringify([namespace, id]);
  return <>
    <Field label={t('employeeProfile.department')}>
      <Select allowClear loading={directory.loading} showSearch optionFilterProp="label"
        aria-label={t('employeeProfile.department')} disabled={!!directory.error}
        placeholder={t('wizard.basic.departmentPlaceholder')}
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
    <Alert error={directory.error}/>
  </>;
}

/**
 * 头像选择。agents 表目前没有头像字段，这里只在创建会话内做本地预览：
 * 选图后用 FileReader 读成 data URL 立刻回显，但不随创建请求提交。
 * 要真正持久化需要新增列与上传接口——在那是独立一轮改动之前，不能让按钮看起来
 * 「保存成功」却实际丢弃。
 */
export function EmployeeAvatarField() {
  const [preview, setPreview] = useState<string>();
  return <Field label={t('wizard.basic.avatar')}>
    <div className="wizard-avatar-row">
      <Avatar size={44} shape="square" src={preview} icon={preview ? undefined : <RobotOutlined/>}/>
      <Upload accept="image/*" showUploadList={false} beforeUpload={file => {
        const reader = new FileReader();
        reader.onload = () => setPreview(typeof reader.result === 'string' ? reader.result : undefined);
        reader.readAsDataURL(file);
        return false;
      }}>
        <Button size="small" icon={<UserOutlined aria-hidden/>}>{t('wizard.basic.avatarChange')}</Button>
      </Upload>
    </div>
  </Field>;
}

/** 带字数统计的文本域：设计图里岗位职责/工作范围/AI 描述都显示 `当前 / 上限`。 */
export function CountedTextArea({ value, onChange, max, rows, label, placeholder, required }: {
  value: string;
  onChange: (value: string) => void;
  max: number;
  rows: number;
  label: string;
  placeholder?: string;
  required?: boolean;
}) {
  return <Field label={required ? `${label} *` : label}>
    <Input.TextArea value={value} aria-label={label} rows={rows} maxLength={max} placeholder={placeholder}
      onChange={event => onChange(event.target.value)}/>
    <span className="wizard-char-count">{value.length} / {max}</span>
  </Field>;
}

/** AI 生成示例：一次显示 3 条，「换一换」在 6 条之间轮换。 */
export function EmployeeAiExamples({ onPick }: { onPick: (brief: string) => void }) {
  const [offset, setOffset] = useState(0);
  const keys = ['wizard.ai.example1', 'wizard.ai.example2', 'wizard.ai.example3',
    'wizard.ai.example4', 'wizard.ai.example5', 'wizard.ai.example6'];
  const visible = [0, 1, 2].map(index => keys[(offset + index) % keys.length]);
  return <div className="wizard-ai-examples">
    <div className="wizard-ai-examples-head">
      <strong>{t('wizard.ai.examples')}</strong>
      <Button type="link" size="small" onClick={() => setOffset(current => (current + 3) % keys.length)}>
        {t('wizard.ai.refresh')}
      </Button>
    </div>
    {visible.map(key => <button type="button" key={key} className="wizard-ai-example"
      onClick={() => onPick(t(key))}>{t(key)}</button>)}
  </div>;
}

export { ExperimentOutlined };
