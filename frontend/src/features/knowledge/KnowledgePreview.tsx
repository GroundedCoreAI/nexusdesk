import { SearchField } from '../../shared/components/SearchField';
import { StatusLabel } from '../../shared/components/StatusLabel';
import { useState } from 'react';
import dayjs from 'dayjs';
import { AppstoreOutlined, AuditOutlined, BarChartOutlined, BookFilled, CheckCircleOutlined, ClockCircleOutlined, FileTextOutlined, SearchOutlined, SettingOutlined, ThunderboltOutlined } from '@ant-design/icons';
import { Button, Checkbox, DatePicker, Input, Modal, Pagination, Segmented, Select, Switch, Table, Tabs, Tag } from 'antd';
import { t } from '../../i18n';
import type { KnowledgeSection } from '../../app/hashRouter';
import { KnowledgeMetrics, KnowledgeTrend } from './KnowledgeDashboard';
import type { KnowledgeDraft } from './CreateKnowledgePage';
import { KnowledgeLibraryDetail, type LibraryDetail } from './KnowledgeLibraryDetail';
import { KnowledgeImportPage, type ImportFile } from './KnowledgeImportPage';
import './knowledge-preview.css';

const libraries = [
  { name: '产品知识库', description: '管理公司产品介绍、功能说明、版本更新、使用指南等资料。', business: '产品服务', type: '产品知识', docs: '1,268', chunks: '68.5K', agents: 3, status: '已发布', index: '正常', version: 'v2.3', date: '2026-11-25 14:30' },
  { name: '售后知识库', description: '售后政策、故障排查、维修流程、退换货等售后服务知识。', business: '客户服务', type: '服务知识', docs: '582', chunks: '26.8K', agents: 2, status: '已发布', index: '正常', version: 'v1.9', date: '2026-11-24 16:18' },
  { name: 'FAQ 知识库', description: '高频问题与标准解答，覆盖产品咨询、使用、售后等常见问题。', business: '客户服务', type: 'FAQ 问答', docs: '436', chunks: '18.2K', agents: 4, status: '已发布', index: '正常', version: 'v1.6', date: '2026-11-24 10:27' },
  { name: '服务知识库', description: '客户服务流程、服务话术、工单处理规范等运营知识。', business: '运营服务', type: '流程规范', docs: '268', chunks: '11.6K', agents: 2, status: '待发布', index: '构建中', version: 'v1.2-rc', date: '2026-11-25 11:06' },
  { name: '制度规范库', description: '公司管理制度、业务规范、合规要求、操作指引等内部知识。', business: '企业管理', type: '制度规范', docs: '326', chunks: '14.7K', agents: 1, status: '已发布', index: '正常', version: 'v2.0', date: '2026-11-20 09:40' },
  { name: '技术文档库', description: '系统架构、技术方案、接口文档、部署运维等技术资料。', business: '技术支持', type: '技术文档', docs: '892', chunks: '49.1K', agents: 3, status: '已发布', index: '异常', version: 'v1.5', date: '2026-11-23 18:45' },
  { name: '销售工具库', description: '销售话术、客户案例、产品对比与方案模板。', business: '运营服务', type: '产品知识', docs: '155', chunks: '8.2K', agents: 1, status: '待发布', index: '构建中', version: 'v1.1', date: '2026-11-21 09:30' },
  { name: '办公指南', description: '内部办公操作、申请流程和常见问题。', business: '企业管理', type: '流程规范', docs: '132', chunks: '6.4K', agents: 2, status: '已发布', index: '正常', version: 'v1.1', date: '2026-11-20 14:30' },
  { name: '物流运营库', description: '发货、配送、签收和物流异常说明。', business: '运营服务', type: '服务知识', docs: '195', chunks: '9.3K', agents: 2, status: '已发布', index: '正常', version: 'v2.1', date: '2026-11-19 08:40' },
  { name: '会员权益库', description: '会员等级、权益和积分使用政策。', business: '客户服务', type: '产品知识', docs: '84', chunks: '3.5K', agents: 1, status: '已发布', index: '正常', version: 'v1.0', date: '2026-11-18 10:20' },
  { name: '培训资料库', description: '内部培训、员工手册与学习资料。', business: '企业管理', type: '技术文档', docs: '114', chunks: '5.1K', agents: 1, status: '已发布', index: '正常', version: 'v1.2', date: '2026-11-17 11:00' },
  { name: '研发知识库', description: '工程规范、研发流程和技术实践。', business: '技术支持', type: '技术文档', docs: '427', chunks: '21.6K', agents: 2, status: '已发布', index: '正常', version: 'v2.2', date: '2026-11-16 09:15' },
];

