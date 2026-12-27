import { useEffect, useRef, useState } from 'react';
import { BarChartOutlined, CheckCircleOutlined, ClockCircleOutlined, DatabaseOutlined, ProfileOutlined, StarOutlined, WarningOutlined } from '@ant-design/icons';
import { Button, Modal, Segmented } from 'antd';
import './employee-team-analytics.css';

export const analysisRanges = [
  { value:'7', label:'近 7 天 · 2026-11-24 ～ 2026-11-30' },
  { value:'30', label:'近 30 天 · 2026-11-01 ～ 2026-11-30' },
  { value:'90', label:'近 90 天 · 2026-09-02 ～ 2026-11-30' },
];
const colors = ['#0668ff','#21c6ed','#32d4b1','#ffbc56','#b78beb'];
const names = ['智能客服专员','售后服务专员','投诉处理专员','服务质检专员','AI 客服主管'];
const weights = [65.2,20.1,8.7,4.2,1.8];
const totals = [8378,2586,1122,544,216];
const rates = [98.8,98.4,97.9,98.5,99.1];
const durations = [2.6,3.2,3.6,4.1,2.1];
const loads = [83,71,49,34,18];
const costs = [186.2,56.3,28.9,12.8,2.2];
const taskTypes = ['客户咨询解答','订单查询与跟踪','售后服务处理','投诉受理与分析','客户关系维护'];
const typeCounts = [7297,2429,1605,1002,513];
const exceptions = ['知识不足','流程执行失败','外部系统异常','意图识别偏差','其他'];
const exceptionCounts = [58,36,33,28,25];
const costTypes = ['模型调用费用','工具调用费用','知识库检索费用','其他费用'];
const costTotals = [179.8,53.6,34.6,18.4];
const performance = [
  ['咨询解决率','98.7%','↑ +1.3%'],['首次响应时长','0.9s','↓ −14.3%'],['一次解决率','95.6%','↑ +2.1%'],
  ['客户满意度','4.8 / 5.0','↑ +0.3'],['投诉转化率','0.9%','↓ −0.5%'],
];
const taskSeries = [
  [1320,1680,1490,1930,2160,1880,2386],
  [1290,1670,1465,1920,2130,1865,2326],
];
const metricSeries = [
  {label:'成功率',values:[96.9,97.4,97.1,97.7,98.1,98,98.6],min:95,max:100,unit:'%'},
  {label:'异常率',values:[3.1,2.6,2.9,2.3,1.9,2,1.4],min:0,max:4,unit:'%'},
  {label:'平均耗时',values:[3.4,3.2,3.5,3.1,3,2.9,2.8],min:0,max:4,unit:'s'},
  {label:'执行成本',values:[38,42,37,44,49,34,42.4],min:0,max:60,unit:' 元'},
];
const dates = {
  '7':['11-24','11-25','11-26','11-27','11-28','11-29','11-30'],
  '30':['11-01','11-05','11-10','11-15','11-20','11-25','11-30'],
  '90':['09-02','09-17','10-02','10-17','11-01','11-16','11-30'],
};
const format = (value: number) => value.toLocaleString('en-US');
const money = (value: number) => '¥' + value.toFixed(2);

