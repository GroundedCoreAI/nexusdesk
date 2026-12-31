import {useEffect, useRef, useState} from 'react';
import {createPortal} from 'react-dom';
import {FolderOpenOutlined} from '@ant-design/icons';
import {request,type RemoteFile} from '../../shared/api/client';
import {total} from './Attachment';
import type {Material} from './Delivery';
import c from './zh-CN.json';
import './picker.css';

export interface FilePickerProps {
  files: Material[];
  onPick: (file:RemoteFile)=>void;
  disabled?:boolean;
  /** Callers that render their own trigger (for example a composer menu item) hide the built-in button. */
  hideTrigger?:boolean;
  /** Controlled open state; pair with onClose when hideTrigger is used. */
  open?:boolean;
  onClose?:()=>void;
}

export function FilePicker({files,onPick,disabled,hideTrigger=false,open,onClose}:FilePickerProps) {
  const dialog=useRef<HTMLDialogElement>(null);
  const [query,setQuery]=useState<{q:string;offset:number}>();
  const [result,setResult]=useState<{items:RemoteFile[];has_more:boolean}>();
  const [failed,setFailed]=useState(false);
  useEffect(()=>{
    if(!query) return;
    const controller=new AbortController();
    setFailed(false);
    setResult(undefined);
    const params=new URLSearchParams({q:query.q,offset:String(query.offset),limit:'10',status:'ready'});
    void request<{items:RemoteFile[];has_more:boolean}>('/attachments?'+params,{signal:controller.signal})
      .then(data=>{if(!controller.signal.aborted)setResult(data);})
      .catch(()=>{if(!controller.signal.aborted)setFailed(true);});
    return ()=>controller.abort();
  },[query]);
  useEffect(()=>{
    if(open===undefined) return;
    const element=dialog.current;
    if(!element) return;
    if(open && !element.open) {
      setQuery({q:'',offset:0});
      element.showModal();
    } else if(!open && element.open) {
      element.close();
    }
  },[open]);
  return <>
    {!hideTrigger && <button type="button" disabled={disabled||files.length>=10} onClick={()=>{
      setQuery({q:'',offset:0}); dialog.current?.showModal();
    }}><FolderOpenOutlined aria-hidden="true"/>{c.pickFile}</button>}
    {createPortal(<dialog ref={dialog} className="file-picker" aria-label={c.pickFile}
      onClose={()=>{setQuery(undefined);setResult(undefined);onClose?.();}}>
      <header><strong>{c.pickFile}</strong><button type="button" onClick={()=>dialog.current?.close()}>{c.close}</button></header>
      <input type="search" value={query?.q||''} maxLength={180} placeholder={c.fileSearch}
        aria-label={c.fileSearch} onKeyDown={e=>e.stopPropagation()}
        onChange={e=>setQuery({q:e.target.value,offset:0})}/>
      {failed?<p role="alert">{c.fileError}</p>:!result?<p>{c.fileLoading}</p>:!result.items.length?<p>{c.noMatches}</p>:
        result.items.map(file=>{
          const selected=files.some(f=>f.id===file.id);
          return <button className="pick-row" key={file.id} type="button"
            disabled={disabled||selected||files.length>=10||total(files)+file.size_bytes>100*1024**2}
            onClick={()=>{onPick(file);dialog.current?.close();}}>
            <span>{file.name}{file.artifact && <> · {c.artifactVersion.replace('{{version}}',String(file.artifact.version))}</>}</span><small>{selected?c.selectedFile:Math.ceil(file.size_bytes/1024)+' KB'}</small>
          </button>;
        })}
      {query && <footer>
        <button type="button" disabled={!query.offset} onClick={()=>setQuery({...query,offset:query.offset-10})}>{c.filePrev}</button>
        <button type="button" disabled={!result?.has_more} onClick={()=>setQuery({...query,offset:query.offset+10})}>{c.fileNext}</button>
      </footer>}
    </dialog>,document.body)}
  </>;
}