const applications = [
  ['客服知识应用', '客服问答、产品使用、售后政策', '客服', '产品知识库', '售后知识库', 'AI 客服', '混合检索', '62.5K', '95.8%'],
  ['销售知识应用', '产品资料、销售话术、竞品信息', '销售', '产品知识库', '销售工具库', 'AI 销售', '向量检索', '28.7K', '92.1%'],
  ['内部制度应用', '公司制度、流程规范、办公指引', '办公', '制度规范库', '办公指南', 'AI 办公助手', '混合检索', '18.9K', '96.5%'],
  ['技术支持应用', '技术文档、FAQ、故障处理', '技术', '技术文档库', '研发知识库', 'AI 技术助手', '混合检索', '12.4K', '93.6%'],
  ['产品问答应用', '产品功能、配置说明、常见问题', '客服', '产品知识库', 'FAQ 知识库', 'AI 客服', '向量检索', '8.6K', '91.9%'],
  ['售后自助应用', '保修查询、维修网点', '客服', '售后知识库', '服务知识库', 'AI 客服', '混合检索', '6.3K', '93.4%'],
  ['客户回访应用', '订单回访、服务评价', '客服', '服务知识库', 'FAQ 知识库', 'AI 客服', '混合检索', '4.2K', '94.5%'],
  ['销售培训应用', '产品演示与方案演练', '销售', '销售工具库', '培训资料库', 'AI 销售', '向量检索', '3.6K', '92.4%'],
  ['办公流程应用', '审批流程与办公指南', '办公', '办公指南', '制度规范库', 'AI 办公助手', '混合检索', '3.5K', '95.1%'],
  ['研发助手应用', '工程实践与技术文档', '技术', '研发知识库', '技术文档库', 'AI 技术助手', '向量检索', '3.2K', '93.8%'],
  ['物流查询应用', '配送时效与异常处理', '其他', '物流运营库', '服务知识库', 'AI 客服', '混合检索', '2.8K', '92.6%'],
  ['会员权益应用', '权益查询和积分使用', '其他', '会员权益库', 'FAQ 知识库', 'AI 客服', '向量检索', '2.1K', '94.3%'],
];

const reviews = [
  ['产品退换政策（v2.0）', '更新了退换时限与流程说明', '产品知识库', '版本更新', '李明哲', '2026-11-25 14:32', '高'],
  ['售后维修流程说明', '新增维修服务范围与时效', '售后知识库', '文档导入', '王芳', '2026-11-25 11:06', '中'],
  ['常见问题 FAQ（补充）', '补充近期高频问题解答', 'FAQ 知识库', 'AI 生成', 'AI 助手', '2026-11-24 19:20', '中'],
  ['会员权益规则', '更新会员等级与权益内容', '会员权益库', '人工提交', '陈浩', '2026-11-24 16:18', '高'],
  ['物流配送时效说明', '调整部分地区的配送时效', '服务知识库', '版本更新', '刘伟', '2026-11-24 10:27', '中'],
  ['产品使用注意事项', '补充使用场景与禁用说明', '产品知识库', 'AI 生成', 'AI 助手', '2026-11-23 18:45', '低'],
];

const states = ['全部', '待审核', '审核中', '已通过', '已驳回', '待发布'];
const sources = ['文档导入', '人工提交', 'AI 生成', '版本更新', '用户反馈'];
const changes = ['↑ +12%', '↑ +14%', '↑ +26%', '↑ +0.8%', '↑ +1.4%', '↓ −18%'];

