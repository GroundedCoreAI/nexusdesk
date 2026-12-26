import { useState } from 'react';
import { Alert, Button, Checkbox, Modal, Select } from 'antd';
import { ExperimentOutlined } from '@ant-design/icons';
import { t } from '../../../i18n';
import { post } from '../../../shared/api/client';
import { useAction, useResource } from '../../../shared/components/ui';
import type { WikiRow } from './wikiApi';

interface Profile {id:string; name:string; version:number; demo:boolean}
export interface WikiSynthesisProps {
  root:string; rows:WikiRow[]; generation:number; done:(id:string)=>void;
}

export function WikiSynthesis({root,rows,generation,done}:WikiSynthesisProps) {
  const [open,show]=useState(false);
  const [ids,choose]=useState<string[]>([]);
  const [model,setModel]=useState<string>();
  const [confirmed,confirm]=useState(false);
  const profiles=useResource<Profile[]>(open?root+'/profiles':null);
  const selected=profiles.data?.find(p=>p.id===model&&!p.demo);
  const action=useAction();
  const key=(r:WikiRow)=>r.id+'@'+r.version;
  const pages=rows.filter(r=>ids.includes(key(r))).map(({id,version})=>({id,version}));
  const ready=selected && confirmed && pages.length>0 && pages.length===ids.length;
  function submit() {
    if(!ready||!selected) return;
    confirm(false);
    void action.run(async()=>{
      const result=await post<{id:string}>(root+'/synthesize',{
        generation,profile_id:selected.id,profile_version:selected.version,pages
      });
      show(false);done(result.id);
    });
  }
  return <>
    <Button icon={<ExperimentOutlined/>} disabled={!rows.length} onClick={()=>{
      choose([]);setModel(undefined);confirm(false);action.clear();show(true);
    }}>{t('wiki.ai')}</Button>
    <Modal open={open} title={t('wiki.ai')} okText={t('wiki.generate')} confirmLoading={action.busy}
      okButtonProps={{disabled:!ready}} onOk={submit} onCancel={()=>{if(!action.busy) show(false);}}>
      <div className="wk-options">
        <p>{t('wiki.aiNote')}</p>
        <Select mode="multiple" maxCount={6} placeholder={t('wiki.pickPages')} value={ids}
          disabled={action.busy} onChange={values=>{choose(values);confirm(false);}}
          options={rows.map(r=>({value:key(r),label:r.title+' · v'+r.version}))}/>
        <Select placeholder={t('wiki.pickModel')} value={model} loading={profiles.loading}
          disabled={action.busy} onChange={value=>{setModel(value);confirm(false);}}
          options={profiles.data?.map(p=>({value:p.id,disabled:p.demo,
            label:p.name+' · v'+p.version+(p.demo?' · '+t('wiki.demoProfile'):'')}))}/>
        {profiles.data && !profiles.data.some(p=>!p.demo) && <Alert type="info" showIcon title={t('wiki.noModel')}/>}
        <Checkbox checked={confirmed} disabled={!selected||!ids.length||action.busy}
          onChange={e=>confirm(e.target.checked)}>{t('wiki.consent')}</Checkbox>
        {(profiles.error||action.error)&&<Alert type="error" title={profiles.error||action.error}/>}
      </div>
    </Modal>
  </>;
}
