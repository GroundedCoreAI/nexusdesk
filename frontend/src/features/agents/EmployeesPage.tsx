import { useState } from 'react';
import { AlertOutlined, ApartmentOutlined, AppstoreOutlined, ArrowLeftOutlined, BarChartOutlined, CheckCircleOutlined, CodeOutlined, CustomerServiceOutlined, DatabaseOutlined, ExperimentOutlined, HistoryOutlined, PlusOutlined, ProfileOutlined, RobotOutlined, SafetyCertificateOutlined, SearchOutlined, TeamOutlined, UnorderedListOutlined, UserOutlined } from '@ant-design/icons';
import { Button, Empty, Input, Pagination, Segmented, Select, Steps, Table, Tabs, Tag, Tooltip } from 'antd';
import './employees.css';

const icons = [CustomerServiceOutlined,ProfileOutlined,CodeOutlined,AppstoreOutlined,BarChartOutlined,RobotOutlined];
const tones = ['#0564ff','#029a62','#7835e6','#0969ff','#04a1bc','#0969ff'];
const scopes = ['客户咨询','订单查询','产品介绍','售后支持','常见问题解答'];
const agents = ['标准客服 Agent','财务审核 Agent','研发 Agent','售后服务 Agent','数据分析 Agent','System Agent'];
const departments = ['客户服务部','财务部','研发部','运营部','平台管理'];
const teams = ['智能客服团队','财务运营团队','研发协作团队','经营分析团队','系统运维团队'];
const businesses = ['AI 客服','AI 财务','AI 研发','数据分析','通用'];
type Employee = { id:number; name:string; code:string; role:string; dept:string; team:string; business:string; owner:string; agent:string; version:string; tasks:number; rate:string; status:string; type:string; bio:string; duties:string; scope:string[]; permissions:string[]; icon:number; avatar?:string };
const defaultBio = '负责客户咨询、订单查询、产品介绍及常见售后问题处理，为客户提供高效、准确、友好的服务体验。';
const names = ['AI 客服专员 Emma','AI 财务审核员','AI 研发工程师','AI 售后专员','AI 数据分析师','NexusDesk 系统助手'];
const seed: Employee[] = Array.from({length:32},(_,i)=>{
  const k=i%6, group=[0,1,2,0,3,4][k];
  return {id:i+1,name:names[k]+(i<6?'':' '+(i+1)),code:'EMP-'+String(i+1).padStart(3,'0'),role:['智能客服专员','财务审核员','研发工程师','售后专员','数据分析师','系统助手'][k],
    dept:departments[group],team:teams[group],business:businesses[group],owner:'李娜',agent:agents[k],version:['v2.3.0','v1.2.0','v1.5.0','v2.1.0','v1.3.0','v1.0.0'][k],
    tasks:[286,128,36,192,48,86][k],rate:['98.6%','99.2%','96.8%','98.2%','97.5%','99.8%'][k],status:i>=28?'已停用':i>=26?'运行异常':i<6?(i%2===0?'工作中':'空闲'):i<=18?'工作中':'空闲',
    type:'业务型 AI 员工',bio:group===0?defaultBio:'负责'+businesses[group]+'相关的任务处理与协作。',duties:group===0?'解答客户咨询\n查询订单与物流\n处理售后问题\n记录典型服务案例':'执行岗位任务\n记录工作结果',scope:group===0?scopes:[businesses[group]],permissions:['使用已绑定能力','读取工作空间'],icon:k};
});
const options = (values:string[])=>values.map(value=>({label:value,value}));
const stateColor: Record<string,string> = {'工作中':'blue','空闲':'green','运行异常':'orange','已停用':'default','草稿':'default'};
function Avatar({employee}:{employee:Pick<Employee,'icon'|'avatar'>}) {
  const Icon=icons[employee.icon];
  return <span className="emp-avatar" style={{color:tones[employee.icon],background:tones[employee.icon]+'16'}}>{employee.avatar?<img src={employee.avatar} alt=""/>:<Icon/>}</span>;
}
function Status({employee}:{employee:Employee}) {
  return <span className="emp-status">{!['草稿','已停用'].includes(employee.status)&&<Tag color="green">● 已启用</Tag>}<Tag color={stateColor[employee.status]}>{employee.status}</Tag></span>;
}