function Metrics({ values }: { values: [string, string][] }) {
  return <KnowledgeMetrics items={values.map(([label, value], i) => ({
    label,
    value: <>{value}<small className={'kp-change' + (changes[i].startsWith('↓') ? ' is-down' : '')}>{changes[i]}</small>
      <svg className={'kp-spark' + (changes[i].startsWith('↓') ? ' is-down' : '')} viewBox="0 0 80 26" aria-hidden>
        <path d={['M1 23 Q8 21 14 16 T29 18 T43 13 T57 11 T69 4 T79 6', 'M1 24 Q10 23 18 18 T32 13 T48 15 T65 8 T79 6'][i % 2]} stroke="currentColor" strokeWidth="1.6" fill="none" />
      </svg></>,
  }))} />;
}

function Filter({ label, values, value, onChange }: { label: string; values: string[]; value?: string; onChange: (value?: string) => void }) {
  return <Select allowClear aria-label={t(label)} placeholder={t(label)} value={value} onChange={onChange}
    options={values.map(item => ({ value: item, label: t(item) }))} />;
}

function ItemName({ name, detail, index = 0, symbol = <BookFilled /> }: { name: string; detail?: string; index?: number; symbol?: React.ReactNode }) {
  return <span className="kp-item"><span className={`kp-item-icon kp-color-${index % 3}`} aria-hidden>{symbol}</span>
    <span><strong>{name}</strong>{detail && <small>{detail}</small>}</span></span>;
}

function PreviewForm({ title, onClose }: { title: string; onClose: () => void }) {
  const [name, setName] = useState('');
  return <Modal title={t(title)} open onCancel={onClose} onOk={onClose} okText={t('完成演示')} okButtonProps={{ disabled: !name.trim() }}>
    <Input aria-label={t('名称')} placeholder={t('名称')} value={name} onChange={event => setName(event.target.value)} />
    <Input.TextArea className="kp-form-description" aria-label={t('描述')} placeholder={t('描述')} rows={4} />
  </Modal>;
}

