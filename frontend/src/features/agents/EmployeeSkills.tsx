import { useEffect, useState } from 'react';
import { Button, Select, Tag } from 'antd';
import { api, type SkillRef } from '../../shared/api/client';
import { t } from '../../i18n';

interface Option extends SkillRef { name: string; key: string }
export interface EmployeeSkillsProps {
  value: SkillRef[];
  disabled: boolean;
  onChange: (next: SkillRef[]) => void;
}

export function EmployeeSkills({ value, disabled, onChange }: EmployeeSkillsProps) {
  const [options, setOptions] = useState<Option[]>([]);
  const [loading, setLoading] = useState(true);
  const [failed, setFailed] = useState(false);
  const [revision, setRevision] = useState(0);
  useEffect(() => {
    const controller = new AbortController();
    setLoading(true);
    setFailed(false);
    void api<Option[]>('/skills/options/agent-bindings', {signal: controller.signal})
      .then(rows => { if (!controller.signal.aborted) setOptions(rows); })
      .catch(() => { if (!controller.signal.aborted) setFailed(true); })
      .finally(() => { if (!controller.signal.aborted) setLoading(false); });
    return () => controller.abort();
  }, [revision]);
  const available = options.filter(item => !value.some(ref => ref.id === item.id));
  return <section id="agent-skills">
    <div className="agent-section-heading"><h2>{t('employeeDetail.skills')}</h2>
      <span className="agent-muted">{value.length} / 10</span></div>
    <p className="agent-section-description">{t('employeeDetail.skillsHint')}</p>
    <div className="agent-setting-card">
      {failed ? <div role="alert">{t('employeeDetail.skillsFailed')}
        <Button type="link" onClick={() => setRevision(n => n+1)}>{t('重试加载')}</Button></div> :
        <Select style={{width:'100%'}} showSearch optionFilterProp="label" value={null}
          aria-label={t('employeeDetail.pickSkill')} placeholder={t('employeeDetail.pickSkill')}
          loading={loading} disabled={disabled || loading || value.length >= 10}
          notFoundContent={t('employeeDetail.noSkill')}
          options={available.map(s => ({value:s.id,label:s.name+' · '+s.key+' · v'+s.version}))}
          onChange={(id:string) => {
            const item = available.find(s => s.id === id);
            if (item) onChange([...value,{id,version:item.version}]);
          }}/>}
      {value.map(ref => {
        const item = options.find(s => s.id === ref.id);
        return <div className="agent-binding" key={ref.id}>
          <span>{item?.name ?? ref.id} <Tag>v{ref.version}</Tag></span>
          {item && item.version > ref.version && <Button type="link" disabled={disabled}
            onClick={() => onChange(value.map(s => s.id === ref.id ? {...s,version:item.version} : s))}>
            {t('employeeDetail.upgradeSkill')} v{item.version}</Button>}
          <Button type="text" disabled={disabled}
            onClick={() => onChange(value.filter(s => s.id !== ref.id))}>{t('移除')}</Button>
        </div>;
      })}
    </div>
  </section>;
}