export function EmployeesPage({route,navigate}:{route:string;navigate:(path:string)=>void}) {
  const [employees,setEmployees]=useState(seed);
  const [query,setQuery]=useState('');
  const [filters,setFilters]=useState<Record<string,string|undefined>>({});
  const [view,setView]=useState('cards');
  const [page,setPage]=useState(1);
  const [size,setSize]=useState(6);
  const [testId,setTestId]=useState(1);
  const [editing,setEditing]=useState<Employee>();
  const destination=route.split('/')[2];
  const open=(id:number)=>navigate('/employees/'+id);
  const back=()=>{setEditing(undefined);navigate('/employees');};
  const test=(id:number)=>{setTestId(id);navigate('/employees/test');};
  const save=(value:Employee)=>{setEmployees(current=>current.some(row=>row.id===value.id)?current.map(row=>row.id===value.id?value:row):[value,...current]);setEditing(undefined);open(value.id);};

  if (destination==='create') return <EmployeeWizard initial={editing} nextId={Math.max(...employees.map(item=>item.id))+1} back={back} save={save}/>;
  if (destination==='test') return <EmployeeTest employees={employees} initial={testId} back={back}/>;
  if(destination){
    const employee=employees.find(row=>String(row.id)===destination);
    return employee ? <EmployeeDetail key={employee.id} employee={employee} back={back} edit={()=>{setEditing(employee);navigate('/employees/create');}} test={()=>test(employee.id)}/> : <Empty description="员工不存在"><Button onClick={back}>返回 AI 员工管理</Button></Empty>;
  }
  const selectFilter=(key:string,value?:string)=>{setFilters(current=>({...current,[key]:value}));setPage(1);};
  const filtered=employees.filter(row=>[row.name,row.code].some(value=>value.toLowerCase().includes(query.trim().toLowerCase())) &&
    Object.entries(filters).every(([key,value])=>!value||(key==='status'&&value==='已启用'?!['草稿','已停用'].includes(row.status):row[key as keyof Employee]===value)));
  const visible=filtered.slice((page-1)*size,page*size);
  const stats=[
    ['员工总数',employees.length,TeamOutlined,'#0769ff',undefined],
    ['已启用',employees.filter(row=>!['草稿','已停用'].includes(row.status)).length,CheckCircleOutlined,'#009e84','已启用'],
    ['工作中',employees.filter(row=>row.status==='工作中').length,BarChartOutlined,'#7939ea','工作中'],
    ['运行异常',employees.filter(row=>row.status==='运行异常').length,AlertOutlined,'#ff791a','运行异常'],
  ] as const;
  return <section className="emp">
    <header className="emp-title"><RobotOutlined/><div><h1>AI 员工管理</h1><p>统一管理企业 AI 员工、岗位职责与工作能力。</p></div><Button onClick={()=>test(testId)} icon={<ExperimentOutlined/>}>测试工作台</Button><Button type="primary" icon={<PlusOutlined/>} onClick={()=>{setEditing(undefined);navigate('/employees/create');}}>创建 AI 员工</Button></header>
    <div className="emp-stats">{stats.map(([label,count,Icon,color,value])=><button key={label} type="button" className="emp-panel" onClick={()=>selectFilter('status',value)}><span className="emp-avatar" style={{color,background:color+'16'}}><Icon/></span><span>{label}<strong>{count}</strong></span><span>›</span></button>)}</div>
    <div className="emp-toolbar emp-panel"><Input aria-label="搜索员工" prefix={<SearchOutlined/>} allowClear placeholder="搜索员工名称或编号" value={query} onChange={event=>{setQuery(event.target.value);setPage(1);}}/>
      {[['dept','全部部门',departments],['team','全部团队',teams],['business','全部业务',businesses],['status','全部状态',['已启用','工作中','空闲','运行异常','已停用','草稿']]].map(([key,label,values])=><Select key={String(key)} aria-label={String(label)} allowClear placeholder={label} options={options(values as string[])} value={filters[String(key)]} onChange={value=>selectFilter(String(key),value)}/>)}
      <Segmented aria-label="视图" value={view} onChange={setView} options={[{value:'cards',icon:<AppstoreOutlined aria-label="卡片"/>},{value:'list',icon:<UnorderedListOutlined aria-label="列表"/>}]}/>
    </div>
    {!visible.length?<Empty description="没有匹配的 AI 员工"/>:view==='cards'?<div className="emp-cards">{visible.map(employee=><article className="emp-panel emp-card" key={employee.id}>
      <div className="emp-card-body">
        <Avatar employee={employee}/>
        <div className="emp-card-info">
          <h2><Tooltip title={employee.name} trigger={['hover', 'focus']}><span className="emp-card-name" tabIndex={0}>{employee.name}</span></Tooltip></h2>
          <div className="emp-card-identity"><small>{employee.code}</small><Status employee={employee}/></div>
          <p><ApartmentOutlined/><span>{employee.dept} <span className="emp-card-divider">|</span> {employee.team}</span></p>
          <p><AppstoreOutlined/><span className="emp-card-agent">{employee.agent}</span><Tag color="blue">{employee.version}</Tag><small>已发布</small></p>
        </div>
      </div>
      <div className="emp-card-metrics"><div>今日执行次数<strong>{employee.tasks}</strong></div><div>执行成功率<strong>{employee.rate}</strong></div><Button type="link" onClick={()=>open(employee.id)}>查看详情 ›</Button></div>
    </article>)}</div>:<Table rowKey="id" dataSource={visible} pagination={false} columns={[{title:'员工名称',dataIndex:'name',render:(name,row)=><Button type="link" onClick={()=>open(row.id)}>{name}</Button>},{title:'编号',dataIndex:'code'},{title:'部门',dataIndex:'dept'},{title:'团队',dataIndex:'team'},{title:'状态',render:(_,row)=><Status employee={row}/>},{title:'执行成功率',dataIndex:'rate'}]} scroll={{x:750}}/>}
    <footer className="emp-pagination"><span>共 {filtered.length} 条</span><Pagination current={page} pageSize={size} total={filtered.length} showSizeChanger pageSizeOptions={[6,10,20]} onChange={(next,nextSize)=>{setSize(nextSize);setPage(nextSize===size?next:1);}}/></footer>
  </section>;
}

