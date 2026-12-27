import { useState } from 'react';
import { Alert, Button, Drawer, Empty, Select, Spin, Tag } from 'antd';
import { SafetyCertificateOutlined } from '@ant-design/icons';
import { t } from '../../../i18n';
import { useResource } from '../../../shared/components/ui';

interface Issue {
  id:string; title:string; version:number; kind:string; detail:string;
  related_id:string|null; related_title:string|null;
}
interface Health {
  total:number; healthy:number; flagged:number; pending:number; issues:Issue[];
}

export function WikiHealth({root,select}:{root:string;select:(id:string)=>void}) {
  const [open,setOpen]=useState(false);
  const [kind,filter]=useState('all');
  const {data,error}=useResource<Health>(open?root+'/health':null);
  const issues=data?.issues.filter(i=>kind==='all'||i.kind===kind);
  const jump=(id:string)=>{setOpen(false);select(id);};
  return <>
    <Button type="text" icon={<SafetyCertificateOutlined/>} onClick={()=>{filter('all');setOpen(true);}}>{t('wiki.health')}</Button>
    <Drawer open={open} title={t('wiki.health')} onClose={()=>setOpen(false)} size="large">
      {error?<Alert type="error" title={error}/>:!data?<Spin/>:<>
        <p><Tag>{t('wiki.total')} {data.total}</Tag><Tag color="green">{t('wiki.healthy')} {data.healthy}</Tag>
          <Tag color="orange">{t('wiki.flagged')} {data.flagged}</Tag><Tag>{t('wiki.pending')} {data.pending}</Tag></p>
        <p>{t('wiki.healthNote')}</p>
        <Select value={kind} onChange={filter} style={{width:'100%'}} options={['all',...new Set(data.issues.map(i=>i.kind))]
          .map(value=>({value,label:t('wiki.kind.'+value)}))}/>
        {!issues?.length&&<Empty description={t('wiki.none')}/>}
        {issues?.map((i,n)=><div key={n} style={{paddingBlock:16,borderBottom:'1px solid #8883',overflowWrap:'anywhere'}}>
          <Tag color={['expired','conflict'].includes(i.kind)?'volcano':'blue'}>{t('wiki.kind.'+i.kind)}</Tag> {i.detail}
          <div><Button type="link" onClick={()=>jump(i.id)}>{i.title} · v{i.version}</Button>
            {i.related_id&&<Button type="link" onClick={()=>jump(i.related_id!)}>↔ {i.related_title}</Button>}</div>
        </div>)}
      </>}
    </Drawer>
  </>;
}
