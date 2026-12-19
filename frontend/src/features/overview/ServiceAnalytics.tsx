import { useState } from 'react';
import { Card, Col, Row, Segmented, Space, Statistic, Table, Typography } from 'antd';
import { t } from '../../i18n';
import { Alert, useResource } from '../../shared/components/ui';

interface Series { label: string; n: number; version?: number; transfers?: number; seconds?: number; failed?: number }
interface Report {
  total: number; transfers: number; reviewed: number; resolved: number; autonomous: number;
  rating: number | null; rated: number; tickets?: number; completed?: number; overdue?: number;
  first_contact: number; wait_seconds: number | null; cost?: number | null; resolution_seconds?: number | null;
  tokens?: number | null; employees?: Series[] | null; applications?: Series[] | null; channels: Series[] | null;
}
function percent(value?: number, total?: number) {
  return total && value != null ? (100 * value / total).toFixed(1) + '%' : '—';
}

export default function ServiceAnalytics() {
  const [days, setDays] = useState(7);
  const report = useResource<Report>(`/conversations/analytics?days=${days}`, 60000);
  const r = report.error ? null : report.data;
  const metrics = [
    [t('全部会话'), r?.total], [t('转人工率'), percent(r?.transfers, r?.total)],
    [t('解决率'), percent(r?.resolved, r?.reviewed)], [t('AI 独立解决率'), percent(r?.autonomous, r?.reviewed)],
    [t('已登记结果'), r?.reviewed], [t('客户评分'), r?.rating], [t('评分数量'), r?.rated],
    ...(r && 'tokens' in r ? [[t('已记录 Token'), r.tokens] as const] : []),
    ...(r && 'tickets' in r ? [
      [t('服务工单'), r.tickets], [t('已解决工单'), r.completed],
      [t('已超时'), r.overdue], [t('工单平均处理（秒）'), r.resolution_seconds],
    ] as const : []),
    [t('转人工'), r?.transfers],
    [t('首接解决率（未重开且未转接）'), percent(r?.first_contact, r?.reviewed)],
    [t('平均接管等待（秒）'), r?.wait_seconds],
    ...(r && 'cost' in r ? [[t('已计价模型费用'), r.cost] as const] : []),
  ] as const;
  const count = { title: t('会话量'), dataIndex: 'n' };
  const sections = [
    { title: t('渠道'), rows:r?.channels, columns:[count] },
    { title: t('服务应用'), rows:r?.applications, columns:[{title:t('版本'),dataIndex:'version'},count,{title:t('转人工'),dataIndex:'transfers'}] },
    { title: t('AI 员工'), rows:r?.employees, columns:[{title:t('运行次数'),dataIndex:'n'}, {title:t('失败'),dataIndex:'failed'}, {title:t('平均耗时（秒）'),dataIndex:'seconds'}] },
  ].filter(section => section.rows !== undefined);
  return <Space orientation="vertical" size="middle" style={{width:'100%'}}>
    <Card title={t('数据分析')} extra={<Segmented value={days} onChange={setDays}
      options={[7,30,90].map(value => ({value,label:t('近 {{count}} 天',{count:value})}))}/>}>
      <Alert error={report.error}/>
      <Typography.Paragraph type="secondary">{t('按期间内新建会话统计，解决率仅计算已登记结果，未评分不计入均分。')}</Typography.Paragraph>
      <Row gutter={[16,20]}>{metrics.map(([title,value]) =>
        <Col xs={12} md={8} xl={6} key={title}><Statistic title={title} value={value ?? '—'} /></Col>)}</Row>
    </Card>
    <Row gutter={[16,16]}>{sections.map(({title,rows,columns},i) =>
      <Col xs={24} xl={i===0 ? 6 : 9} key={title}>
        <Card title={title}><Table size="small" loading={report.loading}
          dataSource={(rows ?? []).map((row,key)=>({...row,key}))} pagination={{pageSize:8,hideOnSinglePage:true}}
          scroll={{x:true}} columns={[{title,dataIndex:'label'},...columns]}/></Card>
      </Col>)}</Row>
  </Space>;
}
