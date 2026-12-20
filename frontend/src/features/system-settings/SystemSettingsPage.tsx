import { useState, type ReactNode } from 'react';
import { App, Button, Input, Select, Switch, Tag } from 'antd';
import {
  AppstoreOutlined, ArrowRightOutlined, BellOutlined, FileTextOutlined,
  RobotOutlined, SafetyOutlined, SettingOutlined, ApartmentOutlined, InfoCircleOutlined,
} from '@ant-design/icons';
import { t } from '../../i18n';
import { useResource } from '../../shared/components/ui';
import { ManagedPanel, Revisions } from './ManagedPanel';
import { ExecutionAdaptersPanel } from './ExecutionAdaptersPanel';
import { defaultSettings, type SystemSettings } from './settings';
import './system-settings.css';

export interface SystemSettingsPageProps {
  value: SystemSettings;
  onSave: (value: SystemSettings) => Promise<boolean>;
  version: number;
  onReload: () => void;
  onNavigate: (path: string) => void;
}

const sections = [
  { id: 'basic', icon: SettingOutlined },
  { id: 'services', icon: ApartmentOutlined },
  { id: 'security', icon: SafetyOutlined },
  { id: 'notifications', icon: BellOutlined },
  { id: 'other', icon: AppstoreOutlined },
  { id: 'conversation', icon: RobotOutlined },
  { id: 'memory', icon: AppstoreOutlined },
  { id: 'monitor', icon: BellOutlined },
  { id: 'retention', icon: FileTextOutlined },
  { id: 'skill', icon: AppstoreOutlined },
  { id: 'engines', icon: ApartmentOutlined },
] as const;

const label = (key: string) => t('systemSettings.' + key);

function CardHeading({ icon, title, caption, badge }: { icon: ReactNode; title: string; caption: string; badge?: ReactNode }) {
  return <header className="ss-card-heading">
    <span className="ss-icon" aria-hidden>{icon}</span>
    <div><h2>{title}{badge}</h2><p>{caption}</p></div>
  </header>;
}