function LinePlot({ values, labels, min, max, unit, legend }: {
  values: number[][]; labels: string[]; min: number; max: number; unit: string; legend: string[];
}) {
  const canvas = useRef<HTMLCanvasElement>(null);
  const [point, setPoint] = useState<number>();
  useEffect(() => {
    const element = canvas.current;
    if (!element) return;
    const draw = () => {
      const width = element.clientWidth;
      const height = element.clientHeight;
      const scale = window.devicePixelRatio || 1;
      element.width = width * scale;
      element.height = height * scale;
      const ctx = element.getContext('2d');
      if (!ctx || width < 70) return;
      ctx.scale(scale,scale);
      const left = 49, right = width-19, top = 16, bottom = height-24;
      const x = (i:number) => left + (right-left) * i / (labels.length-1);
      const y = (v:number) => bottom - (bottom-top) * (v-min) / (max-min);
      ctx.font = '11px system-ui';
      ctx.fillStyle = '#3a4b72';
      ctx.strokeStyle = '#e8eef9';
      for (let i=0;i<=5;i++) {
        const value = min+(max-min)*i/5;
        ctx.beginPath();ctx.moveTo(left,y(value));ctx.lineTo(right,y(value));ctx.stroke();
        ctx.fillText(format(Number(value.toFixed(1)))+unit,2,y(value)+4);
      }
      labels.forEach((label,i) => ctx.fillText(label,x(i)-14,height-5));
      values.forEach((series,index) => {
        const color = index === 0 ? '#0969ff' : '#8b41fa';
        const path = () => { ctx.beginPath();series.forEach((v,i) => {if(i===0) ctx.moveTo(x(i),y(v)); else ctx.lineTo(x(i),y(v));}); };
        path();
        ctx.lineTo(right,bottom);ctx.lineTo(left,bottom);ctx.closePath();
        const gradient = ctx.createLinearGradient(0,top,0,bottom);
        gradient.addColorStop(0,color+'55');gradient.addColorStop(1,color+'08');
        ctx.fillStyle=gradient;ctx.fill();
        path();ctx.strokeStyle=color;ctx.lineWidth=2;ctx.stroke();
        series.forEach((v,i) => {ctx.beginPath();ctx.arc(x(i),y(v),point===i?4:2.5,0,Math.PI*2);ctx.fillStyle='#fff';ctx.fill();ctx.stroke();});
      });
    };
    draw();
    const observer = new ResizeObserver(draw);
    observer.observe(element);
    return () => observer.disconnect();
  },[values,labels,min,max,unit,point]);
  return <div className="eta-plot">
    <canvas ref={canvas} role="img" aria-label={legend.join('、') + '趋势'} onPointerLeave={() => setPoint(undefined)} onPointerMove={event => {
      const bounds=event.currentTarget.getBoundingClientRect();
      const ratio=(event.clientX-bounds.left-49)/Math.max(1,bounds.width-68);
      setPoint(Math.min(labels.length-1,Math.max(0,Math.round(ratio*(labels.length-1)))));
    }}/>
    {point !== undefined && <div className="eta-tooltip"><strong>{labels[point]}</strong>{values.map((series,i) => <span key={legend[i]}>{legend[i]} {format(series[point])}{unit}</span>)}</div>}
  </div>;
}

function Donut({ values, labels, total, title, showCounts }: { values:number[];labels:string[];total:number;title:string;showCounts?:boolean }) {
  const sum=values.reduce((a,b)=>a+b,0);
  let end=0;
  const gradient=values.map((value,i)=>{
    const start=end;
    end+=sum ? value/sum*100 : 0;
    return colors[i%colors.length]+' '+start+'% '+end+'%';
  }).join(',');
  return <div className="eta-donut-layout">
    <div className="eta-donut" style={{background:sum ? 'conic-gradient('+gradient+')' : '#e5ebf8'}}><div><strong>{format(total)}</strong><small>{title}</small></div></div>
    <ul>{values.map((value,i)=><li key={labels[i]}><i style={{background:colors[i%colors.length]}}/><span>{labels[i]}</span><b>{sum ? (value/sum*100).toFixed(1) : '0.0'}%{showCounts && ' ('+value+')'}</b></li>)}</ul>
  </div>;
}

