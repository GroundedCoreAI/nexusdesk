import { useEffect, useState } from 'react';
import { Button, Select, Tag } from 'antd';
import { api, readExecution, type AgentConfig, type SkillRef } from '../../shared/api/client';
import { useResource } from '../../shared/components/ui';
import { t } from '../../i18n';

interface Option extends SkillRef { name: string; key: string; resource_type: 'instruction' | 'package' }

export function skillEngine(config: AgentConfig) {
  const { engine, codex } = readExecution(config);
  if (engine.engine_id !== 'codex') return 'react';
  return engine.protocol_id === 'cli_exec' && codex?.protocol === 'cli_exec' ? 'codex_cli' : 'codex_app_server';
}

const endpoint = '/skills/options/agent-bindings';

export function usePinnedSkills(refs: SkillRef[] = []) {
  const params = new URLSearchParams();
  refs.forEach(ref => params.append('pin', ref.id + ':' + ref.version));
  const query = useResource<Option[]>(refs.length ? endpoint + '/pinned?' + params : null);
  const rows = (query.data ?? []).filter(row => refs.some(ref => ref.id === row.id && ref.version === row.version));
  return { ...query, rows, complete: rows.length === refs.length };
}

function kind(item: Option) {
  return item.resource_type === 'package' ? t('skill.package.title') : t('skill.type.instruction');
}

function badge(item: Option) {
  return <Tag color={item.resource_type === 'package' ? 'purple' : 'blue'}>{kind(item)}</Tag>;
}
export interface EmployeeSkillsProps {
  onLibrary: () => void;
  engine: ReturnType<typeof skillEngine>;
  pinned: ReturnType<typeof usePinnedSkills>;
  value: SkillRef[];
  disabled: boolean;
  onChange: (next: SkillRef[]) => void;
}

export function EmployeeSkills({ onLibrary, engine, pinned, value, disabled, onChange }: EmployeeSkillsProps) {
  const [options, setOptions] = useState<Option[]>([]);
  const [loading, setLoading] = useState(true);
  const [failed, setFailed] = useState(false);
  const [revision, setRevision] = useState(0);
  useEffect(() => {
    const controller = new AbortController();
    setLoading(true);
    setFailed(false);
    void api<Option[]>(endpoint + '?engine=' + engine, {signal: controller.signal})
      .then(rows => { if (!controller.signal.aborted) setOptions(rows); })
      .catch(() => { if (!controller.signal.aborted) setFailed(true); })
      .finally(() => { if (!controller.signal.aborted) setLoading(false); });
    return () => controller.abort();
  }, [revision, engine]);
  const empty = !loading && !failed && options.length === 0;
  const packages = useResource<Option[]>(empty && engine === 'react' ? endpoint + '?engine=codex_cli' : null);
  const packageCount = packages.data?.filter(item => item.resource_type === 'package').length ?? 0;
  const hasScript = engine === 'react' && pinned.rows.some(item => item.resource_type === 'package');
  const available = options.filter(item => !value.some(ref => ref.id === item.id)
    && !(hasScript && item.resource_type === 'package'));
  return <section id="agent-skills">
    <div className="agent-section-heading"><h2>{t('employeeDetail.skills')}</h2>
      <span className="agent-muted">{value.length} / 10</span></div>
    <p className="agent-section-description">{engine === 'codex_cli' ? t('employeeDetail.cliSkills') : engine === 'react' ? t('employeeDetail.reactSandbox') : t('employeeDetail.skillsHint')}</p>
    <div className="agent-setting-card">
      {failed ? <div role="alert">{t('employeeDetail.skillsFailed')}
        <Button type="link" onClick={() => setRevision(n => n+1)}>{t('重试加载')}</Button></div> :
        <Select className="employee-skill-picker" showSearch={{optionFilterProp:"label"}} value={null}
          aria-label={t('employeeDetail.pickSkill')} placeholder={engine !== 'codex_app_server' ? t('employeeDetail.pickSkill') : t('employeeDetail.pickInstruction')}
          loading={loading} disabled={disabled || loading || value.length >= 10}
          notFoundContent={t('employeeDetail.noSkill')}
          options={available.map(s => ({value:s.id,label:s.name+' · '+s.key+' · v'+s.version, item:s}))}
          optionRender={({data}) => <div className="employee-skill-option">
            <span>{data.item.name} · v{data.item.version}<small>{data.item.key}</small></span>{badge(data.item)}
          </div>}
          onChange={(id:string) => {
            const item = available.find(s => s.id === id);
            if (item) onChange([...value,{id,version:item.version}]);
          }}/>}
      {empty && <p className="agent-muted" role="status">
        {t('employeeDetail.noSkill')}
        {packageCount > 0 && t('employeeDetail.packageCount {{v0}}', {v0:packageCount})}
        <Button type="link" size="small" disabled={disabled} onClick={onLibrary}>{t('skill.catalog.title')}</Button>
      </p>}
      {pinned.error && <div role="alert">{t('employeeDetail.skillsFailed')}
        <Button type="link" onClick={pinned.refresh}>{t('重试加载')}</Button></div>}
      {value.map(ref => {
        const pin = pinned.rows.find(s => s.id === ref.id);
        const item = options.find(s => s.id === ref.id);
        return <div className="agent-binding" key={ref.id}>
          <span>{pin?.name ?? item?.name ?? ref.id} {pin ? badge(pin) :
            !pinned.loading && !pinned.error && <Tag color="orange">{t('employeeDetail.skillMissing')}</Tag>} <Tag>v{ref.version}</Tag></span>
          {item && item.version > ref.version && <Button type="link" disabled={disabled}
            onClick={() => onChange(value.map(s => s.id === ref.id ? {...s,version:item.version} : s))}>
            {t('employeeDetail.upgradeSkill')} v{item.version} · {kind(item)}</Button>}
          <Button type="text" disabled={disabled}
            onClick={() => onChange(value.filter(s => s.id !== ref.id))}>{t('移除')}</Button>
        </div>;
      })}
    </div>
  </section>;
}
