import { SearchField } from '../../shared/components/SearchField';
import { StatusLabel } from '../../shared/components/StatusLabel';
import { useState } from 'react';
import { ApiOutlined, AppstoreOutlined, ArrowLeftOutlined, AuditOutlined, BookFilled, CalendarOutlined, CheckCircleFilled, ClockCircleOutlined, ClusterOutlined, EditOutlined, FileAddOutlined, FileTextOutlined, MoreOutlined, RobotOutlined, UploadOutlined } from '@ant-design/icons';
import { Button, Dropdown, Empty, Input, Modal, Segmented, Table, Tabs, Tag } from 'antd';
import { t } from '../../i18n';
import type { KnowledgeDraft } from './CreateKnowledgePage';
import type { ImportFile } from './KnowledgeImportPage';
import './knowledge-detail.css';

export interface LibraryDetail extends KnowledgeDraft {
  id: string;
  docs: string;
  chunks: string;
  agents: number;
  status: string;
  index: string;
  version: string;
  date: string;
}

const tabs = ['概览', '文档管理', '分片管理', '索引配置', '关联应用', '权限管理', '版本历史', '处理任务', '操作日志'];
const lines = [
  [54, 40, 42, 28, 16, 16, 26],
  [62, 49, 45, 34, 22, 23, 17],
  [76, 59, 54, 39, 32, 21, 14],
];

function Metric({ icon, label, value }: { icon: React.ReactNode; label: string; value: string | number }) {
  return <div className="kl-metric"><span aria-hidden>{icon}</span><div><small>{t(label)}</small><strong>{value}</strong></div></div>;
}

function UsageTrend({ empty }: { empty: boolean }) {
  const [period, setPeriod] = useState(0);
  const values = empty ? Array<number>(7).fill(88) : lines[period];
  const curve = (offset: number) => values.map((value, index) => {
    const x = index * 100;
    const y = Math.min(88, value + offset);
    if (!index) return 'M ' + x + ' ' + y;
    const previous = Math.min(88, values[index - 1] + offset);
    return 'C ' + (x - 52) + ' ' + previous + ', ' + (x - 48) + ' ' + y + ', ' + x + ' ' + y;
  }).join(' ');
  return <section className="kd-panel kl-trend">
    <header className="kp-toolbar"><h3><AuditOutlined /> {t('使用趋势')}</h3>
      <Segmented value={period} onChange={setPeriod} options={['近 7 天', '近 30 天', '近 90 天'].map((label, value) => ({ label: t(label), value }))} />
    </header>
    <div className="kl-legend"><span>{t('知识调用量')}</span><span>{t('命中次数')}</span></div>
    <div className="kl-chart">
      <div className="kl-axis">{['10,000','8,000','6,000','4,000','2,000','0'].map(value => <span key={value}>{value}</span>)}</div>
      <div className="kl-plot">
        <svg viewBox="-4 0 608 90" preserveAspectRatio="none" role="img" aria-label={t('使用趋势')}>
          <defs><linearGradient id="knowledge-call-fill" x2="0" y2="1"><stop stopColor="#62a6ff" stopOpacity=".38" /><stop offset="1" stopColor="#d8e9ff" stopOpacity=".2" /></linearGradient></defs>
          <path d={curve(0) + ' L 600 90 L 0 90 Z'} fill="url(#knowledge-call-fill)" />
          {[0, 17].map((offset, index) => <g key={offset} stroke={index ? '#81b3ff' : '#0868fc'} fill={index ? '#81b3ff' : '#0868fc'}>
            <path d={curve(offset)} fill="none" strokeWidth="2" vectorEffect="non-scaling-stroke" />
            {values.map((value, i) => <circle key={i} cx={i * 100} cy={Math.min(88, value + offset)} r="3" />)}
          </g>)}
        </svg>
        <div className="kl-dates">{(period === 0 ? ['11-19','11-20','11-21','11-22','11-23','11-24','11-25']
          : period === 1 ? ['10-27','11-01','11-06','11-11','11-16','11-21','11-25']
          : ['08-28','09-12','09-27','10-12','10-27','11-11','11-25']).map(value => <span key={value}>{value}</span>)}</div>
      </div>
    </div>
  </section>;
}

