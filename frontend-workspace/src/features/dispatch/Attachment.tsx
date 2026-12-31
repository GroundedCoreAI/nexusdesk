import {useEffect, useState, useRef} from 'react';
import {request, type RemoteFile} from '../../shared/api/client';
import c from './zh-CN.json';

const mb = 1024 ** 2;
export const total = (items: {size_bytes?:number}[]) => items.reduce((n,f)=>n+(f.size_bytes||0),0);

export async function upload(file: File):Promise<RemoteFile> {
  const image = /\.(png|jpe?g)$/i.test(file.name);
  const office = /\.(pdf|docx|xlsx|pptx)$/i.test(file.name);
  if (!file.size || file.size > (image ? 20 : office ? 50 : 2)*mb) throw Error();
  // Keep the original image and the existing local OCR transcript separate.
  const ocr = image ? await (await import('./extract')).extract(file,true) : '';
  const prefix = new Blob([ocr]);
  const query = new URLSearchParams({name:file.name,ocr_bytes:String(prefix.size)});
  return request<RemoteFile>('/attachments?'+query,{
    method:'POST',headers:{'Content-Type':'application/octet-stream'},body:new Blob([prefix,file])
  });
}

interface Page {chunks:{content:string}[]; next_chunk:number|null}

export function Attachment({file,update,reuse,disabled}:{
  file: RemoteFile; update?:(file:RemoteFile)=>void; reuse?:()=>void; disabled?:boolean;
}) {
  const [error,setError]=useState('');
  const [page,setPage]=useState<Page>();
  const [start,setStart]=useState(1);
  const [busy,setBusy]=useState(false);
  const url='/attachments/'+file.id;
  const updateRef=useRef(update);
  useEffect(()=>{updateRef.current=update;});
  useEffect(()=>{
    if(disabled||file.status!=='parsing'||!update) return;
    let active=true;
    let timer:number;
    async function poll(){
      try {
        const next=await request<RemoteFile>(url);
        if(active) {setError('');if(next.status==='parsing') timer=window.setTimeout(poll,1000); else updateRef.current?.(next);}
      } catch {if(active) setError(c.fileError);}
    }
    timer=window.setTimeout(poll,500);
    return ()=>{active=false;window.clearTimeout(timer);};
  },[file,url,disabled]);
  async function action(fn:()=>Promise<void>) {
    setBusy(true);setError('');
    try {await fn();} catch {setError(c.fileError);} finally {setBusy(false);}
  }
  function preview(n:number) {
    void action(async()=>{setPage(await request<Page>(url+'/preview?start='+n));setStart(n);});
  }
  function download(){
    void action(async()=>{
      const link=document.createElement('a');
      link.href=URL.createObjectURL(await request<Blob>(url+'/download'));
      link.download=file.name;link.click();
      window.setTimeout(()=>URL.revokeObjectURL(link.href),1000);
    });
  }
  return <div className="attachment-card">
    <details onToggle={e=>{if(e.currentTarget.open && !page && file.status==='ready') preview(1);}}>
      <summary>{file.name}{file.artifact && <> · {c.artifactVersion.replace('{{version}}',String(file.artifact.version))}</>} · {Math.ceil(file.size_bytes/1024)} KB · {file.status==='ready'?
        c.readyFile+' · '+file.chars?.toLocaleString()+' '+c.characters:
        file.status==='failed'?c.failedFile+' · '+(file.error==='ocr_required'?c.fileOcrError:
          file.error==='invalid_attachment_content'?c.fileFormatError:c.fileProcessingError):c.parsingFile}</summary>
      {file.artifact && <small style={{overflowWrap:"anywhere"}}>{file.artifact.mime} · SHA-256 {file.artifact.sha256}</small>}
      {page && <><div className="ws-text chat-reference">{page.chunks.map(x=>x.content).join('')}</div>
        {start>1 && <button type="button" disabled={busy} onClick={()=>preview(Math.max(1,start-3))}>{c.previousFile}</button>}
        {page.next_chunk && <button type="button" disabled={busy} onClick={()=>preview(page.next_chunk!)}>{c.nextFile}</button>}</>}
    </details>
    <button type="button" disabled={busy} onClick={download}>{c.downloadOriginal}</button>
    {file.status==='failed' && update && <button type="button" disabled={busy||disabled}
      onClick={()=>void action(async()=>{await request(url+'/retry',{method:'POST'});update({...file,status:'parsing'});})}>{c.retryFile}</button>}
    {file.status==='parsing' && error && update && <button type="button" onClick={()=>update({...file})}>{c.retryLoad}</button>}
    {reuse && <button type="button" disabled={disabled} onClick={reuse}>{c.reuseFile}</button>}
    {error && <small role="alert">{error}</small>}
  </div>;
}

export function TaskFile({id}:{id:string}) {
  const [file,setFile]=useState<RemoteFile>();
  const [failed,setFailed]=useState(false);
  useEffect(()=>{let active=true;
    void request<RemoteFile>('/attachments/'+id).then(f=>{if(active)setFile(f);},()=>{if(active)setFailed(true);});
    return ()=>{active=false;};
  },[id]);
  return file?<Attachment file={file}/>:failed?<small>{c.fileError}</small>:null;
}