function LibraryPreview({ onCreate, rows, onLibrary }: { onCreate?: () => void; rows: LibraryDetail[]; onLibrary?: (id: string) => void }) {
  const [view, setView] = useState('知识库列表');
  const [layout, setLayout] = useState('cards');
  const [query, setQuery] = useState('');
  const [business, setBusiness] = useState<string>();
  const [status, setStatus] = useState<string>();
  const [indexStatus, setIndexStatus] = useState<string>();
  const [page, setPage] = useState(1);
  const [form, setForm] = useState<string>();
  const filtered = rows.filter(row => row.name.includes(query.trim()) && (!business || business === row.business)
    && (!status || status === row.status) && (!indexStatus || indexStatus === row.index));
  return <div className="kd-stack">
    <div className="kp-toolbar">
      <div className="kd-subnav">{['文档中心', '知识库列表', '处理任务'].map(item =>
        <button type="button" key={item} onClick={() => setView(item)} aria-pressed={view === item}>{t(item)}</button>)}</div>
      <Button type="primary" onClick={view === '文档中心' ? () => setForm('导入文档') : onCreate}>＋ {t(view === '文档中心' ? '导入文档' : '创建知识库')}</Button>
    </div>
    {view === '知识库列表' ? <>
      <Metrics values={[[ '知识库总数', String(rows.length)],['已发布','9'],['待发布', String(rows.filter(row => row.status === '待发布').length)],['索引异常','1']]} />
      <div className="kp-toolbar kp-library-tools ui-filterbar">
        <h2>{t('知识库列表')}</h2>
        <SearchField allowClear  aria-label={t('搜索知识库')} placeholder={t('搜索知识库')} value={query} onChange={event => { setQuery(event.target.value); setPage(1); }} />
        <Filter label="所属业务" values={[...new Set(rows.map(row => row.business))]} value={business} onChange={value => { setBusiness(value); setPage(1); }} />
        <Filter label="发布状态" values={['已发布', '待发布']} value={status} onChange={value => { setStatus(value); setPage(1); }} />
        <Filter label="索引状态" values={['正常','构建中','异常']} value={indexStatus} onChange={value => { setIndexStatus(value); setPage(1); }} />
        <Segmented value={layout} onChange={setLayout} options={[{ value: 'cards', label: t('卡片'), icon: <AppstoreOutlined /> },{value: 'table',label:t('列表') }]} />
      </div>
      {layout === 'cards' ? <div className="kd-card-grid">{filtered.slice((page - 1) * 6, page * 6).map((row, i) =>
        <article className="kd-panel kp-library ui-card-surface" key={row.id}>
          <div className="kp-toolbar"><ItemName name={row.name} detail={row.description} index={i} />
            <StatusLabel status={row.index === '异常' ? 'error' : row.status === '待发布' ? 'staged' : 'published'}>{t(row.index === '异常' ? '索引异常' : row.status)}</StatusLabel></div>
          <div className="kp-library-tags"><Tag>{row.business}</Tag><Tag>{row.type}</Tag></div>
          <div className="kp-library-numbers">{[[ '文档数', row.docs ], ['分片数', row.chunks], ['关联 AI 员工', row.agents]].map(([label,value]) => <div key={label}><small>{t(String(label))}</small><strong>{value}</strong></div>)}</div>
          <div className="kp-meta"><span>{t('索引状态')} {t(row.index)}</span><span>{row.version}</span><span>{row.date}</span></div>
          <footer><Button type="link" onClick={() => onLibrary?.(row.id)}>{t('查看详情')} →</Button></footer>
        </article>)}</div>
        : <Table rowKey="id" dataSource={filtered} pagination={false} scroll={{x: 780}} columns={[
          { title: t('名称'), dataIndex: 'name', render: (value, row) => <Button type="link" onClick={() => onLibrary?.(row.id)}>{value}</Button> },
          { title: t('所属业务'), dataIndex: 'business' }, { title: t('文档数'), dataIndex: 'docs' }, { title: t('分片数'), dataIndex: 'chunks' },
          { title: t('发布状态'), dataIndex: 'status' }, { title: t('更新时间'), dataIndex: 'date' },
        ]} />}
      {layout === 'cards' && <Pagination className="kp-pagination" current={page} pageSize={6} total={filtered.length} showSizeChanger={false} onChange={setPage} />}
    </> : <section className="kd-panel">
      <header className="kp-toolbar"><h2>{t(view)}</h2></header>
      <Table rowKey={row => row[0]} dataSource={reviews} pagination={false} scroll={{x: 600}} columns={[
        { title: t(view === '处理任务' ? '处理任务' : '名称'), render: (_, row) => <ItemName name={row[0]} detail={row[1]} symbol={<FileTextOutlined />} /> },
        { title: t('知识库'), render: (_, row) => <Tag>{row[2]}</Tag> },
        { title: t('状态'), render: () => <StatusLabel status={view === '处理任务' ? 'completed' : 'published'}>{t(view === '处理任务' ? '已完成' : '已发布')}</StatusLabel> },
        { title: t('更新时间'), render: (_, row) => row[5] },
      ]} />
    </section>}
    {form && <PreviewForm title={form} onClose={() => setForm(undefined)} />}
  </div>;
}