const detailTabs=['员工概览','组织与团队','能力绑定','资源与权限','记忆与空间','工作记录','运行分析'];
const tabIcons=[UserOutlined,TeamOutlined,ApartmentOutlined,SafetyCertificateOutlined,DatabaseOutlined,HistoryOutlined,BarChartOutlined];
function EmployeeDetail({employee:e,back,edit,test}:{employee:Employee;back:()=>void;edit:()=>void;test:()=>void}) {
  const [tab,setTab]=useState('员工概览');
  const [range,setRange]=useState('近 7 天');
  const metrics=[['执行次数',String(e.tasks)],['执行成功率',e.rate],['平均耗时','2.8s'],['模型成本','¥12.80']];
  const facts=[['员工编号',e.code],['员工类型',e.type],['岗位名称',e.role],['人工负责人',e.owner],['创建时间','2026-12-01 10:24'],['启用状态',e.status]];
  const org=[['所属部门',e.dept],['所属团队',e.team],['人工负责人',e.owner],['所属业务',e.business]];
  const logs=Array.from({length:4},(_,i)=>({id:'RUN-'+(1024-i),task:e.scope[i%e.scope.length]??e.role,state:i===2?'待复核':'执行成功',time:'2026-12-04 10:'+String(52-i*6),duration:(2.2+i*.4).toFixed(1)+'s'}));
  const info=(rows:string[][])=><dl className="emp-facts">{rows.map(([key,value])=><div key={key}><dt>{key}</dt><dd>{value||'—'}</dd></div>)}</dl>;
  const tiles=(rows:string[][])=><div className="emp-tiles">{rows.map(([key,value],i)=>{const Icon=tabIcons[i%tabIcons.length];return <div key={key}><Icon/><span>{key}<strong>{value}</strong></span></div>;})}</div>;
  const records=<Table size="small" rowKey="id" pagination={false} dataSource={logs} columns={[{title:'执行编号',dataIndex:'id'},{title:'任务',dataIndex:'task'},{title:'状态',dataIndex:'state',render:value=><Tag color={value==='执行成功'?'green':'orange'}>{value}</Tag>},{title:'执行时间',dataIndex:'time'},{title:'耗时',dataIndex:'duration'}]} scroll={{x:540}}/>;
  const contents=[
    <div className="emp-overview"><article className="emp-panel"><h2>员工档案</h2>{info(facts)}</article><article className="emp-panel"><h2>今日工作概览</h2>{tiles(metrics)}<h3>当前工作状态</h3><div className="emp-state">{e.status==='工作中'?'● 正在处理 3 个执行请求':e.status}<Button type="link" onClick={()=>setTab('工作记录')}>查看实时执行 ›</Button></div><p>最近执行：2 分钟前　｜　队列等待：0　｜　并发执行：3 / 10</p></article><article className="emp-panel"><h2>岗位职责</h2><p>{e.bio}</p><p>主要工作范围</p>{e.scope.map(item=><Tag key={item}>{item}</Tag>)}</article><article className="emp-panel"><h2>能力摘要 <small>（引用自 Agent）</small></h2><Button type="link" onClick={()=>setTab('能力绑定')}>{e.agent}　{e.version} ›</Button>{tiles([['模型','1'],['Skill','6'],['连接器','4'],['知识库','3']])}</article></div>,
    <div className="emp-two"><article className="emp-panel"><h2>组织归属</h2>{info(org)}</article><article className="emp-panel"><h2>团队与协作</h2>{tiles([['所属团队',e.team],['团队岗位',e.role]])}<p>{e.bio}</p></article></div>,
    <div className="emp-two"><article className="emp-panel"><h2>Agent 能力绑定</h2>{info([['绑定 Agent',e.agent],['生效版本',e.version],['发布状态','已发布']])}</article><article className="emp-panel"><h2>能力清单</h2>{tiles([['模型','Qwen3-32B'],['Skill','6 项'],['连接器','4 项'],['知识库','3 个']])}</article></div>,
    <div className="emp-two"><article className="emp-panel"><h2>资源与权限</h2>{info([['数据范围',e.dept],['人工负责人',e.owner],['授权状态','已配置']])}{e.permissions.map(item=><Tag color="blue" key={item}>{item}</Tag>)}</article><article className="emp-panel"><h2>关联资源</h2>{info([['知识库','部门知识库'],['连接器','已发布连接器'],['工作空间',e.team]])}</article></div>,
    <div className="emp-two"><article className="emp-panel"><h2>记忆管理</h2>{tiles([['会话记忆','128 条'],['长期记忆','24 条']])}{info([['使用范围',e.scope.join('、')],['更新策略','按会话更新']])}</article><article className="emp-panel"><h2>工作空间</h2>{info([['空间名称',e.name+'工作空间'],['已用容量','12.8 MB'],['访问范围',e.team]])}</article></div>,
    <article className="emp-panel"><h2>工作记录</h2>{records}</article>,
    <article className="emp-panel"><div className="emp-heading"><h2>运行分析</h2><Select aria-label="运行分析时间" value={range} options={options(['近 7 天','近 30 天','近 90 天'])} onChange={setRange}/></div>{tiles([['任务量',String(e.tasks*({'近 7 天':7,'近 30 天':30,'近 90 天':90}[range]??7))],...metrics.slice(1)])}<h3>任务执行趋势</h3><div className="emp-bars" role="img" aria-label={range+'任务执行趋势'}>{[48,62,54,76,69,85,93].map((value,i)=><div key={i}><i style={{height:(range==='近 7 天'?value:100-value/2)+'%'}}/><small>{i+1}</small></div>)}</div>{records}</article>,
  ];
  return <section className="emp"><Button className="emp-back" type="text" icon={<ArrowLeftOutlined/>} onClick={back}>AI 员工管理　/　员工详情</Button><div className="emp-panel emp-detail"><header><Avatar employee={e}/><div><h1>{e.name}</h1><p>{e.code} · {e.role}</p><Status employee={e}/></div><Button onClick={edit}>编辑员工</Button><Button type="primary" onClick={test}>发起对话</Button></header>{tiles([...org.slice(0,3),['生效版本',e.agent+' '+e.version]])}<Tabs activeKey={tab} onChange={setTab} items={detailTabs.map((label,i)=>{const Icon=tabIcons[i];return {key:label,label,icon:<Icon/>,children:contents[i]};})}/></div></section>;
}