export function EmployeeTeamAnalytics({ range, service, members }: {range:string;service:boolean;members:string[]}) {
  const [metric,setMetric]=useState('成功率');
  const [details,setDetails]=useState(false);
  const day=range==='90'?90:range==='30'?30:7;
  const factor=day===7?1:day===30?4:12;
  const teamFactor=service?1:members.length/8;
  const count=(value:number)=>Math.round(value*factor*teamFactor);
  const amount=(value:number)=>value*factor*teamFactor;
  const labels=dates[range as keyof typeof dates] ?? dates['7'];
  const active=metricSeries.find(item=>item.label===metric) ?? metricSeries[0];
  const metricScale=metric==='执行成本'?factor*teamFactor:1;
  const hasData=service || members.length>0;
  const kpis=[
    ['任务总量',format(count(12846)),'↑ +12.5%',ProfileOutlined,'#1476ff'],
    ['成功率',hasData?'98.6%':'—','↑ +1.2%',CheckCircleOutlined,'#0fbf9c'],
    ['异常率',hasData?'1.4%':'—','↓ −0.8%',WarningOutlined,'#f14860'],
    ['平均处理时长',hasData?'2.8s':'—','↓ −8.4%',ClockCircleOutlined,'#7052ff'],
    ['执行成本',money(amount(286.4)),'↓ −5.2%',DatabaseOutlined,'#176cff'],
    ['业务满意度',hasData?'4.8 / 5.0':'—','↑ +0.3',StarOutlined,'#e9910a'],
  ] as const;
  const employees=service?names:members;
  const work=[...employees].map((name,i)=>({name,tasks:service?count(totals[i]):Math.floor(count(12846)/employees.length)+(i<count(12846)%employees.length?1:0),index:i}));
  return <div className="eta">
    <div className="eta-kpis">{kpis.map(([label,value,delta,Icon,color])=><article className="etd-panel" key={label}><span className="eta-kpi-icon" style={{color,background:color+'19'}}><Icon/></span><div>{label}<strong>{value}</strong></div>{hasData && <small>{delta}</small>}</article>)}</div>
    <div className="eta-grid">
      <article className="etd-panel eta-tasks"><div className="etd-heading"><h2>任务趋势</h2><small className="eta-legend">● 全部任务 <span>● 成功任务</span></small></div><LinePlot values={taskSeries.map(series=>series.map(count))} labels={labels} min={0} max={Math.max(2500*factor,1)} unit="" legend={['全部任务','成功任务']}/></article>
      <article className="etd-panel eta-load"><h2>员工负载分布</h2>{work.length?<Donut values={service?weights:work.map(row=>row.tasks)} labels={employees} total={count(12846)} title="总任务"/>:<p>暂无员工负载数据</p>}</article>
      <article className="etd-panel eta-performance"><div className="etd-heading"><h2>业务绩效</h2><Button type="link" size="small" onClick={()=>setDetails(true)}>查看详情 ›</Button></div><div>{performance.map(([name,value,delta])=><div key={name}><BarChartOutlined/><span>{name}</span><strong>{hasData?value:'—'}</strong><small>{hasData?delta:''}</small></div>)}</div></article>
      <article className="etd-panel eta-key"><div className="etd-heading"><h2>关键指标趋势</h2><Segmented size="small" value={metric} options={metricSeries.map(item=>item.label)} onChange={setMetric}/></div><LinePlot values={[active.values.map(value=>Number((value*metricScale).toFixed(2)))]} labels={labels} min={active.min*metricScale} max={Math.max(active.max*metricScale,1)} unit={active.unit} legend={[metric]}/></article>
      <article className="etd-panel eta-employees"><h2>员工任务执行情况</h2><div className="etd-table-wrap"><table><thead><tr>{['AI 员工','任务量','成功率','平均耗时','成本（¥）','负载率'].map(label=><th key={label}>{label}</th>)}</tr></thead><tbody>{work.map(({name,tasks,index})=><tr key={name}><td><img src="/assets/skills/skill-guide-robot.png" alt=""/>{name}</td><td>{format(tasks)}</td><td><span className="et-status">{rates[index%5]}%</span></td><td>{durations[index%5]}s</td><td>{amount(service?costs[index]:286.4/work.length).toFixed(2)}</td><td><span className="eta-bar"><i style={{width:loads[index%5]+'%'}}/></span> {loads[index%5]}%</td></tr>)}</tbody></table>{!work.length && <p>暂无员工任务记录</p>}</div></article>
      <article className="etd-panel eta-types"><h2>任务类型分布</h2><ul>{taskTypes.map((label,i)=><li key={label}><span>{label}</span><span className="eta-bar"><i style={{width:typeCounts[i]/12846*100+'%'}}/></span><b>{hasData?(typeCounts[i]/12846*100).toFixed(1)+'%':'—'}</b><span>({format(count(typeCounts[i]))})</span></li>)}</ul></article>
      <article className="etd-panel eta-errors"><h2>异常任务分析</h2><Donut values={exceptionCounts.map(count)} labels={exceptions} total={count(180)} title="异常任务" showCounts/></article>
      <article className="etd-panel eta-cost"><h2>成本分析</h2><div><div><strong>{money(amount(286.4))}</strong><p>总执行成本 {hasData&&<small>↓ −5.2%</small>}</p></div><ul>{costTypes.map((label,i)=><li key={label}><i style={{background:colors[i]}}/>{label}<b>{hasData?(costTotals[i]/286.4*100).toFixed(1)+'%':'—'}</b>{money(amount(costTotals[i]))}</li>)}</ul></div><div className="eta-cost-bar">{costTotals.map((value,i)=><span key={i} style={{width:value/286.4*100+'%',background:hasData?colors[i]:'#e5ebf8'}}/>)}</div></article>
    </div>
    <Modal title="业务绩效详情" open={details} onCancel={()=>setDetails(false)} footer={null}><p>{analysisRanges.find(item=>item.value===range)?.label}</p><dl className="eta-performance-detail">{performance.map(([label,value,delta])=><div key={label}><dt>{label}</dt><dd>{hasData?value:'—'} {hasData&&<small>{delta}</small>}</dd></div>)}</dl></Modal>
  </div>;
}