export function KnowledgeLibraryDetail({ library, imported, onImport, onBack }: { library?: LibraryDetail; imported?: ImportFile[]; onImport: () => void; onBack: () => void }) {
  const [tab, setTab] = useState(imported?.length ? 1 : 0);
  const [query, setQuery] = useState('');
  const [action, setAction] = useState<string>();
  const [editedName, setEditedName] = useState<string>();
  const [draftName, setDraftName] = useState('');
  const [addedVersions, setAddedVersions] = useState<string[]>([]);
  const [published, setPublished] = useState(false);

  if (!library) return <section className="kd-panel"><Empty description={t('暂无数据')} /><Button onClick={onBack}>{t('返回')}</Button></section>;
  const name = editedName ?? library.name;
  const empty = library.docs === '0';
  const health = empty ? 0 : library.index === '异常' ? 68 : 92;
  const status = published ? '已发布' : library.status;
  const facts = [
    ['知识库名称', name], ['知识库描述', library.description], ['所属业务', library.business], ['知识库类型', library.type],
    ['Embedding 模型', 'bge-large-zh-v1.5'], ['默认分片策略', t('智能分片（自动识别标题与段落）')], ['索引方式', t('自动索引（导入后立即处理）')],
  ];
  const metrics = [
    [<ClusterOutlined />, '当前版本', library.version], [<FileTextOutlined />, '文档数', library.docs], [<ClusterOutlined />, '分片数', library.chunks],
    [<RobotOutlined />, '关联 AI 员工', library.agents], [<CalendarOutlined />, '创建时间', empty ? '—' : '2026-08-11 10:24'],
    [<ClockCircleOutlined />, '更新时间', library.date],
  ] as const;
  const overview = [
    [<FileTextOutlined />, '文档总数', library.docs], [<ClusterOutlined />, '分片总数', library.chunks], [<ApiOutlined />, '向量数量', empty ? '0' : library.id === 'sample-1' ? '23.8M' : '8.2M'],
    [<AppstoreOutlined />, '关联应用', library.agents], [<RobotOutlined />, '关联 AI 员工', library.agents],
  ] as const;

  function edit() { setDraftName(name); setAction('编辑'); }

  const sectionRows = [
    [],
    [[name + ' · ' + t('产品文档'), t('已发布'), library.date], [name + ' · FAQ', t('已发布'), library.date]],
    [['#001', t('文档预览'), '800 Token'], ['#002', t('使用指南'), '640 Token']],
    facts.slice(4),
    [[t('客服知识应用'), t('已启用')]],
    [[t('可见范围'), t('当前业务')], [t('访问权限'), t('全体成员')]],
    [...addedVersions.map(version => [version, t('待发布')]), ...(!empty ? [[library.version, t(status)]] : [])],
    [[t('文档导入'), t('已完成'), library.date], [t('索引构建'), t(library.index), library.date]],
    [[t('更新知识库'), 'admin', library.date], [t('索引构建'), 'admin', library.date]],
  ];

  return <div className="kd-stack kl-page">
    <div className="kp-toolbar kl-toolbar"><div><Button icon={<ArrowLeftOutlined />} aria-label={t('返回')} onClick={onBack} /><h2>{t('知识库详情')}</h2></div>
      <div>
        <Button icon={<EditOutlined />} onClick={edit}>{t('编辑')}</Button>
        <Button icon={<FileAddOutlined />} onClick={() => { setDraftName(''); setAction('新建版本'); }}>{t('新建版本')}</Button>
        <Button icon={<AuditOutlined />} onClick={() => setAction('发布管理')}>{t('发布管理')}</Button>
        <Button type="primary" icon={<UploadOutlined />} onClick={onImport}>{t('导入文档')}</Button>
        <Dropdown menu={{ items: [{ key: 'history', label: t('操作日志'), onClick: () => setTab(8) }] }}>
          <Button icon={<MoreOutlined />} aria-label={t('操作')} />
        </Dropdown>
      </div>
    </div>
    <section className="kd-panel kl-summary">
      <div className="kl-identity"><span className="kl-book" aria-hidden><BookFilled /></span><div>
        <div className="kl-title"><h2>{name}</h2><StatusLabel status={status === '已发布' ? 'published' : 'staged'}>{t(status)}</StatusLabel></div>
        <p>{library.description}</p><Tag color="blue">{t('所属业务')} · {library.business}</Tag><Tag color="blue">{t('知识库类型')} · {library.type}</Tag>
      </div></div>
      <div className="kl-summary-metrics">{metrics.map(([icon, label, value]) => <Metric key={label} icon={icon} label={label} value={value} />)}</div>
    </section>
    <Tabs activeKey={String(tab)} onChange={value => setTab(Number(value))} items={tabs.map((label, i) => ({ key: String(i), label: t(label) }))} />
    {tab === 0 ? <div className="kl-overview">
      <div className="kd-stack">
        <section className="kd-panel"><h3><AuditOutlined /> {t('知识库概览')}</h3><div className="kl-overview-metrics">
          {overview.map(([icon, label, value]) => <Metric key={label} icon={icon} label={label} value={value} />)}
        </div></section>
        <UsageTrend empty={empty} />
      </div>
      <div className="kd-stack">
        <section className="kd-panel"><h3><BookFilled /> {t('知识健康度')}</h3><div className="kl-health">
          <div className="kl-health-ring" style={{ background: 'conic-gradient(#4cbe50 ' + health + '%, #e0f2df 0)' }}><div><strong>{health} / 100</strong><span>{health >= 90 ? t('优秀') : '—'}</span></div></div>
          <div><ul>{[
            t(empty ? '暂无数据' : '文档处理已完成') + (empty ? '' : '（' + library.docs + ' / ' + library.docs + '）'),
            t('索引状态') + ' · ' + t(library.index),
            t('知识质量得分') + ' · ' + health + ' / 100',
          ].map(item => <li key={item}><CheckCircleFilled /> {item}</li>)}</ul>
          <Button type="link" onClick={() => setAction('知识质量报告')}>{t('查看质量报告')} →</Button></div>
        </div></section>
        <section className="kd-panel kl-facts"><header className="kp-toolbar"><h3><FileTextOutlined /> {t('基础信息')}</h3><Button type="link" icon={<EditOutlined />} onClick={edit}>{t('编辑')}</Button></header>
          <dl>{facts.map(([label, value]) => <div key={label}><dt>{t(label)}</dt><dd title={value}>{value}</dd></div>)}</dl>
        </section>
      </div>
    </div> : tab === 1 ? <section className="kd-panel kl-section">
      <div className="kp-toolbar"><h3>{t('关联文档')}</h3><Button type="primary" icon={<UploadOutlined />} onClick={onImport}>{t('导入文档')}</Button></div>
      <SearchField className="kl-doc-search" allowClear placeholder={t('搜索文档名称')} value={query} onChange={event => setQuery(event.target.value)} />
      <Table rowKey={(_, index) => String(index)} pagination={false} dataSource={[
        ...(imported ?? []).map(file => [file.name, String(Math.max(1, Math.round(file.size * 132))), '已完成']),
        ...(!empty ? (library.id === 'sample-1' ? [['产品使用手册.pdf','128','已发布'],['售后服务规范.docx','56','已发布'],['常见问题.xlsx','86','已发布']]
          : [[name + '.pdf', '64', '已发布']]) : []),
      ].filter(file => file[0].toLocaleLowerCase().includes(query.trim().toLocaleLowerCase()))}
        columns={[{ title: t('文档名称'), render: (_, row) => row[0] }, { title: t('分片数'), render: (_, row) => row[1] },
          { title: t('状态'), render: (_, row) => <StatusLabel status={row[2] === '已完成' ? 'completed' : 'published'}>{t(row[2])}</StatusLabel> }]} />
    </section> : <section className="kd-panel kl-section"><h3>{t(tabs[tab])}</h3>
      <Table rowKey={(_, index) => String(index)} pagination={false} dataSource={empty && [1,2,4,7,8].includes(tab) ? [] : sectionRows[tab]}
        columns={[{ title:t('名称'), render:(_,row) => row[0] }, { title:t('详情'), render:(_,row) => row[1] }, { title:t('更新记录'), render:(_,row) => row[2] ?? '—' }]} />
    </section>}
    {action && <Modal title={t(action)} open onCancel={() => setAction(undefined)} okButtonProps={{ disabled: ['编辑','新建版本'].includes(action) && !draftName.trim() }}
      onOk={() => {
        if (action === '编辑') setEditedName(draftName.trim());
        if (action === '新建版本') { setAddedVersions(previous => [draftName.trim(), ...previous]); setTab(6); }
        if (action === '发布管理') setPublished(true);
        setAction(undefined);
      }}>
      {['编辑','新建版本'].includes(action) ? <Input aria-label={t('名称')} value={draftName} onChange={event => setDraftName(event.target.value)} />
        : <p>{action === '发布管理' ? t(status) : t('知识质量得分') + ' · ' + health + ' / 100'}</p>}
    </Modal>}
  </div>;
}