export function SystemSettingsPage({ value, version, onReload, onSave, onNavigate }: SystemSettingsPageProps) {
  const [active, setActive] = useState<typeof sections[number]['id']>('basic');
  const candidates = useResource<{ id: string; name: string; published_version: number; resource_mode: string; engine_id: string }[]>('/conversations/assistant/candidates');
  const [draft, setDraft] = useState(value);
  const { message } = App.useApp();
  const [saving, setSaving] = useState(false);

  function update<K extends keyof SystemSettings>(key: K, next: SystemSettings[K]) {
    setDraft(previous => ({ ...previous, [key]: next }));
  }

  const basic = <section className="ss-card">
    <CardHeading icon={<FileTextOutlined />} title={label('info')} caption={label('infoHint')} />
    <div className="ss-fields">
      <label><span>{label('name')}</span><Input required maxLength={60} value={draft.name} onChange={event => update('name', event.target.value)} /></label>
      <div><span>{label('language')}</span><Select aria-label={label('language')} value={draft.language} onChange={next => update('language', next)} options={[
        { value: 'zh-CN', label: '简体中文' }, { value: 'zh-TW', label: '繁體中文' },
        { value: 'en', label: 'English' }, { value: 'hi', label: 'हिन्दी' },
      ]} /></div>
      <div><span>{label('timezone')}</span><Select aria-label={label('timezone')} value={draft.timezone} onChange={next => update('timezone', next)} options={[
        { value: 'Asia/Shanghai', label: label('shanghai') }, { value: 'UTC', label: 'UTC' },
        { value: 'Asia/Kolkata', label: label('kolkata') },
      ]} /></div>
      <div><span>{label('version')}</span><span className="ss-switch"><Switch aria-label={label('version')} checked={draft.showVersion} onChange={next => update('showVersion', next)} /><InfoCircleOutlined aria-hidden /></span></div>
    </div>
  </section>;

  const assistant = <section className="ss-card ss-assistant">
    <div className="ss-assistant-art" aria-hidden><span /><img src="/assets/assistant/nexus-mark.png" alt="" /><span /></div>
    <CardHeading icon={<img src="/assets/assistant/nexus-mark.png" alt="" />} title={label('assistant')} caption={label('assistantHint')}
      badge={<Tag color={draft.assistant ? 'success' : 'default'}>{label(draft.assistant ? 'enabled' : 'disabled')}</Tag>} />
    <div className="ss-assistant-body">
      <div className="ss-switch"><Switch aria-label={label('enableAssistant')} checked={draft.assistant} onChange={next => update('assistant', next)} />{label('enableAssistant')}</div>
      <div className="ss-binding">
        <span>{label('binding')}</span>
        <div>
          <Select disabled={!draft.assistant} aria-label={label('binding')} allowClear
            loading={candidates.loading} value={draft.assistantAgentId} placeholder={t('请选择已发布的 AI 员工')}
            showSearch={{optionFilterProp: 'name'}}
            onChange={id => update('assistantAgentId', id ?? null)}
            labelRender={({label: selected}) => selected ?? t('绑定员工不可用')}
            options={candidates.data?.map(a => ({value: a.id, name: a.name, label:
              <span className="ss-agent"><RobotOutlined />{a.name}
                <Tag color="success">v{a.published_version}</Tag>
                <Tag>{a.engine_id}</Tag><Tag color={a.resource_mode === 'global' ? 'blue' : undefined}>
                  {a.resource_mode === 'global' ? t('全局能力') : t('手动配置')}</Tag>
              </span>}))} />
          <p>{candidates.error || label('bindingHint')}</p>
        </div>
        <Button type="link" htmlType="button" onClick={() => onNavigate(draft.assistantAgentId ? `/employees/${draft.assistantAgentId}/config` : '/employees')}>{label('agentConfig')}<ArrowRightOutlined /></Button>
      </div>
    </div>
  </section>;

  const toggles = (items: { key: 'announcements' | 'incidents' | 'sessionReminder' | 'compactDates'; hint: string }[]) =>
    <div className="ss-toggle-list">{items.map(({ key, hint }) => <div key={key}>
      <span>{label(key)}</span><Switch aria-label={label(key)} checked={draft[key]} onChange={next => update(key, next)} /><small>{label(hint)}</small>
    </div>)}</div>;

  const notifications = <section className="ss-card">
    <CardHeading icon={<BellOutlined />} title={label('noticeTitle')} caption={label('noticeHint')} />
    {toggles([{ key: 'announcements', hint: 'announcementsHint' }, { key: 'incidents', hint: 'incidentsHint' }])}
  </section>;

  return <div className="ss-page">
    <div className="ss-title"><span className="ss-icon"><SettingOutlined /></span><div>
      <div className="ss-crumb">{t('系统管理')} <span aria-hidden>›</span> {label('title')}</div>
      <h1>{label('title')}</h1><p>{label('subtitle')}</p>
    </div></div>
    <div className="ss-layout">
      <nav className="ss-nav" aria-label={label('title')}>
        {sections.map(({ id, icon: Icon }) => <button key={id} type="button" aria-current={active === id ? 'page' : undefined} onClick={() => setActive(id)}><Icon />{id === 'engines' ? t('employeeDetail.engine') : ['conversation','memory','monitor','retention','skill'].includes(id) ? t('managed.' + id) : label(id)}</button>)}
      </nav>
      {['conversation','memory','monitor','retention','skill'].includes(active) ? <ManagedPanel key={active} group={active} /> : active === 'engines' ? <ExecutionAdaptersPanel /> : <form className="ss-form" onSubmit={async event => {
        event.preventDefault();
        if (!draft.name.trim()) { void message.warning(label('required')); return; }
        const saved = { ...draft, name: draft.name.trim() };
        if (saving) return;
        setSaving(true);
        const success = await onSave(saved);
        setSaving(false);
        if (!success) { void message.error(t('managed.error')); return; }
        setDraft(saved);
        void message.success(label('saved'));
      }}>
        <div className="ss-panels">
          {active === 'basic' && <>{basic}{assistant}{notifications}</>}
          {active === 'services' && assistant}
          {active === 'notifications' && notifications}
          {active === 'security' && <section className="ss-card">
            <CardHeading icon={<SafetyOutlined />} title={label('security')} caption={label('securityHint')} />
            {toggles([{ key: 'sessionReminder', hint: 'sessionHint' }])}
            <Button type="link" onClick={() => onNavigate('/security')}>{t('会话与安全')}<ArrowRightOutlined /></Button>
          </section>}
          {active === 'other' && <section className="ss-card">
            <CardHeading icon={<AppstoreOutlined />} title={label('other')} caption={label('otherHint')} />
            {toggles([{ key: 'compactDates', hint: 'compactDatesHint' }])}
          </section>}
        </div>
        <footer className="ss-actions"><Revisions group="general" version={version} refresh={onReload} /><Button onClick={onReload}>{t('managed.reload')}</Button><Button onClick={() => setDraft({ ...defaultSettings })}>{t('重置')}</Button><Button type="primary" loading={saving} htmlType="submit">{label('save')}</Button></footer>
      </form>}
    </div>
  </div>;
}