function ApplicationPreview() {
  const [category, setCategory] = useState('全部应用');
  const [query, setQuery] = useState('');
  const [disabled, setDisabled] = useState(['技术支持应用']);
  const [action, setAction] = useState<string>();
  const rows = applications.filter(row => (category === '全部应用' || row[2] === category) && row[0].includes(query.trim()));
  return <div className="kd-stack">
    <div className="kp-toolbar kp-align-end"><Button type="primary" onClick={() => setAction('新建知识应用')}>＋ {t('新建知识应用')}</Button></div>
    <Metrics values={[[ '知识应用总数','12'],['关联 AI 员工','8'],['知识调用量','156.8K'],['检索成功率','96.2%'],['知识命中率','92.7%'],['平均检索耗时','2.8s']]} />
    <div className="kp-app-layout">
      <section className="kd-panel">
        <div className="kp-toolbar kp-app-filters ui-filterbar"><div className="kd-subnav ui-filter-options">{['全部应用','客服','销售','办公','技术','其他'].map(item =>
          <button key={item} type="button" aria-pressed={category === item} onClick={() => setCategory(item)}>{t(item)} ({item === '全部应用' ? applications.length : applications.filter(row => row[2] === item).length})</button>)}</div>
          <SearchField allowClear  aria-label={t('搜索知识应用名称')} placeholder={t('搜索知识应用名称')} onChange={event => setQuery(event.target.value)} /></div>
        <Table rowKey={row => row[0]} dataSource={rows} pagination={{ pageSize: 5 }} rowSelection={{}} scroll={{x: 830}} columns={[
          { title: t('知识应用名称'), render: (_, row, i) => <ItemName name={row[0]} detail={row[1]} index={i} symbol={<ThunderboltOutlined />} /> },
          { title: t('关联知识库'), render: (_, row) => <><Tag color="blue">{row[3]}</Tag><Tag color="geekblue">{row[4]}</Tag></> },
          { title: t('关联 AI 员工'), render: (_, row) => row[5] },
          { title: t('检索策略'), render: (_, row) => <Tag color="blue">{t(row[6])}</Tag> },
          { title: t('知识调用量'), render: (_, row) => row[7] }, { title: t('知识命中率'), render: (_, row) => row[8] },
          { title: t('状态'), render: (_, row) => <Switch aria-label={row[0]} checked={!disabled.includes(row[0])}
            onChange={checked => setDisabled(previous => checked ? previous.filter(name => name !== row[0]) : [...previous,row[0]])} /> },
          { title: t('操作'), render: (_, row) => <Button type="text" aria-label={t('操作')} onClick={() => setAction(row[0])}>•••</Button> },
        ]} />
      </section>
      <aside className="kd-stack"><KnowledgeTrend title="知识应用运行趋势" />
        <section className="kd-panel"><h2>{t('快捷操作')}</h2><div className="kp-quick">
          {['检索测试','检索策略配置','关联 AI 员工','应用效果分析'].map((item, index) => <Button key={item} type="text" onClick={() => setAction(item)}
            icon={[<SearchOutlined />,<SettingOutlined />,<AppstoreOutlined />,<BarChartOutlined />][index]}>{t(item)}</Button>)}
        </div></section>
      </aside>
    </div>
    {action && <PreviewForm title={action} onClose={() => setAction(undefined)} />}
  </div>;
}

