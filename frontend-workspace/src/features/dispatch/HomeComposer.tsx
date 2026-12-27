import { useEffect, useRef, useState, type ClipboardEvent } from 'react';
import {
  AimOutlined, ArrowUpOutlined, CheckOutlined, DownOutlined, FolderOpenOutlined,
  LoadingOutlined, PaperClipOutlined, PlusOutlined, RobotOutlined, UserOutlined,
} from '@ant-design/icons';
import { total, upload } from './Attachment';
import { ComposerFiles } from './ComposerFiles';
import { FilePicker } from './FilePicker';
import { MatchResult, useMatch } from './Match';
import { fileAccept, formats, type Material } from './Delivery';
import type { Agent } from '../../shared/api/client';
import c from './zh-CN.json';

type ComposerMenu = 'attach' | 'executor' | null;

export interface HomeComposerProps {
  canChat: boolean;
  draft: string;
  onDraftChange: (value: string) => void;
  files: Material[];
  onFilesChange: (next: Material[]) => void;
  reading: boolean;
  setReading: (value: boolean) => void;
  paste: { onPaste: (event: ClipboardEvent<HTMLTextAreaElement>) => void | Promise<void>; notice: string };
  limit: string;
  assistant?: Agent;
  onStartAssistant: () => void;
  onChat: (agent: Agent) => void;
  open: (path: string) => void;
}

/**
 * Home composer: one rounded input card with a "+" attach menu on the left, an
 * executor selector and a circular send button on the right. Enter submits to
 * the resolved assistant or starts auto-matching depending on the mode.
 */
