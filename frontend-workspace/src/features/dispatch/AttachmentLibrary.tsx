import {useEffect, useState} from 'react';
import {DeleteOutlined, ReloadOutlined, SearchOutlined} from '@ant-design/icons';
import {request, type RemoteFile} from '../../shared/api/client';
import {Attachment} from './Attachment';
import c from './zh-CN.json';
import './library.css';

interface Entry extends RemoteFile {
  created_at: string;
  expires_at: string | null;
}
interface Listing {items: Entry[]; has_more: boolean}
const size = 20;
const date = (value:string) => new Date(value).toLocaleString('zh-CN', {dateStyle:'medium',timeStyle:'short'});

export function AttachmentLibrary() {
  const [input,setInput] = useState('');
  const [filter,setFilter] = useState({q:'',status:'',page:0});
  const [revision,refresh] = useState(0);
  const [data,setData] = useState<Listing>();
  const [error,setError] = useState(false);
  const [removing,setRemoving] = useState(false);
  const [notice,setNotice] = useState('');

  useEffect(()=>{
    const controller = new AbortController();
    const params = new URLSearchParams({offset:String(filter.page*size),limit:String(size)});
    if(filter.q) params.set('q',filter.q);
    if(filter.status) params.set('status',filter.status);
    setError(false);
    setData(undefined);
    void request<Listing>('/attachments?'+params,{signal:controller.signal}).then(result=>{
      if(controller.signal.aborted) return;
      if(!result.items.length && filter.page) setFilter({...filter,page:filter.page-1});
      else setData(result);
    }).catch(()=>{if(!controller.signal.aborted) setError(true);});
    return ()=>controller.abort();
  },[filter,revision]);

  function update(next: RemoteFile) {
    if(filter.status && filter.status!==next.status) refresh(v=>v+1);
    else setData(old=>old && {...old,items:old.items.map(row=>row.id===next.id?{...row,...next}:row)});
  }

  async function remove(file:Entry) {
    if(!window.confirm(c.fileConfirm.replace('{{name}}',()=>file.name))) return;
    setRemoving(true);
    setNotice('');
    try {
      await request<void>('/attachments/'+file.id,{method:'DELETE'});
      setNotice(c.fileDeleted);
      refresh(v=>v+1);
    } catch { setError(true); }
    finally { setRemoving(false); }
  }

  return <section className="page library">
    <h1>{c.library}</h1>
    <p>{c.libraryHint}</p>
    <form onSubmit={event=>{event.preventDefault();setNotice('');setFilter({...filter,q:input.trim(),page:0});}}>
      <input type="search" maxLength={180} aria-label={c.fileSearch} placeholder={c.fileSearch}
        value={input} onChange={e=>setInput(e.target.value)}/>
      <button disabled={removing}><SearchOutlined aria-hidden="true"/>{c.fileSubmit}</button>
      <select aria-label={c.allFiles} value={filter.status} disabled={removing}
        onChange={e=>{setNotice('');setFilter({q:input.trim(),status:e.target.value,page:0});}}>
        <option value="">{c.allFiles}</option>
        <option value="ready">{c.readyFile}</option>
        <option value="parsing">{c.parsingFile}</option>
        <option value="failed">{c.failedFile}</option>
      </select>
      <button type="button" disabled={removing} onClick={()=>{setNotice('');refresh(v=>v+1);}}><ReloadOutlined aria-hidden="true"/>{c.fileRefresh}</button>
    </form>
    {error && <p role="alert">{c.fileError}</p>}
    <div role="status">{notice || (!data && !error ? c.fileLoading : '')}</div>
    {data && !data.items.length && <p className="library-empty">{filter.q||filter.status?c.noMatches:c.noFiles}</p>}
    {data?.items.map(file=><article key={file.id}>
      <Attachment file={file} update={update} disabled={removing}/>
      <footer>
        <span>{c.fileCreated} {date(file.created_at)}</span>
        <span>{file.expires_at?c.fileExpires+' '+date(file.expires_at):c.filePermanent}</span>
        <button type="button" disabled={removing} onClick={()=>void remove(file)}><DeleteOutlined aria-hidden="true"/>{c.fileDelete}</button>
      </footer>
    </article>)}
    {data && (filter.page>0 || data.has_more) && <div className="library-pages">
      <button disabled={!filter.page||removing} onClick={()=>setFilter({...filter,page:filter.page-1})}>{c.filePrev}</button>
      {c.filePage.replace('{{page}}',String(filter.page+1))}
      <button disabled={!data.has_more||removing} onClick={()=>setFilter({...filter,page:filter.page+1})}>{c.fileNext}</button>
    </div>}
  </section>;
}