function ReviewPreview() {
  const [selected, setSelected] = useState(0);
  const [query, setQuery] = useState('');
  const [status, setStatus] = useState('待审核');
  const [library, setLibrary] = useState<string>();
  const [source, setSource] = useState<string>();
  const [form, setForm] = useState<string>();
  const [decisions, setDecisions] = useState<Record<string, string>>({});
  const row = reviews[selected];
  const rows = reviews.filter(item => (status === '全部' || (decisions[item[0]] ?? '待审核') === status)
    && (!library || library === item[2]) && (!source || source === item[3]) && [item[0], item[4]].some(value => value.includes(query.trim())));
  return <div className="kd-stack">
    <div className="kp-toolbar kp-align-end"><Button icon={<SettingOutlined />} onClick={() => setForm('审核规则配置')}>{t('审核规则配置')}</Button>
      <Button type="primary" onClick={() => setForm('提交知识')}>＋ {t('提交知识')}</Button></div>
    <div className={row ? 'kp-review-layout has-preview' : 'kp-review-layout'}>
      <div className="kd-stack">
        <Metrics values={[[ '待审核','26'],['本周已通过','128'],['本周已驳回','8'],['平均审核时长','3.6h'],['待发布','14']]} />
        <div className="kd-review-grid">
          <aside className="kd-panel kd-review-filters"><h2>{t('审核筛选')}</h2>
            {states.map((item, i) => <button type="button" key={item} aria-pressed={status === item} onClick={() => setStatus(item)}>{t(item)} <span>{[168,26,8,128,8,14][i]}</span></button>)}
            <h3>{t('来源类型')}</h3>{sources.map(item => <Checkbox key={item} checked={source === item} onChange={event => setSource(event.target.checked ? item : undefined)}>{t(item)}</Checkbox>)}
          </aside>
          <section className="kd-panel">
            <div className="kp-toolbar kp-review-filters ui-filterbar">
              <SearchField allowClear  aria-label={t('搜索知识名称、提交人')} placeholder={t('搜索知识名称、提交人')} onChange={event => setQuery(event.target.value)} />
              <Filter label="所属知识库" values={[...new Set(reviews.map(item => item[2]))]} value={library} onChange={setLibrary} />
              <Filter label="来源类型" values={sources} value={source} onChange={setSource} />
            </div>
            <Table rowKey={item => item[0]} dataSource={rows} pagination={{pageSize:6}} rowSelection={{}} scroll={{x:565}}
              rowClassName={item => row === item ? 'kd-review-selected' : ''}
              onRow={item => ({ onClick: () => setSelected(reviews.indexOf(item)) })}
              columns={[
                { title:t('知识名称'), render:(_,item,i) => <button type="button" className="kp-row-button" onClick={() => setSelected(reviews.indexOf(item))}><ItemName name={item[0]} detail={item[1]} index={i} symbol={<FileTextOutlined />} /></button> },
                { title:t('知识库'), render:(_,item) => <Tag color="blue">{item[2]}</Tag> }, { title:t('来源'), render:(_,item) => item[3] },
                { title:t('提交人'), render:(_,item) => item[4] }, { title:t('提交时间'), render:(_,item) => item[5] },
                { title:t('优先级'), render:(_,item) => <Tag color={item[6] === '高' ? 'red' : item[6] === '中' ? 'orange' : 'blue'}>{item[6]}</Tag> },
              ]} />
          </section>
        </div>
      </div>
      {row && <aside className="kd-panel kp-review-detail">
        <header className="kp-toolbar"><h2>{t('知识审核详情')}</h2><Button type="text" aria-label={t('关闭')} onClick={() => setSelected(-1)}>×</Button></header>
        <ItemName name={row[0]} detail={row[2] + ' · ' + row[3]} symbol={<FileTextOutlined />} />
        <p className="kd-muted">{row[4]} · {row[5]}</p>
        <Tabs items={[
          { key:'content',label:t('内容预览'),children:<div className="kp-document"><h3>{row[0]}</h3><p>{row[1]}。</p><ul><li>自购买之日起 <mark>15 天内</mark>，可申请无理由退货。</li><li>订单已开具发票的，需先完成发票作废。</li><li>虚拟商品不支持退换。</li></ul></div> },
          { key:'diff',label:t('版本对比'),children:<div className="kp-document"><del>7 天内可退货</del><p><ins>15 天内可退货</ins></p></div> },
          { key:'quality',label:t('质量检查'),children:<Tag color="green">96 / 100</Tag> },
          { key:'history',label:t('审核记录'),children:<p>{row[5]} · {t(decisions[row[0]] ?? '待审核')}</p> },
        ]} />
        <div className="kp-document"><div className="kp-toolbar"><strong>{t('质量检查结果')}</strong><Tag color="green">✓ 96 / 100</Tag></div>
          <div className="kp-checks">{['内容完整性','格式规范','重复性','敏感信息','一致性','可检索性'].map(item => <span key={item}><CheckCircleOutlined /> {t(item)}</span>)}</div></div>
        <footer className="kp-toolbar">{[['驳回','已驳回'],['退回修改','审核中'],['通过审核并发布','已通过']].map(([label,next], i) =>
          <Button key={label} type={i === 2 ? 'primary' : 'default'} onClick={() => { setDecisions(previous => ({...previous,[row[0]]:next})); setSelected(-1); }}>{t(label)}</Button>)}</footer>
      </aside>}
    </div>
    {form && <PreviewForm title={form} onClose={() => setForm(undefined)} />}
  </div>;
}