const steps=['基本信息','组织归属','能力绑定','权限配置'];
function EmployeeWizard({initial,nextId,back,save}:{initial?:Employee;nextId:number;back:()=>void;save:(employee:Employee)=>void}) {
  const [step,setStep]=useState(0);
  const [draft,setDraft]=useState<Employee>(()=>initial??{...seed[0],id:nextId,code:'EMP-'+String(nextId).padStart(3,'0'),name:'',role:'',bio:'',duties:'',scope:[],status:'草稿',tasks:0,rate:'—'});
  const set=<K extends keyof Employee,>(key:K,value:Employee[K])=>setDraft(current=>({...current,[key]:value}));
  const input=(label:string,key:'name'|'code'|'role'|'bio'|'duties',required=false)=><label>{label}{required&&<b> *</b>}{key==='duties'?<Input.TextArea aria-label={label} value={draft[key]} maxLength={500} showCount rows={4} onChange={event=>set(key,event.target.value)}/>:<Input aria-label={label} value={draft[key]} maxLength={key==='bio'?200:50} onChange={event=>set(key,event.target.value)}/>}</label>;
  const select=(label:string,key:'type'|'dept'|'team'|'business'|'owner'|'agent'|'version',values:string[])=><label>{label}<Select aria-label={label} value={draft[key]} options={options(values)} onChange={value=>key==='agent'?setDraft(current=>({...current,agent:value,version:seed.find(row=>row.agent===value)?.version??''})):set(key,value)}/></label>;
  const valid=Boolean(draft.name.trim()&&draft.code.trim()&&draft.role.trim()&&draft.duties.trim()&&draft.scope.length);
  return <section className="emp"><Button className="emp-back" type="text" icon={<ArrowLeftOutlined/>} onClick={back}>AI 员工管理　/　{initial?'编辑员工':'创建 AI 员工'}</Button>
    <header className="emp-title"><UserOutlined/><div><h1>{initial?'编辑 AI 员工':'创建 AI 员工'}</h1><p>设置员工基本信息、组织归属、能力与权限。</p></div></header>
    <div className="emp-panel emp-steps"><Steps current={step} items={steps.map(title=>({title}))}/></div>
    <div className="emp-wizard"><article className="emp-panel"><h2>{steps[step]}</h2>
      {step===0&&<><div className="emp-upload"><Avatar employee={draft}/><label>上传头像<input type="file" accept="image/png,image/jpeg" onChange={event=>{const file=event.target.files?.[0];if(file){const reader=new FileReader();reader.onload=()=>set('avatar',String(reader.result));reader.readAsDataURL(file);}}}/></label><Button onClick={()=>setDraft(current=>({...current,avatar:undefined,icon:(current.icon+1)%icons.length}))}>更换图标</Button></div><div className="emp-fields">{input('员工名称','name',true)}{input('员工编号','code',true)}{select('员工类型','type',['业务型 AI 员工','平台型 AI 员工'])}{input('岗位名称','role',true)}</div>{input('员工简介','bio')}{input('岗位职责','duties',true)}<label>工作范围 <b>*</b><Select aria-label="工作范围" mode="tags" options={options(scopes)} value={draft.scope} onChange={value=>set('scope',value)}/></label></>}
      {step===1&&<div className="emp-fields">{select('所属部门','dept',departments)}{select('所属团队','team',teams)}{select('所属业务','business',businesses)}{select('人工负责人','owner',['李娜','张晓雯','王浩'])}</div>}
      {step===2&&<div className="emp-fields">{select('绑定 Agent','agent',agents)}{select('已发布版本','version',Array.from(new Set(seed.filter(row=>row.agent===draft.agent).map(row=>row.version))))}<p>选择要绑定的已发布 Agent 版本。</p></div>}
      {step===3&&<label>资源权限<Select aria-label="资源权限" mode="multiple" options={options(['使用已绑定能力','读取工作空间','写入工作空间','访问部门知识库'])} value={draft.permissions} onChange={value=>set('permissions',value)}/></label>}
    </article><aside><article className="emp-panel"><h2>员工档案预览</h2><div className="emp-upload"><Avatar employee={draft}/><div><strong>{draft.name||'待命名员工'}</strong><p>{draft.type} · {draft.role||'待设置岗位'}</p></div></div><dl className="emp-facts"><div><dt>员工编号</dt><dd>{draft.code}</dd></div><div><dt>所属团队</dt><dd>{draft.team}</dd></div><div><dt>工作范围</dt><dd>{draft.scope.length} 项</dd></div></dl></article><article className="emp-panel"><h2>创建说明</h2><ul><li>设置员工身份、岗位和工作范围。</li><li>配置组织归属，再绑定已发布的 Agent 版本。</li><li>按岗位分配资源与权限。</li></ul></article></aside></div>
    <div className="emp-actions"><Button onClick={back}>取消</Button>{step>0&&<Button onClick={()=>setStep(step-1)}>上一步</Button>}<Button disabled={!draft.name.trim()} onClick={()=>save({...draft,status:initial?.status??'草稿'})}>保存{initial?'':'草稿'}</Button><Button type="primary" disabled={!valid} onClick={()=>step<3?setStep(step+1):save({...draft,status:initial&&initial.status!=='草稿'?initial.status:'空闲'})}>{step<3?'下一步：'+steps[step+1]:'完成'+(initial?'编辑':'创建')}</Button></div>
  </section>;
}