export function HomeComposer({
  canChat, draft, onDraftChange, files, onFilesChange, reading, setReading,
  paste, limit, assistant, onStartAssistant, onChat, open,
}: HomeComposerProps) {
  const [menu,setMenu] = useState<ComposerMenu>(null);
  const [pickerOpen,setPickerOpen] = useState(false);
  const [attachError,setAttachError] = useState('');
  const [autoMode,setAutoMode] = useState(false);
  const attachRef = useRef<HTMLDivElement>(null);
  const executorRef = useRef<HTMLDivElement>(null);
  const fileInput = useRef<HTMLInputElement>(null);
  const mounted = useRef(true);
  useEffect(()=>{
    mounted.current = true;
    return ()=>{ mounted.current = false; };
  },[]);
  const match = useMatch(draft, !canChat || reading || !!limit);

  useEffect(()=>{
    if(!menu) return;
    const active = menu==='attach' ? attachRef.current : executorRef.current;
    function onPointerDown(event: PointerEvent) {
      if(active && !active.contains(event.target as Node)) setMenu(null);
    }
    function onKeyDown(event: KeyboardEvent) {
      if(event.key==='Escape') setMenu(null);
    }
    document.addEventListener('pointerdown', onPointerDown);
    document.addEventListener('keydown', onKeyDown);
    return ()=>{
      document.removeEventListener('pointerdown', onPointerDown);
      document.removeEventListener('keydown', onKeyDown);
    };
  },[menu]);

  const usingAssistant = !!assistant && !autoMode;
  const assistantLabel = assistant
    ? (assistant.name.includes(c.systemAssistant) ? `@${assistant.name}` : `@${assistant.name} · ${c.systemAssistant}`)
    : '';
  const busy = autoMode && match.busy;
  const blocked = !canChat || reading || !!limit || !draft.trim();
  const disabled = blocked || busy;

  function submit() {
    if (disabled) return;
    if (usingAssistant) onStartAssistant();
    else void match.find();
  }

  async function add(selected: File[]) {
    setReading(true);
    setAttachError('');
    try {
      const all = [...files];
      if (all.length + selected.length > 10 ||
          total(all) + selected.reduce((n,file)=>n+file.size,0) > 100*1024**2) throw Error();
      for (const file of selected) {
        const extension = file.name.slice(file.name.lastIndexOf('.')+1).toLowerCase();
        if (!formats.has(extension)) {
          setAttachError(c.unsupportedFile);
          return;
        }
        if (!/^[\p{L}\p{N}_ .()-]+\.[a-z0-9]+$/iu.test(file.name) || file.name.length > 180) {
          setAttachError(c.invalidName);
          return;
        }
        if (all.some(item=>item.name.toLowerCase()===file.name.toLowerCase())) throw Error();
        const item = await upload(file);
        all.push(item);
        if (mounted.current) onFilesChange([...all]);
      }
    } catch {
      setAttachError(c.badChatFile);
    } finally {
      if (mounted.current) setReading(false);
    }
  }

  function pick(value: string) {
    if (!reading && /(^|\s)@$/.test(value)) {
      onDraftChange(value.slice(0,-1));
      open('directory');
    } else onDraftChange(value);
  }

  return <form className="composer home-composer" onSubmit={event=>{event.preventDefault(); submit();}}>
    <textarea aria-label={c.prompt} placeholder={c.prompt} onPaste={paste.onPaste} disabled={!canChat}
      onKeyDown={event=>{
        if (event.key!=='Enter' || event.shiftKey || event.nativeEvent.isComposing || event.keyCode===229) return;
        event.preventDefault();
        if (!event.repeat) event.currentTarget.form?.requestSubmit();
      }}
      value={draft} onChange={event=>pick(event.target.value)}/>

    {attachError && <p className="composer-alert" role="alert">{attachError}</p>}
    {paste.notice && <small className="composer-note" role="status">{paste.notice}</small>}
    {limit && <p className="composer-alert" role="alert">{limit}</p>}

    <div className="composer-bar">
      <div className="composer-menu-anchor" ref={attachRef}>
        <button type="button" className="composer-plus" aria-label={c.upload} title={c.upload}
          aria-haspopup="menu" aria-expanded={menu==='attach'} disabled={!canChat || reading}
          onClick={()=>setMenu(menu==='attach' ? null : 'attach')}>
          <PlusOutlined aria-hidden="true"/>
        </button>
        {menu==='attach' && <div className="composer-popover attach-menu" role="menu" aria-label={c.upload}>
          <button type="button" role="menuitem" onClick={()=>{setMenu(null); fileInput.current?.click();}}>
            <PaperClipOutlined aria-hidden="true"/><span>{c.upload}</span>
          </button>
          <button type="button" role="menuitem" disabled={files.length>=10}
            onClick={()=>{setMenu(null); setPickerOpen(true);}}>
            <FolderOpenOutlined aria-hidden="true"/><span>{c.pickFile}</span>
          </button>
        </div>}
      </div>
      <input type="file" hidden ref={fileInput} multiple accept={fileAccept}
        onChange={event=>{void add(Array.from(event.target.files || [])); event.target.value='';}}/>
      <FilePicker hideTrigger open={pickerOpen} onClose={()=>setPickerOpen(false)}
        files={files} disabled={reading || !canChat} onPick={file=>onFilesChange([...files,file])}/>

      <ComposerFiles files={files} reading={reading} onChange={onFilesChange} onRemove={()=>setAttachError('')}/>

      <span className="composer-spacer"/>

      <div className="composer-menu-anchor" ref={executorRef}>
        <button type="button" className={'executor-pill'+(usingAssistant ? ' assistant-chip' : '')}
          aria-haspopup="menu" aria-expanded={menu==='executor'}
          aria-label={`${c.choose}：${usingAssistant ? assistantLabel : c.auto}`}
          disabled={!canChat}
          onClick={()=>setMenu(menu==='executor' ? null : 'executor')}>
          {usingAssistant
            ? <><RobotOutlined aria-hidden="true"/><span>{assistantLabel}</span></>
            : <><AimOutlined aria-hidden="true"/><span>{c.auto}</span></>}
          <DownOutlined aria-hidden="true" className="executor-chevron"/>
        </button>
        {menu==='executor' && <div className="composer-popover executor-menu" role="menu" aria-label={c.choose}>
          {assistant && <button type="button" role="menuitemradio" aria-checked={usingAssistant}
            onClick={()=>{setAutoMode(false); setMenu(null);}}>
            <RobotOutlined aria-hidden="true"/><span>{assistantLabel}</span>
            {usingAssistant && <CheckOutlined aria-hidden="true" className="menu-check"/>}
          </button>}
          <button type="button" role="menuitemradio" aria-checked={!usingAssistant}
            onClick={()=>{setAutoMode(true); setMenu(null);}}>
            <AimOutlined aria-hidden="true"/><span>{c.auto}</span>
            {!usingAssistant && <CheckOutlined aria-hidden="true" className="menu-check"/>}
          </button>
          <button type="button" role="menuitem" onClick={()=>{setMenu(null); open('directory');}}>
            <UserOutlined aria-hidden="true"/><span>{c.manual}</span>
          </button>
        </div>}
      </div>

      <button type="submit" className="send send-circle"
        aria-label={busy ? c.matching : usingAssistant ? c.sendAssistant : c.auto}
        title={busy ? c.matching : usingAssistant ? c.sendAssistant : c.auto} disabled={disabled}>
        {busy ? <LoadingOutlined spin aria-hidden="true"/> : <ArrowUpOutlined aria-hidden="true"/>}
      </button>
    </div>

    <MatchResult error={match.error} match={match.match} chat={onChat} open={open} disabled={!canChat || reading || !!limit}/>
  </form>;
}