const analytics = [
  { title:'知识库使用排行', names:libraries.slice(0,5).map(row => row.name), values:['62.5K','28.7K','18.9K','12.4K','8.6K'], rates:['97.1%','95.6%','94.3%','92.8%','91.2%'] },
  { title:'AI 员工知识使用分析', names:['AI 客服','AI 销售','AI 办公助手','AI 技术助手'],values:['62.5K','28.7K','18.9K','12.4K'],rates:['96.2%','93.5%','97.1%','95.8%'] },
  { title:'知识质量分析', names:['需优化知识','长期未更新','存在冲突','低使用知识'],values:['24','56','8','73'],rates:[] },
];
const gaps = ['退换政策相关问题','产品兼容性问题','物流异常处理','售后维修政策','会员权益说明'];
function AnalyticsPreview() {
  const [range, setRange] = useState('近 30 天');
  return <div className="kd-stack">
    <div className="kp-toolbar kp-align-end"><Select aria-label={t('时间范围')} value={range} onChange={setRange} options={['近 7 天','近 30 天','近 90 天'].map(value => ({value,label:t(value)}))} />
      <DatePicker.RangePicker key={range} defaultValue={[dayjs('2026-11-25').subtract(range === '近 7 天' ? 6 : range === '近 90 天' ? 89 : 29, 'day'), dayjs('2026-11-25')]} /></div>
    <Metrics values={[[ '文档总数','1,286'],['有效知识量','1,152'],['知识调用量','156.8K'],['检索成功率','96.2%'],['知识命中率','92.7%'],['未命中问题','126']]} />
    <div className="kd-analytics-grid">
      <KnowledgeTrend title="知识调用趋势" />
      <section className="kd-panel"><h2>{t('知识覆盖率')}</h2><div className="kp-coverage"><div className="kd-donut"><strong>94.1%</strong></div><ul className="kd-data-list">
        {['已覆盖','部分覆盖','未覆盖'].map((item,i) => <li key={item}><span>{t(item)}</span><strong>{['94.1%','4.2%','1.7%'][i]}</strong></li>)}</ul></div></section>
      <section className="kd-panel"><h2>{t('知识缺口分析')}</h2><ul className="kd-data-list kd-bars">
        {gaps.map((item,i) => <li key={item}><span>{t(item)}</span><i aria-hidden style={{width:[90,75,60,44,30][i]+'%'}} /><strong>{[42,35,28,21,15][i]}</strong></li>)}</ul></section>
    </div>
    <div className="kd-analytics-grid kd-analytics-bottom">{analytics.map(panel => <section key={panel.title} className="kd-panel">
      <h2>{t(panel.title)}</h2><ul className="kd-data-list kp-ranking">{panel.names.map((item,i) => <li key={item}><span><b>{i+1}</b> {t(item)}</span><strong>{panel.values[i]}</strong><span>{panel.rates[i]}</span></li>)}</ul>
    </section>)}</div>
  </div>;
}

export function KnowledgePreview({ section, onCreate, created, libraryId, importing, imported, onImported, onLibrary, onBack }: {
  section: KnowledgeSection; onCreate?: () => void; created: KnowledgeDraft[];
  libraryId?: string; importing?: boolean; imported?: ImportFile[]; onImported: (id: string, files: ImportFile[]) => void;
  onLibrary?: (id: string, importing?: boolean) => void; onBack: () => void;
}) {
  const rows: LibraryDetail[] = [
    ...created.map((draft, index) => ({ ...draft, id: 'demo-' + (created.length - index), docs: '0', chunks: '0', agents: 0, status: '待发布', index: '正常', version: '—', date: '—' })),
    ...libraries.map((row, index) => ({ ...row, id: 'sample-' + (index + 1) })),
  ];
  if (libraryId) {
    const library = rows.find(row => row.id === libraryId);
    if (importing && library) return <KnowledgeImportPage key={libraryId} library={library}
      onBack={() => onLibrary?.(libraryId)} onComplete={files => onImported(libraryId, files)} />;
    return <KnowledgeLibraryDetail key={libraryId} library={library} imported={imported}
      onImport={() => onLibrary?.(libraryId, true)} onBack={onBack} />;
  }
  switch (section) {
    case 'applications': return <ApplicationPreview />;
    case 'review': return <ReviewPreview />;
    case 'analytics': return <AnalyticsPreview />;
    default: return <LibraryPreview onCreate={onCreate} rows={rows} onLibrary={onLibrary} />;
  }
}

export const knowledgeHeroIcons = { manage: <BookFilled />, applications: <BookFilled />, review: <AuditOutlined />, analytics: <BarChartOutlined /> };