function EmployeeTest({employees,initial,back}:{employees:Employee[];initial:number;back:()=>void}){
  const [id,setId]=useState(initial);
  const [input,setInput]=useState('');
  const [messages,setMessages]=useState<string[]>([]);
  const employee=employees.find(row=>row.id===id)??employees[0];
  return <section className="emp"><Button className="emp-back" type="text" icon={<ArrowLeftOutlined/>} onClick={back}>AI 员工管理　/　测试工作台</Button><header className="emp-title"><ExperimentOutlined/><div><h1>AI 员工测试工作台</h1><p>模拟员工处理任务，查看对话与执行结果。</p></div></header><div className="emp-wizard"><article className="emp-panel"><h2>模拟对话</h2><div className="emp-chat">{messages.length?messages.map((text,i)=><p key={i}><strong>{i%2===0?'你':employee.name}</strong><br/>{text}</p>):<Empty description="输入测试问题开始对话"/>}</div><form onSubmit={event=>{event.preventDefault();if(!input.trim())return;setMessages(current=>[...current,input.trim(),'已收到你的请求。我会按「'+employee.role+'」的职责处理，并在需要时补充信息。']);setInput('');}}><Input.TextArea aria-label="测试输入" value={input} onChange={event=>setInput(event.target.value)} placeholder="输入测试问题或任务" rows={3}/><div className="emp-actions"><Button onClick={()=>setMessages([])}>清空对话</Button><Button type="primary" htmlType="submit" disabled={!input.trim()}>运行测试</Button></div></form></article><aside><article className="emp-panel"><h2>测试配置</h2><Select aria-label="选择 AI 员工" value={id} options={employees.map(row=>({label:row.name,value:row.id}))} onChange={value=>{setId(value);setMessages([]);}}/><p>{employee.agent} · {employee.version}</p></article><article className="emp-panel"><h2>执行结果</h2><p>{messages.length?'模拟执行成功 · '+messages.length/2+' 次':'等待运行测试'}</p></article></aside></div></section>;
}
